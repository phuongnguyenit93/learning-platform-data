# Designing Documents by Query Patterns and Update Units in Elasticsearch

Document design is a decision that directly affects search quality, update cost, query complexity, and the scalability of Elasticsearch. A JSON document can represent a product, a product variant, a seller offer, an event, or a measurement record. All of these ways of splitting data are syntactically valid, yet they do not perform equally when an application needs to search, filter, aggregate, or update data.

This lesson belongs to the **Document Modeling** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis through mappings, analyzers, Query DSL, relevance scoring, aggregations, and vector search; it also practices shard management, query optimization, security, backup, and integration with Java/Spring Data Elasticsearch. This lesson focuses on a foundational principle: **choose document boundaries based on what is frequently queried together and what needs to be updated independently**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **business entities**, **search documents**, **indices**, and **update units**.
2. Gather actual query patterns to determine which data should reside in the same document.
3. Compare ways of representing related data using **flat fields**, **object**, **nested**, **flattened**, **join**, or **separate documents**.
4. Explain why updating a single field in Elasticsearch typically re-indexes the Lucene document, and why `nested` incurs a high update cost.
5. Design mappings and Query DSL for a scenario where a product has multiple sellers without mismatched attributes across array elements.
6. Decide when to **denormalize**, when to split into multiple documents/indices, and how to control synchronization lag.
7. Evaluate a design using real queries, update rates, cardinality, document size, and consistency requirements.

## 2. Choosing the Document Unit with Two Questions

In a relational database, data is typically normalized into tables such as `products`, `sellers`, `offers`, and `inventory`. Elasticsearch allows storing related data side by side in JSON, but it does not provide general-purpose relational `JOIN` operations equivalent to SQL across all distributed queries.

When choosing a document, answer both questions simultaneously:

- **Query pattern:** Which fields do users need to search, filter, sort, and display **within the same search request**?
- **Update unit:** Which fields change together, which fields change independently, and is it necessary to handle conflicts between concurrent changes?

For example, an e-commerce site needs to search for "Galaxy phone, in stock, price under 20 million"; title, category, offers, and inventory all affect the result. However, the product title might only change a few times a month, while inventory updates hundreds of times a day. Combining all data into one document makes querying convenient, but it can force re-indexing a large document just because a single inventory count changed.

**An Elasticsearch document does not necessarily correspond to a SQL row or a domain entity.** It is usually a **read model** or a projection serving queries. One business entity can produce multiple search documents, and one search document can carry aggregated data from multiple source tables.

## 3. From Business Requirements to a Query and Update Matrix

Before writing a mapping, list the common operations and their correctness conditions.

| Requirement | Fields Involved | Frequency | Design Implication |
|---|---|---|---|
| Search by title and description | `title`, `description`, `brand` | High | Keep text data in the document that returns results; use appropriate `text`/multi-fields |
| Filter by category and price | `category`, `min_active_price_vnd` | High | Pre-computed summary values can be stored as numeric/keyword fields for fast filtering |
| Match only active offers from the same seller | `offers.seller_id`, `offers.status`, `offers.price_vnd` | Medium | Must preserve **the relationship between attributes of a single element**; consider `nested` or separate offer documents |
| Render a product result card | `product_id`, `title`, `thumbnail`, `min_active_price_vnd` | High | Build a self-contained read model; avoid extra reads from multiple sources per hit |
| Update a seller's inventory | `seller_id`, `stock` | Very high | Consider separating offer/inventory from a large product document |
| Edit product title/brand | `title`, `brand` | Low | Can update a single search document or emit a rebuild event |
| Count products by brand | `brand`, `product_id` | High | Each hit should represent one product if you want to count products directly |
| Count offers by status | `seller_id`, `status` | Medium | Separate offer documents are more convenient if the aggregation unit is an offer |

From the table above, you can evaluate several mandatory questions:

1. **What does a returned hit represent?** Does one hit represent a product, an offer, a store, or an event?
2. **Which conditions must hold on the same element?** For example, price and status must belong to the same seller.
3. **Which fields change at different rates?** How many times faster does inventory change compared to title and description?
4. **How strict is the consistency requirement?** Is a few seconds of staleness acceptable for displayed prices? What about account balances or checkout decisions?
5. **How many repeating elements are inside a single document?** Does a product have 3 offers or 100,000 offers?
6. **What will aggregations count?** Product documents, offers, or event occurrences?

Do not make a decision simply because JSON lets you nest anything. You must evaluate **read cost, write cost, and result semantics** together.

## 4. Document Modeling Patterns and Trade-offs

### 4.1. Flat Document

A document holds the searchable and displayable attributes of a product:

```json
{
  "product_id": "p-101",
  "title": "Galaxy S24 256GB Phone",
  "brand": "samsung",
  "category": "dien-thoai",
  "min_active_price_vnd": 15900000,
  "available": true
}
```

Pros: simple, easy to run `match` on title, `term` on category, `range` on price, and sort by `min_active_price_vnd`; one hit usually corresponds to one product. Cons: fields such as lowest price and availability status are **derived values** that must be updated whenever offer data changes.

### 4.2. Object and Array of Objects

A natural JSON representation places offers in an `offers` field:

```json
{
  "product_id": "p-101",
  "offers": [
    { "seller_id": "seller-a", "status": "inactive", "price_vnd": 11900000 },
    { "seller_id": "seller-b", "status": "active",   "price_vnd": 15900000 }
  ]
}
```

If `offers` has a regular **`object`** mapping, Elasticsearch flattens the properties into per-field value lists, such as `offers.seller_id = [seller-a, seller-b]` and `offers.status = [inactive, active]`. When combining two independent conditions, Elasticsearch does not automatically preserve the "same offer" relationship.

The following query risks **false-positive matching** against the document above if `offers` is just an `object`:

```http
GET /products_objects/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "offers.seller_id": "seller-a" } },
        { "term": { "offers.status": "active" } }
      ]
    }
  }
}
```

In the sample data, `seller-a` is **inactive** and `seller-b` is **active**, yet the two conditions can be satisfied by **two different elements**. `object` is suitable when you do not need to bind attributes to the same element or when there is only a single fixed object.

### 4.3. Nested: Preserving Boundaries of Repeating Elements

When `offers` is mapped as **`nested`**, each element of the array is indexed as a hidden Lucene document attached to the parent document. A `nested` query evaluates conditions on **the same nested object**, preventing cross-object matching errors.

Pros: one product is one hit at the parent level; you can accurately filter by the seller/status/price relationship and use `inner_hits` to see which offer matched. Cons: increases the number of Lucene documents; nested queries and aggregations add overhead; and **updating a single nested offer typically requires re-indexing the entire parent document along with its nested children**.

### 4.4. Separate Documents: Each Offer Is a Write Unit

If each offer's inventory or price changes continuously, you can build an index where **each document represents one offer**:

```json
{
  "offer_id": "p-101_seller-b",
  "product_id": "p-101",
  "seller_id": "seller-b",
  "status": "active",
  "stock": 6,
  "price_vnd": 15900000,
  "product_title": "Galaxy S24 256GB Phone"
}
```

Pros: modifying one offer does not require rewriting every offer of the product; "offer count" metrics are easy to interpret; documents are smaller. Cons: searching for a product along with all its offers and returning a single result requires **application-side merging**, denormalizing product attributes, or applying other techniques; a product with 10 offers produces 10 hits if grouping is not handled. Duplicating `product_title` means renaming a product requires updating many offer documents.

### 4.5. Other Options

| Model | Reason to Choose | Considerations |
|---|---|---|
| **Flat/denormalized** | Fast single-document queries, minimal nesting | Duplicated info or summary values may become stale |
| **Object** | Simple structured data, no need to correlate multiple objects in a group | Arrays of objects can cross-match attributes |
| **Nested** | Conditions on the same child element; returns one parent document | Write amplification; nested queries and aggregations consume more resources |
| **Separate document/index** | Child entities are read/written independently with different lifecycles | No general distributed JOIN; requires a read-side model or result merging |
| **Flattened** | Flexible key/value data, such as custom attributes with many key names | Not equivalent to nested; values usually carry keyword semantics and do not replace dedicated numeric mappings |
| **Join field (parent-child)** | Parent/child relationship in the same index where children need independent updates | Same-shard routing constraints; join queries cost memory/compute; typically used only with strong justification |

**There is no single best model for every system.** The decision depends on dominant queries, update rates, resource limits, and consistency requirements.

## 5. End-to-End Example: A Product with Multiple Offers

Suppose the application has these requirements:

- The search page returns **one card per product**.
- Users can search "Galaxy S24" by title and filter by category `dien-thoai` and available selling price.
- Users select **active seller-b**, price at most 16 million; conditions must belong to the same offer.
- Price, status, and stock of each offer can be updated independently.
- Operations needs a dashboard of product counts per category; the business team occasionally needs offer counts.

To demonstrate correct filter semantics, first use **one product document with `offers` as `nested`**. Then analyze when this model needs to be split due to update frequency.

### 5.1. Creating the Index and Mapping for the Product Read Model

The commands below are REST API calls used in **Kibana Dev Tools / Elasticsearch Console** on a test cluster. The index `products_model_demo` is a dedicated name for this lesson.

```http
PUT /products_model_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": { "type": "keyword" },
      "title": {
        "type": "text",
        "fields": {
          "raw": { "type": "keyword", "ignore_above": 256 }
        }
      },
      "description": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "min_active_price_vnd": { "type": "long" },
      "available": { "type": "boolean" },
      "updated_at": { "type": "date" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller_id": { "type": "keyword" },
          "status": { "type": "keyword" },
          "price_vnd": { "type": "long" },
          "stock": { "type": "integer" }
        }
      }
    }
  }
}
```

Mapping explanation:

| Field | Type | Query/Update Role |
|---|---|---|
| `product_id` | `keyword` | Stable identifier; commonly used as `_id` and synchronization key |
| `title` | `text` | Full-text search with `match`/`multi_match` |
| `title.raw` | `keyword` | Exact matching or sorting on raw title when genuinely needed |
| `brand`, `category` | `keyword` | Filtering and aggregation on normalized labels |
| `min_active_price_vnd` | `long` | Lowest price among valid offers, for fast sorting/filtering |
| `available` | `boolean` | Derived status for fast filtering |
| `updated_at` | `date` | Tracks when the projection was updated |
| `offers` | `nested` | Preserves fields belonging to the same seller |

`dynamic: "strict"` detects undesigned field names at ingest time; data with invalid fields is rejected instead of unintentionally auto-generating mappings. In return, schema evolution must be managed proactively.

The fields `min_active_price_vnd` and `available` are **derived data** from the set of offers: you must define the formula clearly, for example considering only offers with `status = active` and `stock > 0`. If the definition changes, affected documents must be rebuilt. Elasticsearch does not automatically compute and maintain these summary fields simply because the nested array changed.

### 5.2. Indexing a Document

```http
PUT /products_model_demo/_doc/p-101?refresh=wait_for
{
  "product_id": "p-101",
  "title": "Galaxy S24 256GB Phone",
  "description": "Phone with great camera and bright display",
  "brand": "samsung",
  "category": "dien-thoai",
  "min_active_price_vnd": 15900000,
  "available": true,
  "updated_at": "2026-11-29T09:00:00Z",
  "offers": [
    {
      "seller_id": "seller-a",
      "status": "inactive",
      "price_vnd": 11900000,
      "stock": 0
    },
    {
      "seller_id": "seller-b",
      "status": "active",
      "price_vnd": 15900000,
      "stock": 6
    }
  ]
}
```

With `_id = p-101`, each full-product upsert by ID updates the same search entity. `refresh=wait_for` lets the lab see the document via search immediately after the response; use an appropriate refresh policy in applications with heavy write loads.

### 5.3. Searching Products by Content and Summary Price

```http
GET /products_model_demo/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Galaxy S24" } }
      ],
      "filter": [
        { "term": { "category": "dien-thoai" } },
        { "term": { "available": true } },
        {
          "range": {
            "min_active_price_vnd": {
              "lte": 16000000
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "min_active_price_vnd": "asc" }
  ]
}
```

This model enables filtering and sorting on product-level fields without opening every offer in every listing-page query. However, if `min_active_price_vnd` lags behind the actual price, search results also lag behind. The checkout service must re-verify price and inventory against the transactional source before confirming an order.

### 5.4. Matching the Exact Offer Belonging to the Same Seller

Requirement: "products having an offer from **seller-b**, **active**, **stock > 0**, **price <= 16 million**". Use a `nested` query so all conditions apply to **the same element**:

```http
GET /products_model_demo/_search
{
  "query": {
    "nested": {
      "path": "offers",
      "score_mode": "none",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller_id": "seller-b" } },
            { "term": { "offers.status": "active" } },
            { "range": { "offers.stock": { "gt": 0 } } },
            { "range": { "offers.price_vnd": { "lte": 16000000 } } }
          ]
        }
      },
      "inner_hits": {
        "size": 3
      }
    }
  }
}
```

With the sample data, `p-101` matches because `seller-b` has a price of 15,900,000 VND and stock of 6. `inner_hits` shows which nested offer caused the match, which is useful if the UI needs to display that specific seller's offer.

If you change `offers.seller_id` to `seller-a` while keeping `status = active`, the query must **not return `p-101`**, because `seller-a` is inactive. This is precisely the scenario where an `object` array produces wrong results.

**Trade-off:** `nested` preserves field correlation in queries but creates hidden Lucene documents. With 1 product and 2 nested offers, Lucene stores multiple internal documents for that block even though at the Elasticsearch level you still see **one product hit**.

### 5.5. Distinguishing Product Aggregations from Nested Offer Aggregations

Counting products by brand at the parent level:

```http
GET /products_model_demo/_search
{
  "size": 0,
  "aggs": {
    "products_by_brand": {
      "terms": { "field": "brand" }
    }
  }
}
```

When you need to count **offers by status**, enter the nested scope:

```http
GET /products_model_demo/_search
{
  "size": 0,
  "aggs": {
    "all_offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_status": {
          "terms": { "field": "offers.status" }
        }
      }
    }
  }
}
```

In the example, the parent-level aggregation has 1 product with brand `samsung`; the nested aggregation counts 2 offers (1 active, 1 inactive). **Do not interpret `doc_count` in a nested aggregation as the number of products.** If you want to return to parent statistics from nested buckets, look into `reverse_nested`.

## 6. Update Unit: The Cost of Nested and Denormalization

### 6.1. Updating a Single Field Can Still Be Expensive

Elasticsearch supports `_update` so you only have to send the field that needs modification:

```http
POST /products_model_demo/_update/p-101
{
  "doc": {
    "description": "Phone with a great camera and bright display",
    "updated_at": "2026-11-29T09:05:00Z"
  }
}
```

This is a **partial update at the API level**, meaning the application does not have to send the full JSON again. At the Lucene layer, however, an indexed document is essentially replaced with a new version: Elasticsearch reads/transforms `_source` and re-indexes the result; with `nested`, the parent block and related children are affected as well. Therefore, **a partial update does not mean an in-place modification of a few bytes on disk**.

Consequences:

- Large documents increase serialization, parsing, indexing, and I/O costs on every edit.
- A long nested array increases the number of internal Lucene documents that must be rebuilt.
- Multiple clients concurrently modifying different nested children still contend on **the same parent document**.
- Frequent updates generate old document versions that must be cleaned up through the segment/merge lifecycle.

### 6.2. Example of Updating Nested Inventory

You can use a Painless script to modify a nested element in `_source`; for example, updating `seller-b`'s inventory:

```http
POST /products_model_demo/_update/p-101
{
  "script": {
    "lang": "painless",
    "source": "for (def offer : ctx._source.offers) { if (offer.seller_id == params.seller_id) { offer.stock = params.stock; break; } }",
    "params": {
      "seller_id": "seller-b",
      "stock": 4
    }
  }
}
```

The command changes `stock` in `_source`, yet it still re-indexes the document along with its related nested children. If `available` or `min_active_price_vnd` needs to change based on the new result, the script or sync logic must consistently update those derived fields. Do not assume Elasticsearch has triggers to recalculate summary fields automatically.

All business data passed into scripts should go through `params`; avoid concatenating scripts from untrusted input. For inventory workloads with many concurrent transactions, do not rely on Elasticsearch as the sole mechanism for transactional stock deduction.

### 6.3. Independent Write Units Determine Document Boundaries

Suppose a product has 1,000 offers and each offer changes price 20 times per hour. A parent document containing all 1,000 nested offers would incur massive write work whenever an offer changes. In that context, **making each offer an independent document** is usually more advantageous.

Conversely, if each product has at most 3 offers, updates rarely, and the application always needs all offers in a single result card, `nested` can be a reasonable choice. The decision must be based on the **actual distribution** (median and worst-case offer count), not just the average.

## 7. Splitting Offers into Separate Documents When Update Rates Are High

Another option is to store each offer in an `offers_model_demo` index while maintaining a minimal product read model for the search results page. This typically amounts to **two projections of the same business source**, with clear synchronization rules.

### 7.1. Mapping for Offer Documents

```http
PUT /offers_model_demo
{
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "offer_id": { "type": "keyword" },
      "product_id": { "type": "keyword" },
      "seller_id": { "type": "keyword" },
      "status": { "type": "keyword" },
      "stock": { "type": "integer" },
      "price_vnd": { "type": "long" },
      "product_title": { "type": "text" },
      "updated_at": { "type": "date" }
    }
  }
}
```

Inserting an offer with a stable ID:

```http
PUT /offers_model_demo/_doc/p-101_seller-b?refresh=wait_for
{
  "offer_id": "p-101_seller-b",
  "product_id": "p-101",
  "seller_id": "seller-b",
  "status": "active",
  "stock": 6,
  "price_vnd": 15900000,
  "product_title": "Galaxy S24 256GB Phone",
  "updated_at": "2026-11-29T09:00:00Z"
}
```

With this model, updating `seller-b`'s `stock` affects only **the corresponding offer document**, not all offers of the product:

```http
POST /offers_model_demo/_update/p-101_seller-b
{
  "doc": {
    "stock": 4,
    "updated_at": "2026-11-29T09:05:00Z"
  }
}
```

A partial update still re-indexes the **offer document**, but the data unit is small and does not force rebuilding all sibling offers.

### 7.2. Querying Offers with Same-Document Conditions

```http
GET /offers_model_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "product_id": "p-101" } },
        { "term": { "seller_id": "seller-b" } },
        { "term": { "status": "active" } },
        { "range": { "stock": { "gt": 0 } } },
        { "range": { "price_vnd": { "lte": 16000000 } } }
      ]
    }
  }
}
```

Because each offer is a separate document, the conditions reside in the same document without needing `nested`. In return, a product with multiple offers produces multiple hits if the query does not filter by seller or group at the application layer.

### 7.3. What If You Want One Hit Per Product?

There are several options:

1. **Product search index:** maintain one document per product containing searchable fields and summary fields like `min_active_price_vnd`. The results page queries this index; when viewing details or placing an order, read offers from the corresponding index/source.
2. **Denormalize product data into offers:** each offer carries `product_title`/`brand` for search, and the application groups hits by `product_id`. Renaming a product requires updating many offer documents.
3. **Field collapsing:** if `product_id` is a `keyword` with doc values, `collapse` can limit hits to one representative hit per product ID. However, **`hits.total` and aggregations do not automatically become the unique product count**; dedicated statistics must be designed.
4. **Join field parent-child:** consider when children truly need independent updates within the same index while still needing some parent/child queries; accept join costs and routing requirements.

Example of `collapse` when searching over offers:

```http
GET /offers_model_demo/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "product_title": "Galaxy S24" } }
      ],
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "stock": { "gt": 0 } } }
      ]
    }
  },
  "collapse": {
    "field": "product_id"
  }
}
```

When a product has many offers, `collapse` changes how **displayed hits** are selected; it is not a merge of all fields or a two-index JOIN. If you want to sort by **the lowest price within each product group** and get accurate pagination and aggregations, define exact semantics first and pick the appropriate read model.

## 8. Join Field: An Exception Requiring Careful Consideration

Elasticsearch supports the `join` field type to represent parent-child relationships **within the same index**. Children can be independent documents, but related parents and children **must reside on the same shard**, typically via parent routing. Queries like `has_child` and `has_parent` are significantly more expensive than most denormalized/nested approaches; maintaining global ordinals and data distribution also affects performance.

Minimal mapping example:

```http
PUT /catalog_join_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "price_vnd": { "type": "long" },
      "relation": {
        "type": "join",
        "relations": {
          "product": "offer"
        }
      }
    }
  }
}
```

Parent and child documents:

```http
PUT /catalog_join_demo/_doc/p-101
{
  "product_id": "p-101",
  "title": "Galaxy S24 256GB Phone",
  "relation": "product"
}

PUT /catalog_join_demo/_doc/p-101_seller-b?routing=p-101
{
  "product_id": "p-101",
  "price_vnd": 15900000,
  "relation": {
    "name": "offer",
    "parent": "p-101"
  }
}
```

Querying parents that have a matching child:

```http
GET /catalog_join_demo/_search
{
  "query": {
    "has_child": {
      "type": "offer",
      "query": {
        "range": {
          "price_vnd": {
            "lte": 16000000
          }
        }
      },
      "score_mode": "none"
    }
  }
}
```

This illustrates the mechanism and is **not a default recommendation**. When using `join`, you must manage shard co-location, routing on child updates/deletes, relationship limits, query cost, and recovery. You cannot use `join` as an arbitrary way to join two indices. Systems with simple relationships and small child counts should usually compare against `nested` or denormalization first.

## 9. When to Use `flattened`, `nested`, or Explicit Fields?

Many product catalogs have customizable attribute sets such as:

```json
{
  "attributes": {
    "color": "black",
    "storage": "256GB",
    "network": "5G"
  }
}
```

If each category has hundreds of distinct keys, automatically creating field mappings for every key can cause **mapping explosion**. The `flattened` type (on supported versions) is an option for indexing a flexible key/value set without generating a separate field mapping for each key.

However:

- `flattened` does not preserve **multi-element object array** semantics like `nested`.
- Values are processed with keyword-like behavior; do not assume numeric `range` queries on strings `"100"` and `"20"` behave like `long` comparisons.
- Fields important for numeric, date, or geo sorting/filtering or relevance should typically be mapped **explicitly**, while rarely used ad-hoc attributes can go into `flattened` if appropriate.
- You should bound key counts/combinations and enforce data validation policies directly in the ingest pipeline.

Example combining core fields and `flattened`:

```http
PUT /catalog_attributes_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "attributes": { "type": "flattened" }
    }
  }
}
```

This design works well when the application needs fast numeric filtering on price while holding many low-priority custom labels. Do not use `flattened` simply to avoid analyzing data requirements.

## 10. Separating the Transactional Write Model from the Search Model

For e-commerce systems, the **transactional data source** is normally the authoritative record for prices, inventory, orders, and consistency rules. Elasticsearch serves as a **search/read projection** updated from that source.

A typical data flow:

```mermaid
flowchart LR
    A["Transactional database / domain service"] --> B["Change event / CDC / outbox"]
    B --> C["Projection builder"]
    C --> D["Product search index"]
    C --> E["Offer search index"]
    U["Search API"] --> D
    U --> E
    P["Checkout / inventory API"] --> A
```

**Meaning:** users can search quickly using the read model; operations requiring transactional accuracy (locking prices, deducting stock) still verify against the source service. The search index can be updated in an **eventually consistent** manner, and synchronization lag must be measured and monitored.

### 10.1. Designing Events to Rebuild Projections

- Use a **stable ID** as `_id`, such as `product_id` or `product_id + seller_id`, to reduce duplicate creation when events are reprocessed.
- Define **change ordering** (version, reliable timestamp, or source-specific sequence) so stale events do not overwrite newer state.
- Implement retries, dead-letter queues, and replay capabilities when mappings or pipelines change.
- Maintain the ability to **rebuild the entire read model** from the authoritative source or complete event history.
- Handle business deletions explicitly: delete or mark inactive in the index, leaving no "orphan" documents.
- Distinguish **sync completion** from **search visibility**; Elasticsearch is near real-time and depends on refresh cycles.

If price and inventory events for the same offer arrive out of order, uncontrolled field-by-field updates can produce a price/inventory combination that never existed at the source. Event design must specify **state snapshots** vs. **deltas**, version authority, and ordering guarantees.

### 10.2. Using Versions to Prevent Stale Updates

Elasticsearch supports concurrency control mechanisms such as `if_seq_no` and `if_primary_term`. For example, read the current document:

```http
GET /products_model_demo/_doc/p-101
```

Retrieve `_seq_no` and `_primary_term` from the response, then pass that pair in the update request:

```http
PUT /products_model_demo/_doc/p-101?if_seq_no=<SEQ_NO>&if_primary_term=<PRIMARY_TERM>
{
  "product_id": "p-101",
  "title": "Galaxy S24 256GB Phone",
  "description": "Phone with a great camera and bright display",
  "brand": "samsung",
  "category": "dien-thoai",
  "min_active_price_vnd": 15900000,
  "available": true,
  "updated_at": "2026-11-29T09:10:00Z",
  "offers": [
    {
      "seller_id": "seller-a",
      "status": "inactive",
      "price_vnd": 11900000,
      "stock": 0
    },
    {
      "seller_id": "seller-b",
      "status": "active",
      "price_vnd": 15900000,
      "stock": 4
    }
  ]
}
```

The two parameters in angle brackets are **placeholders that must be replaced with actual numbers** from the GET response. If the document was modified by another client in the meantime, the operation returns `409 version_conflict_engine_exception`. Optimistic concurrency control (OCC) prevents blind overwrites; it **does not automatically guarantee** that events from the source system are processed in the correct business order. With CDC/event streams, you still need source version rules or projection logic to reject late-arriving events.

## 11. Designing for Queries and Aggregations

### 11.1. One Hit Is One Counted Unit

If the product index has 100 documents and each document has 3 offers, a `terms` aggregation on `brand` at the product level counts 100 products. If each offer is a separate document with `brand` denormalized, the same aggregation counts up to 300 **offer documents**. The two numbers answer two different questions.

To get the unique product count on the offer index, you can use `cardinality` on `product_id`, but this is an **approximation** and does not equate to an exact count across all IDs at large scale. For exact reporting, consider a read model with one document per product or a dedicated analytics pipeline.

### 11.2. One Query Flow May Require Multiple Projections

Example e-commerce flow:

1. Search `products_model_demo` to find products by title, brand, category, and sort by expected price.
2. From a page of hits containing `product_id`s, fetch current offer details for **the IDs on that page** using an appropriate batch `terms` query, rather than sending one HTTP request per hit.
3. At checkout, re-confirm price and stock against the transactional source.

Advantage: avoids embedding every dynamic condition into a large product document. Trade-off: the two read queries may observe **two different update timestamps**; UX must define acceptable staleness and fallback state displays.

### 11.3. Document Size Affects Network and Memory

A search hit usually returns `_source`, which can contain long nested arrays. For listing pages, only essential fields are needed; you can use `_source` filtering:

```http
GET /products_model_demo/_search
{
  "_source": [
    "product_id",
    "title",
    "brand",
    "min_active_price_vnd",
    "available"
  ],
  "query": {
    "match": {
      "title": "Galaxy S24"
    }
  },
  "size": 10
}
```

Limiting returned fields reduces client payload size, but **does not shrink the indexed document** and does not eliminate nested re-indexing cost during updates. Therefore, choosing the right data granularity remains essential.

## 12. A Systematic Modeling Decision Flow

You can use the following decision tree:

```text
Does the query return a product or an offer/event?
       |
       +-- Product: prefer one product search document
       |      |
       |      +-- Need to check multiple attributes on the same offer?
       |      |      +-- Yes: consider nested or querying offers separately
       |      |      +-- No: summary/flat fields may suffice
       |      |
       |      +-- Offers updated very frequently or very numerous?
       |             +-- Yes: split offer documents; use summary projection
       |             +-- No: nested is worth benchmarking
       |
       +-- Offer/event: one document per independent unit
              |
              +-- Need to display/query product attributes?
                     +-- Controlled denormalization
                     +-- Or batch-fetch extra data in the application
```

Then validate against these criteria:

| Criterion | Validation Question |
|---|---|
| **Search correctness** | Can a query falsely match attributes from two different objects? |
| **Update granularity** | How many Lucene documents does a small change re-index? |
| **Write frequency** | How many updates/sec occur per product ID or shard group? |
| **Document size** | What is the average/P95/P99 `_source` size and max nested object count? |
| **Read payload** | Must thousands of offers be loaded just to render a product card? |
| **Aggregations** | Do counts/buckets represent products, offers, or nested items? |
| **Consistency** | How long can summary fields lag behind source data? |
| **Operational cost** | What are the index/shard counts, memory, disk, merge, refresh, and rebuild costs? |
| **Evolution** | When mappings change, can you reindex and swap aliases? |

## 13. When to Use Separate Indices, Routing, or Rollover?

### 13.1. Do Not Split Indices Merely Because Source Tables Differ

One relational table does not automatically require one Elasticsearch index. Conversely, one source table can produce multiple **read indices** for different query flows—such as a product index for search UI, an offer index for pricing tables, and an event index for historical analytics.

Every index and shard incurs metadata, file handle, heap, and operational costs. Split indices only when there is a concrete benefit in data lifecycle, update rate, mapping, access control, query pattern, or retention.

### 13.2. Routing Is Not a JOIN

Custom `routing` selects a shard by key (e.g., `product_id`), but it does not create table relationships or nested semantics. If you route all offers of a product to the same shard, an extremely large product can create a **hot shard**. When using custom routing, read/update/delete requests by ID must supply the exact same routing value.

### 13.3. For Time-Series Events, Consider Data Streams and Lifecycle

Logs, clickstreams, telemetry, or order events typically have **an event as an immutable write unit**, rather than a single customer document containing a growing array of all events. For time-based workloads, you can use data streams and appropriate lifecycle policies to manage backing indices, rollover, and retention. This differs from stuffing millions of events into a single document and continuously updating it.

### 13.4. When Mappings Change

Certain field type changes cannot be applied directly in place to already-indexed data as desired. The common workflow is:

1. Create a new index with the revised mapping.
2. Rebuild/reindex data from the appropriate source.
3. Verify document counts, critical queries, aggregations, and result quality.
4. Switch the application alias to the new index via a controlled cutover.
5. Retain the old index for the required rollback window before applying retention policies.

Changing a model from `nested` to separate offer documents changes **document and query semantics**, not just a single line in the mapping.

## 14. Observing Performance and Fixing Modeling Mistakes

Warning signs that a document model is no longer appropriate:

- Spikes in CPU/indexing pressure when only an inventory field changes.
- Update latency grows with the number of nested children in a parent.
- Documents have very large `_source`, excessive nested objects, or hit mapping/nested limits.
- Frequent version conflicts because clients edit different parts of the same document.
- Aggregations miscount "product counts" because each hit is actually an offer.
- Summary fields like minimum price drift out of sync due to pipeline lag or failures.
- Queries requiring seller/status on the same offer are written against a regular `object`.
- Thousands of extra read requests are needed because documents lack display fields.

Useful observation APIs on a test index:

```http
GET /products_model_demo/_stats/indexing,merges,refresh,search?pretty

GET /products_model_demo/_mapping

GET /products_model_demo/_search
{
  "profile": true,
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "term": {
          "offers.status": "active"
        }
      },
      "score_mode": "none"
    }
  }
}
```

`profile: true` reveals query components and per-shard execution times, but it carries overhead and cannot replace real throughput/latency benchmarks. Test with representative dataset sizes and multiple scenarios: search, filtering, aggregations, concurrent updates, bulk ingest, and refresh.

In particular, measure **both update throughput and search latency**, because a `nested` model may read well while being expensive to write, whereas separate offer documents may write cheaply while making grouping and statistics more complex.

## 15. Common Mistakes

**Mistake 1 — Treating a document as an exact copy of a SQL row.** Elasticsearch is a search engine, so a read model can combine data from multiple tables. Start from query patterns rather than mapping source schemas one-to-one.

**Mistake 2 — Stuffing every relationship into one giant JSON document.** This makes updates costly, inflates `_source` size, increases nested object counts, and raises write contention. Combine only what genuinely needs to travel together.

**Mistake 3 — Using `object` for an array queried with multiple same-element conditions.** False matches across two different elements can occur. Use `nested` or split each element into a separate document.

**Mistake 4 — Assuming `_update` modifies a few bytes in place.** The API accepts a partial document, but Lucene must build a new indexed version; updating a nested child can rebuild the entire parent/child block.

**Mistake 5 — Using `join` because it feels "more like SQL."** Parent-child in Elasticsearch enforces same-shard constraints and query overhead; it is not a default solution for arbitrary relationships.

**Mistake 6 — Ignoring the aggregation unit.** One document per offer and one document per product yield different bucket counts. Nested aggregations also operate in their own scope.

**Mistake 7 — Treating summary fields as absolute truth.** Fields like `min_active_price_vnd` or `available` require clear definitions, update pipelines, lag metrics, and rebuild mechanisms.

**Mistake 8 — Using `flattened` for all attributes.** It does not replace numeric/date/geo mappings or per-object correlation; critical fields need proper types.

**Mistake 9 — Retrying writes without version checks.** Stale events or concurrent updates can overwrite newer state. Use stable IDs, OCC/source versions, and idempotency handling.

**Mistake 10 — Benchmarking with only a handful of documents.** The costs of `nested`, `join`, aggregations, caching, and write amplification usually emerge only as data volume and update rates grow.

## 16. Practice Exercises

### Exercise 1 — Analyze the Workload Before Designing

A marketplace has 100,000 products, an average of 8 offers per product, and some products with up to 20,000 offers; prices and stock update frequently. Build a query/write matrix and propose document boundaries for the product listing page, detail page, and offer dashboard.

**Expected outcome:** distinguish the product read model from independently updated offers; explain the risks of putting 20,000 offers inside one nested parent.

### Exercise 2 — Demonstrate Cross-Object False Matching

On another test index where `offers` is `object`, ingest a product with `seller-a` inactive and `seller-b` active. Query combining `seller-a` and `active`. Then use a `nested` mapping and run the corresponding query.

**Expected outcome:** explain why `object` can produce a false match and why `nested` enforces both conditions on the same offer.

### Exercise 3 — Compare Nested Updates vs. Separate Offer Updates

Insert identical data into `products_model_demo` and `offers_model_demo`, and update `seller-b`'s stock. Observe the JSON payload processed, the number of nested children under the parent, and the impact as offer count grows.

**Expected outcome:** recognize that the re-indexing unit differs; do not draw performance conclusions from just two runs.

### Exercise 4 — Compare Product Counts vs. Offer Counts

Add a second product with three offers. Run a `terms` aggregation by `brand` on the product index, by status inside `nested`, and by status on the offer index.

**Expected outcome:** correctly explain `doc_count` at each data level and why `cardinality(product_id)` is useful yet approximate.

### Exercise 5 — Revise the Model Based on Business Needs

Suppose the business team wants to filter "products with at least one active offer under 15 million", while operations needs price changes reflected within seconds. Choose an approach: nested parent, separate offer documents, or two combined projections. Present trade-offs in querying, updating, refresh, and consistency.

**Expected outcome:** base the decision on query patterns and update units; specify measures to control stale data.

### Exercise 6 — Build a Reindex Procedure

Propose steps to migrate an application from `products_model_demo` to a new read model version. Describe rebuilding, validating queries/aggregations, switching aliases, handling events arriving during migration, and preparing rollback.

**Expected outcome:** prevent lost updates between steps and recognize that changing mappings/models affects both data and queries.

## 17. Review Questions

1. Why is an Elasticsearch document not necessarily equal to a relational database entity?
2. What are the two most important questions when defining document boundaries?
3. In what scenario can an `object` array cause false positives?
4. How does `nested` preserve relationships between attributes, and what is its biggest update trade-off?
5. Why does a partial update via REST not mean an in-place update in Lucene?
6. When should each offer be its own document instead of residing inside a parent product?
7. Why does denormalizing `product_title` into offers make renaming a product more expensive?
8. How does `join` differ from a general-purpose SQL JOIN in terms of limitations?
9. Which attributes suit `flattened`, and which query types does it not suit?
10. Why should `hits.total` when collapsing by `product_id` not be treated as the unique product count?
11. How is a field like `min_active_price_vnd` maintained when source prices or stock change?
12. Why might a system need both a product index and an offer index?
13. What rule prevents late-arriving events from overwriting newer data?
14. Why must price and inventory at checkout be verified against a transactional source system?
15. When benchmarking, why must you measure both update rate and query latency?

## 18. Summary and Next Steps

Good document design begins with **actual query patterns** and **independent update units**, before choosing mappings. If a search page needs to return one product per card, a product document is a natural read model. If child elements must match conditions within the same group and update infrequently, `nested` fits well; if each element changes often or occurs in large numbers, splitting documents is usually worth considering. `join` and `flattened` serve specific purposes and require understanding their limits before adoption.

From here, you can dive deeper into mappings, analyzers, and multi-fields for text search; Query DSL and relevance scoring; aggregations by data unit; shard routing and refresh; reindexing and aliases for schema evolution; vector fields for semantic search; and Java/Spring Data Elasticsearch sync pipelines from source systems. Every decision serves a verifiable goal: **accurate query results, controllable updates, and sustainable operational cost as data grows**.
