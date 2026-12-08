# Nested Fields and Cross-Object Matching Bugs

## Lesson Objectives

In the **Document Modeling** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, choosing between `object` and `nested` determines whether Elasticsearch preserves the relationship between properties of **the same element in an object array** at query execution time.

After this lesson, you will be able to:

1. Explain how Elasticsearch indexes `object` and arrays of objects; identify **cross-object matching** bugs.
2. Distinguish between having **multiple values for a field** and having **multiple objects containing pairs of values that must stay together**.
3. Use `nested` mapping and `nested` queries so conditions must be satisfied within **the same array element**.
4. Read `inner_hits` to see which nested element matched the parent document; use `score_mode`, `nested` sorting, and `nested`/`reverse_nested` aggregations as needed.
5. Spot pitfalls with `must_not`, fields outside the nested path, pagination, and Lucene-level document counts.
6. Compare the cost of `nested` against `object`, and know when to change the data model or reindex.

The running examples use the **Elasticsearch REST API / Kibana Dev Tools**, connecting to mappings, analyzers, Query DSL, relevance scoring, aggregations, shard management, query optimization, and Java/Spring Data Elasticsearch integration. Exact details regarding nested field limits, sorting behavior, and scaling options should be checked against your actual Elasticsearch version.

## 1. The Problem: Multiple Offers per Product

Suppose a system stores three books. A product can receive offers from multiple sellers:

```json
{
  "sku": "ES-001",
  "title": "Elasticsearch Fundamentals",
  "offers": [
    { "seller": "alpha", "price_vnd": 100000, "in_stock": true },
    { "seller": "beta", "price_vnd": 300000, "in_stock": false }
  ]
}
```

Business requirement: **Find products that have an offer from seller `alpha` where that exact offer has `price_vnd >= 200000`.**

The document above **does not** satisfy the requirement:

- The offer from `alpha` costs **100000**, which is below 200000.
- The 300000 offer belongs to `beta`, not `alpha`.
- No **single element** in the `offers` array satisfies both conditions simultaneously.

A subtle trap is that both individual conditions are true on the parent document:

- "Does it have `seller = alpha`?" → Yes.
- "Does it have `price_vnd >= 200000`?" → Yes.

Combining them in a flat query will return this document even though **no valid offer exists**. This is a **cross-object matching bug across array elements**.

### Dataset Used in This Lesson

| Product ID | Title | Offer 1 | Offer 2 | Has an `alpha` offer ≥ 200000? |
|---|---|---|---|---|
| `p01` | Elasticsearch Fundamentals | alpha: 100000 | beta: 300000 | **No** |
| `p02` | Advanced Lucene | alpha: 250000 | beta: 150000 | **Yes** |
| `p03` | Practical Query DSL | alpha: 90000 | gamma: 260000 | **No** |

**The only correct answer is `p02`.** We will use this table to compare `object` mapping against `nested` and verify via actual API calls.

## 2. How Does Elasticsearch Handle Regular `object` Fields?

### 2.1. `object` Is the Data Type for JSON Objects

For a single object:

```json
{
  "supplier": {
    "name": "Alpha Books",
    "country": "VN"
  }
}
```

Elasticsearch lets you reference child fields using dotted paths, such as `supplier.name` or `supplier.country`. An illustrative `object` mapping:

```json
{
  "supplier": {
    "type": "object",
    "properties": {
      "name": { "type": "keyword" },
      "country": { "type": "keyword" }
    }
  }
}
```

With **a single object**, querying two child fields on the same document is semantically accurate because both values come from that single object.

### 2.2. Arrays of Objects Are Flattened by Default

When `offers` is an array of objects using the regular `object` type, Elasticsearch does not preserve individual array-element boundaries in its index structure in a way that a parent-level `bool` query can bind two fields to the same element.

Conceptual model for `p01`:

```text
Source JSON:
offers: [
  { seller: "alpha", price_vnd: 100000 },
  { seller: "beta",  price_vnd: 300000 }
]

Values indexed by field path:
offers.seller      = ["alpha", "beta"]
offers.price_vnd   = [100000, 300000]
```

This **illustrates the loss of element correlation**, not the exact JSON returned by `GET _doc`. Inside `_source`, the original object array still keeps its original shape.

When executing a parent-level query with two clauses:

```json
{
  "bool": {
    "filter": [
      { "term": { "offers.seller": "alpha" } },
      { "range": { "offers.price_vnd": { "gte": 200000 } } }
    ]
  }
}
```

Elasticsearch checks:

- Is there at least one `offers.seller` value equal to `alpha`?
- Is there at least one `offers.price_vnd` value greater than or equal to 200000?

The two values can come from **two different elements**. `bool.filter` has no concept of "same array index" to preserve this relationship under `object` mapping.

### 2.3. Why Switching `must` to `filter` Does Not Fix the Bug

Using `must` instead of `filter` changes scoring semantics and relevance participation, but it **does not restore object boundaries lost in the index**. Likewise, placing both clauses inside the same `bool` does not force them to match the same array element while the field remains an `object`.

| Approach | Preserves "seller and price in the same offer"? | Reason |
|---|---|---|
| `bool.must` on two `object` subfields | No | Each field is evaluated across the parent document |
| `bool.filter` on two `object` subfields | No | Filter does not change how array boundaries are stored |
| Combining `terms`/`range` on `object` | No | Conditions can still match different elements |
| Inspecting `_source` array visually | Shows accurate source data | Only inspects JSON; does not fix query semantics |
| Mapping `offers` as `nested` and using a `nested` query | **Yes** | Query evaluates each nested document before rolling up to parent |

**The issue lies in the data model and query type**, not a scoring parameter.

## 3. `nested` Solves This by Treating Each Element as a Queryable Unit

### 3.1. Understanding `nested`

With `offers` mapped as `nested`, Elasticsearch indexes **each object element in the array as a separate hidden Lucene document**, linked to its parent document. The documents belong to a block so Elasticsearch can perform parent–child block joins inside Lucene.

Conceptual model for `p01`:

```mermaid
flowchart TD
    P["Parent document p01: Elasticsearch Fundamentals"]
    P --> N1["Nested offer #1: seller alpha, price 100000"]
    P --> N2["Nested offer #2: seller beta, price 300000"]
    Q["Nested query: seller alpha AND price >= 200000"] --> N1
    Q --> N2
    N1 --> C1["seller matches; price fails"]
    N2 --> C2["price matches; seller fails"]
    C1 --> R["No nested offer satisfies both"]
    C2 --> R
```

Unlike regular `object`, both conditions are evaluated on **each nested document**. The parent document is returned only when at least one nested document satisfies the entire query placed inside `nested`.

### 3.2. Basic Mapping

```json
{
  "offers": {
    "type": "nested",
    "properties": {
      "seller": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "in_stock": { "type": "boolean" }
    }
  }
}
```

`nested` differs from `object` in **how elements are indexed** and in **the query/aggregation syntax required**. The JSON document sent by the application can remain identical: `offers` is still an ordinary JSON array of objects. `_source` preserves the original array, while Elasticsearch uses hidden Lucene documents for nested queries.

### 3.3. Correct Nested Query

```json
{
  "nested": {
    "path": "offers",
    "query": {
      "bool": {
        "filter": [
          { "term": { "offers.seller": "alpha" } },
          { "range": { "offers.price_vnd": { "gte": 200000 } } }
        ]
      }
    },
    "score_mode": "none"
  }
}
```

Explanation:

- `path: "offers"` specifies the nested field whose elements are evaluated.
- Subfields of the nested element are referenced via `offers.seller` and `offers.price_vnd`.
- `bool.filter` combines both conditions **inside the same nested query**, so both must hold on the same nested document.
- `score_mode: "none"` is ideal when you only need a true/false filter and do not want nested child scores propagated to the parent document.

**Result on sample data: only `p02`.** `alpha`'s prices in `p01` and `p03` are both below the threshold; high prices from `beta` or `gamma` cannot be "borrowed" to pair with `alpha`.

## 4. Reproducible Lab: Wrong `object` vs. Right `nested`

This lab uses **Kibana Dev Tools Console** or an Elasticsearch HTTP client with appropriate permissions. Two index names separate the two indexing approaches:

- `es-lab-offers-flat-003`: `offers` uses the regular `object` type.
- `es-lab-offers-nested-003`: `offers` uses the `nested` type.

These are **two dedicated lab indices**, not for production data. Before creating them, check:

```http
HEAD /es-lab-offers-flat-003
HEAD /es-lab-offers-nested-003
```

If an index already exists, switch to an unused name and update it consistently across all related requests. Do not delete other data just to rerun the lab.

### Step 1 — Create an Index with Regular `object`

```http
PUT /es-lab-offers-flat-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "offers": {
        "type": "object",
        "properties": {
          "seller": { "type": "keyword" },
          "price_vnd": { "type": "long" },
          "in_stock": { "type": "boolean" }
        }
      }
    }
  }
}
```

In this index, `offers.seller` and `offers.price_vnd` are evaluated as multi-valued fields of the parent document. This indexing works if queries only check fields independently, but is insufficient when correlating conditions on **the same offer**.

### Step 2 — Ingest Three Products Using the Bulk API

`_bulk` uses **NDJSON** format: each `index` action line and document line sit on separate lines, and the payload ends with a trailing newline. Do not wrap everything in a JSON array.

```http
POST /es-lab-offers-flat-003/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch Fundamentals","offers":[{"seller":"alpha","price_vnd":100000,"in_stock":true},{"seller":"beta","price_vnd":300000,"in_stock":false}]}
{"index":{"_id":"p02"}}
{"sku":"LC-002","title":"Advanced Lucene","offers":[{"seller":"alpha","price_vnd":250000,"in_stock":true},{"seller":"beta","price_vnd":150000,"in_stock":true}]}
{"index":{"_id":"p03"}}
{"sku":"QD-003","title":"Practical Query DSL","offers":[{"seller":"alpha","price_vnd":90000,"in_stock":false},{"seller":"gamma","price_vnd":260000,"in_stock":true}]}

```

**Inspecting the Bulk response:** HTTP 200 for the overall request does not guarantee every item succeeded. Check that `errors` is `false`; if `true`, inspect `items[].index.status` and `items[].index.error` and fix failed items.

In the lab, make data immediately visible to search after Bulk:

```http
POST /es-lab-offers-flat-003/_refresh
GET /es-lab-offers-flat-003/_count
```

Expected `_count` is **3 parent documents** if the index is fresh and all three operations succeeded. Rerunning the same Bulk request with fixed `_id`s overwrites the three documents rather than creating extra logical documents.

### Step 3 — Run the Cross-Object Query on `object`

```http
GET /es-lab-offers-flat-003/_search
{
  "size": 10,
  "_source": ["sku", "title", "offers"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "offers.seller": "alpha" } },
        { "range": { "offers.price_vnd": { "gte": 200000 } } }
      ]
    }
  }
}
```

**Expected result: `p01`, `p02`, and `p03` are all returned.**

| ID | Has seller alpha? | Has offer price ≥ 200000? | Has *same* alpha offer ≥ 200000? | `object` Query Result |
|---|---|---|---|---|
| `p01` | Yes | Yes, beta 300000 | **No** | Business false positive |
| `p02` | Yes | Yes, alpha 250000 | **Yes** | True match |
| `p03` | Yes | Yes, gamma 260000 | **No** | Business false positive |

This is a **business-level false positive**: Elasticsearch behaved correctly according to its `object` index structure, yet that structure does not express the constraint "fields from the same offer."

### Step 4 — Create an Index with `nested` Mapping

```http
PUT /es-lab-offers-nested-003
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "offers": {
        "type": "nested",
        "properties": {
          "seller": { "type": "keyword" },
          "price_vnd": { "type": "long" },
          "in_stock": { "type": "boolean" }
        }
      }
    }
  }
}
```

This is a data-model change. Elasticsearch does not allow changing an existing `offers` field directly from `object` to `nested` in an existing index so old data automatically converts. We create a **new index** with the proper mapping.

### Step 5 — Reindex from the Flat Source to Nested

The `_source` in the flat index still holds the original object array, so `_reindex` can rebuild search structures in the new index:

```http
POST /_reindex?refresh=true
{
  "source": {
    "index": "es-lab-offers-flat-003"
  },
  "dest": {
    "index": "es-lab-offers-nested-003"
  }
}
```

With three source documents and an empty destination index, a successful response reports `created: 3`, `failures: []`. Always inspect `failures` and completion metrics before assuming all documents migrated.

**Note:** `_reindex` does not automatically copy source mappings/settings; that is why we created the destination index with the `nested` mapping **beforehand**. `refresh=true` makes results searchable immediately in the lab. For large production systems, plan timing, load throttling, concurrent-write syncing, and cutover separately.

Verify:

```http
GET /es-lab-offers-nested-003/_mapping
GET /es-lab-offers-nested-003/_count
GET /es-lab-offers-nested-003/_doc/p01
```

- `_mapping`: `offers.type` must be `nested`.
- `_count`: expected **3** parent documents.
- `GET _doc/p01`: `_source.offers` still holds the two-offer array just like the original data.

### Step 6 — Use a Nested Query for Exact Results

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 10,
  "_source": ["sku", "title", "offers"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller": "alpha" } },
            { "range": { "offers.price_vnd": { "gte": 200000 } } }
          ]
        }
      },
      "score_mode": "none"
    }
  }
}
```

**Correct result: only `p02`.** This is the core verification of the lesson.

Elasticsearch checks both `seller` and `price_vnd` **on each individual nested offer**. It promotes `p02` to the parent results only because the offer `{"seller":"alpha","price_vnd":250000,...}` satisfies both conditions simultaneously.

### Step 7 — Why Can't You Use a Flat Query on a Nested Index?

If you simply copy the `bool.filter` query from the flat index onto the nested index without wrapping it in a `nested` query, the clauses on `offers.seller` and `offers.price_vnd` **do not return parent documents as intended**.

Nested field values live inside hidden Lucene documents; querying from the parent requires a *block join* mechanism to link nested matches back to the parent. Elasticsearch provides the `nested` query as the standard tool for this.

**Technical takeaway:** `type: nested` and `nested` query syntax must go hand in hand. Switching the mapping while leaving old Query DSL untouched trades false positives for zero results.

## 5. `inner_hits`: Identifying Which Element Matched the Parent

A standard `nested` query returns the **parent document**. Its `_source.offers` may contain both matching and non-matching offers. For an application displaying the qualifying quote, you need to know **which nested offer** passed the filter.

Use `inner_hits`:

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller": "alpha" } },
            { "range": { "offers.price_vnd": { "gte": 200000 } } }
          ]
        }
      },
      "score_mode": "none",
      "inner_hits": {
        "name": "matching_offers",
        "size": 5
      }
    }
  }
}
```

Inspect the response:

- Outer `hits.hits[]` are parent documents, expected to contain `p02`.
- Inside `p02`'s hit, `inner_hits.matching_offers.hits.hits[]` holds the matching nested offer.
- `inner_hits` includes `_nested` metadata indicating the element's offset in the array; the inner hit's `_source` describes that specific nested object.
- On the sample data, the matching nested offer is `seller: "alpha", price_vnd: 250000`.

### Why Does `inner_hits` Matter?

If you omit `inner_hits` and return the entire `_source.offers`, the client also receives `beta: 150000` and could display the wrong price, misleading users into thinking every offer in the array matched the query.

A Java/Spring Data Elasticsearch application or REST backend that needs to **display the exact matching nested element** can use `inner_hits` or apply secondary filtering after reading the parent document. `inner_hits` is convenient but adds fetch and payload overhead; set a sensible `size` limit when a product has many offers.

**Do not treat `inner_hits` as independent top-level hits:** the primary unit of `_search` remains the parent document; inner hits are supplemental details attached to each parent hit.

## 6. Combining Conditions: Choosing the Right Nested Scope

### 6.1. One Offer Must Satisfy Three Conditions Together

Extended requirement: `seller = "alpha"`, `price_vnd >= 200000`, and `in_stock = true` on **the same offer**.

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "nested": {
      "path": "offers",
      "query": {
        "bool": {
          "filter": [
            { "term": { "offers.seller": "alpha" } },
            { "range": { "offers.price_vnd": { "gte": 200000 } } },
            { "term": { "offers.in_stock": true } }
          ]
        }
      },
      "score_mode": "none"
    }
  }
}
```

On the sample data, still only `p02` matches. All clauses sit in **the same nested `bool`**, so they are checked on the same offer.

### 6.2. Two Separate Nested Queries Can Still Match Different Elements

Consider this query:

```json
{
  "bool": {
    "filter": [
      {
        "nested": {
          "path": "offers",
          "query": { "term": { "offers.seller": "alpha" } }
        }
      },
      {
        "nested": {
          "path": "offers",
          "query": { "range": { "offers.price_vnd": { "gte": 200000 } } }
        }
      }
    ]
  }
}
```

This means:

1. The parent document has **at least one** offer from `alpha`.
2. The parent document has **at least one** offer with price ≥ 200000.

These are **two independent existential clauses**. They can still match different offers, returning `p01`, `p02`, and `p03`.

Thus, even with a `nested` mapping, to bind conditions to the same element you must place them **inside the same `nested` query**.

### 6.3. Combining Parent Document Conditions with Nested Conditions

For example, finding books whose title contains "Lucene" **and** that have an `alpha` offer ≥ 200000:

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Lucene" } }
      ],
      "filter": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "bool": {
                "filter": [
                  { "term": { "offers.seller": "alpha" } },
                  { "range": { "offers.price_vnd": { "gte": 200000 } } }
                ]
              }
            },
            "score_mode": "none"
          }
        }
      ]
    }
  }
}
```

Expected result is `p02`. The `title` condition evaluates against the **parent document**, while the `offers.*` group evaluates against the **nested offer**; the Query DSL structure mirrors each condition's scope.

## 7. The `must_not` Trap in Nested Queries

A subtle mistake is placing `must_not` **inside** a nested query and assuming it excludes every parent document that contains a disallowed offer.

### 7.1. What `must_not` Inside `nested` Actually Means

Example:

```json
{
  "nested": {
    "path": "offers",
    "query": {
      "bool": {
        "must_not": [
          { "term": { "offers.seller": "gamma" } }
        ]
      }
    }
  }
}
```

This query finds **parent documents that have at least one nested offer not from `gamma`**. Document `p03` also has an `alpha` offer, so it **is still returned** even though the same parent document has a `gamma` offer.

That happens because a `nested` query returns the parent whenever **at least one** nested child matches. Excluding one child via `must_not` does not exclude its siblings.

### 7.2. How to Exclude Products Having Any `gamma` Offer?

Place `must_not` at the **parent document level**, wrapping a positive nested query:

```http
GET /es-lab-offers-nested-003/_search
{
  "_source": ["sku", "title"],
  "query": {
    "bool": {
      "must_not": [
        {
          "nested": {
            "path": "offers",
            "query": {
              "term": { "offers.seller": "gamma" }
            }
          }
        }
      ]
    }
  }
}
```

On the sample dataset, the result is **`p01` and `p02`**; `p03` is excluded because it has at least one `gamma` offer.

| Business Requirement | Appropriate Negation Placement |
|---|---|
| Has an offer from `alpha` and **that** offer is not out of stock | `must_not` inside the same `nested` query alongside the `alpha` seller condition |
| Does not have any offer from `gamma` anywhere in the product | `bool.must_not` at the parent level wrapping a positive `nested` query for `gamma` |

Distinguishing these two forms of negation prevents "does not have X" filters from returning wrong matches even when using `nested`.

## 8. Relevance: `score_mode` When Nested Fields Contain Text

In the lab, `seller` is `keyword` and `price_vnd` is numeric, so we mainly used filters. However, a nested offer might have a `text` `note` or `description` field for full-text search.

If a nested query computes relevance scores, multiple nested children within one parent can produce different scores. The `score_mode` parameter controls how scores from matching nested children combine to contribute to the parent's score:

| `score_mode` | Meaning |
|---|---|
| `avg` | Average score of matching nested children |
| `max` | Highest child score |
| `min` | Lowest child score |
| `sum` | Sum of matching nested child scores |
| `none` | Contributes no score from the nested query |

Conceptual example if `offers.note` is mapped as `text`:

```json
{
  "nested": {
    "path": "offers",
    "query": {
      "match": { "offers.note": "fast delivery" }
    },
    "score_mode": "max"
  }
}
```

`score_mode: "max"` fits when a product should rank primarily by its best-matching offer. Choosing between `avg`, `sum`, and `max` is a relevance decision that should be evaluated against real data and queries.

**Note:** `_score` from a nested query is not the sum of `price_vnd`; price is business numeric data, whereas score is search relevance computed by the engine. When only filtering by price or seller, `filter` and `score_mode: none` better express intent.

## 9. Nested Sort: Picking the Price from the Right Offer Subset

Suppose we need to **sort products by seller `alpha`'s offer price ascending**. Each product has multiple offers; sorting must pick the price **within the `nested` path** restricted to that seller.

Using our nested index:

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 10,
  "_source": ["sku", "title"],
  "query": {
    "match_all": {}
  },
  "sort": [
    {
      "offers.price_vnd": {
        "order": "asc",
        "mode": "min",
        "nested": {
          "path": "offers",
          "filter": {
            "term": { "offers.seller": "alpha" }
          }
        }
      }
    }
  ]
}
```

`alpha`'s price per product:

| ID | Alpha's Price | Ascending Sort Position |
|---|---:|---:|
| `p03` | 90000 | 1 |
| `p01` | 100000 | 2 |
| `p02` | 250000 | 3 |

Expected order: **`p03` → `p01` → `p02`**. `nested.filter` ensures only `alpha`'s offers are considered; `mode: "min"` determines which value is used if a product has multiple `alpha` offers.

If you omit `nested.filter`, sorting could use another seller's price, breaking business order. When a product has **no offer** matching the filter, decide how missing values should be handled (sort last, exclude via query, etc.).

## 10. Nested Aggregations and `reverse_nested`

### 10.1. Why Not Use a Flat Aggregation on a Nested Field?

If you want to count **offers per seller**, placing a `terms` aggregation directly at the root level on `offers.seller` in a nested mapping will not traverse nested documents properly. You must switch from the parent context into the nested context using a `nested` aggregation.

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 0,
  "aggs": {
    "all_offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "offers_by_seller": {
          "terms": {
            "field": "offers.seller",
            "size": 10
          }
        }
      }
    }
  }
}
```

The dataset has **6 offers** (2 per product):

- Seller `alpha`: **3 offers**.
- Seller `beta`: **2 offers**.
- Seller `gamma`: **1 offer**.

`all_offers.doc_count` is **6**, because the aggregation runs in the **nested context**, counting nested documents rather than product documents.

### 10.2. `reverse_nested` Steps Back Up to Count Parent Documents

Inside a seller bucket, the business often wants to count **how many distinct products** have an offer from that seller, rather than the number of offers. If a product has two offers from the same seller, nested offer count and product count differ.

Use `reverse_nested` to step back from nested documents to parent documents:

```http
GET /es-lab-offers-nested-003/_search
{
  "size": 0,
  "aggs": {
    "all_offers": {
      "nested": {
        "path": "offers"
      },
      "aggs": {
        "by_seller": {
          "terms": {
            "field": "offers.seller",
            "size": 10
          },
          "aggs": {
            "unique_products": {
              "reverse_nested": {}
            }
          }
        }
      }
    }
  }
}
```

Meaning:

- `by_seller.buckets[].doc_count`: number of **nested offers** for that seller.
- `by_seller.buckets[].unique_products.doc_count`: number of associated **parent documents** within that bucket.

In our current dataset, each seller appears at most once per product so both numbers happen to match: alpha 3, beta 2, gamma 1. If we add a second `alpha` offer to `p02`, `alpha`'s nested offer count rises to 4 while the product count with `alpha` stays 3.

**Remember the scope:** aggregations placed inside `nested` operate on nested documents, while `reverse_nested` brings semantics back to the parent level. Always verify your scope before interpreting `doc_count` as a "product" count.

### 10.3. Price Statistics per Seller

You can add `min`, `max`, or `avg` aggregations on `offers.price_vnd` inside the seller bucket, for instance:

```json
{
  "avg_price": {
    "avg": {
      "field": "offers.price_vnd"
    }
  }
}
```

Place this aggregation **inside each seller's nested `terms` bucket** to compute the average over that seller's own offers. For `alpha`, sample prices 100000, 250000, and 90000 give:

\[
\frac{100000 + 250000 + 90000}{3}
= 146666.67\ \text{VND (approx.)}.
\]

Actual Elasticsearch output is a floating-point number; decimal formatting depends on JSON representation.

## 11. How Does Nested Data Consume Extra Resources?

### 11.1. Parent Documents Are Not All Lucene Documents

For a product with two nested offers:

- One Lucene document represents the **parent product**.
- Two hidden Lucene documents represent the **two nested offers**.

If all three products in the lab have two offers each, physical Lucene documents correspond to **9** (3 parents + 6 nested) in a clean state prior to edits, deletes, or merges. However:

```http
GET /es-lab-offers-nested-003/_count
```

still returns **3 parent documents** according to business document counting.

Certain Lucene-level stats, such as `docs.count` in `_cat/indices`, can include hidden nested documents and segment-state details. Do not unconditionally treat that figure as equivalent to `_count` for products.

### 11.2. Nested Adds Overhead

| Aspect | Regular `object` | `nested` |
|---|---|---|
| Subfield correlation per array element | Not guaranteed in combined queries | Preserved with a properly scoped `nested` query |
| Lucene document count | Typically one document per parent | Adds a hidden document per nested object |
| Query DSL | References field paths directly | Must wrap in a `nested` query, using block joins |
| Aggregations | Parent-level aggregations on fields | Requires `nested`; `reverse_nested` available |
| Displaying matching elements | Can filter manually from `_source` | Provides `inner_hits`, at extra fetch cost |
| Write/update cost | Fewer Lucene docs typically | Updating nested elements can re-index parent and related nested children |
| Complexity | Simple | Higher across mappings, queries, sorting, and aggregations |

Elasticsearch enforces limits to prevent nested abuse, such as the number of distinct nested fields in a mapping or nested objects per document. Setting names, defaults, and exact behavior can vary by version. Before allowing tens of thousands of nested elements per document, verify applicable limits and benchmark.

### 11.3. Is Updating a Nested Element Truly "In-Place"?

The business document is still managed under the parent `_id`. To change `beta`'s offer price in `p01`, you can use the Update API with a script or resend the edited source document.

Important to understand: Lucene organizes nested objects as hidden documents alongside the parent; updating a nested value does not simply overwrite a few bytes of one child in an immutable segment. At the indexing layer, changes typically re-index the parent document and its related nested documents.

If each product has thousands of offers updating continuously and independently, this cost becomes significant. In that case, consider **splitting offers into separate documents/indices**, designing application-level query/merge logic, or using a suitable relational store.

### 11.4. Reindexing When Changing `object` to `nested`

Once `offers` is mapped as `object` in an existing index, a simple mapping update generally **cannot** convert it to `nested`. Lucene documents already indexed do not rebuild themselves into the new structure.

Conceptual safe migration workflow:

```mermaid
flowchart LR
    A["Old index: offers is object"] --> B["Create new index: offers is nested"]
    B --> C["Reindex / re-ingest from _source"]
    C --> D["Compare parent counts and business queries"]
    D --> E["Controlled alias / application cutover"]
```

If the old index continues receiving writes during `_reindex`, plan how concurrent changes are synced, or coordinate/pause writes before cutover. Snapshots and recovery must also be part of operational procedures; `_reindex` does not handle concurrent-write synchronization on its own.

## 12. When to Use `object`, `nested`, or Another Design?

### 12.1. Use `object` When...

- A field holds **a single object** and subfield queries have no cross-element ambiguity.
- An object array is stored solely for display, and Elasticsearch never combines conditions across attributes **of the same element**.
- Field values are queried independently with no requirement to preserve per-element pairs.
- Simplicity is prioritized and tests verify flat queries meet business requirements.

Example storing a single primary supplier per product:

```json
{
  "supplier": {
    "id": "SUP-01",
    "country": "VN"
  }
}
```

Here `object` is usually the right choice.

### 12.2. Use `nested` When...

- There is an **array of objects** and a query must require multiple attributes on **the same element**.
- You need to retrieve matching elements via `inner_hits`.
- You need nested aggregations or sorting on attributes of individual array elements.
- The nested object count is bounded and parent update frequency does not cause unacceptable cost.

Examples: offers, product variants, project member lists with per-project roles, or conditions like "an order line item has both a specific SKU and quantity."

### 12.3. Consider Separate Documents/Indices When...

- Each parent has very many children and children update independently and frequently.
- Children need to be searched, paginated, updated, access-controlled, or lifecycle-managed as standalone entities.
- Data and queries no longer fit a single large source document embedding every child.

If you split offers into separate documents—each carrying `product_id`—finding products with matching offers requires handling the relationship differently: the application can search offers and look up matching products, or use a join model suited to real constraints. Elasticsearch does not behave like a relational database with arbitrary cross-index joins.

In some cases, Elasticsearch's `join` parent-child field within **the same index** can be evaluated if children need independent management and you understand its routing/performance constraints. Still, parent-child joins also incur query overhead and are not automatically better than `nested`. Use them only when workload benchmarks justify the model.

### 12.4. Does `flattened` Solve the Same Problem?

The `flattened` type suits objects with flexible or unpredictable key names, helping curb mapping explosion. However, `flattened` **does not provide "two conditions must match the same object array element" semantics** like `nested`. Never replace `nested` with `flattened` just to save cost without re-evaluating business query correctness.

## 13. Query Failures and Diagnostic Signs

| Symptom | Likely Cause | How to Check |
|---|---|---|
| Searching for seller `alpha` + high price returns a product whose high price belongs to `beta` | `offers` is mapped as `object` and query combines clauses at parent level | Check `GET /index/_mapping`, compare individual offers in `_source` |
| Switched `offers` to `nested` but old query returns nothing | Query lacks `nested.path` | Wrap all related clauses inside a `nested` query |
| Two separate `nested` queries still yield cross-matched results | Two nested queries check two independent existential clauses | Combine clauses inside one `nested.query.bool` |
| `inner_hits` is missing | Query lacks `inner_hits`, wrong path name, or no nested match | Check mapping, `path`, nested query clauses, and hits |
| `must_not` inside `nested` still returns products with a forbidden seller | Another nested child doesn't match the forbidden condition and satisfies negation | Put `bool.must_not` at the parent level wrapping a positive nested query |
| Aggregation by seller returns empty or wrong results | Not inside a nested context | Use a `nested` aggregation before `terms` |
| Aggregation `doc_count` is higher than product count | Counting nested offers rather than parents | Use `reverse_nested` to count parents when needed |
| `_cat/indices` differs from `_count` | Lucene docs include hidden nested docs and possibly deleted docs | Distinguish Lucene metrics from business documents |
| Price sorting by seller is wrong | Missing `nested.path` or `nested.filter` | Sort only over nested offers matching the target seller |
| Bulk reports partial success | Mapping/type mismatch or item failure | Check `errors` and `items[].index.error` |
| Error saying path is not mapped as nested | Field is `object` or path is wrong | Inspect mapping before writing nested queries |
| Update cost rises for products with many children | Every nested object adds a Lucene doc; parent updates re-index | Benchmark; consider splitting children if updated independently often |

### Quick Diagnostic Flow

```mermaid
flowchart TD
    A["Does the query need multiple conditions on the same element?"] -->|No| B["object may be sufficient"]
    A -->|Yes| C{"Is the field mapped as nested?"}
    C -->|No| D["Create a new index with nested and reindex"]
    C -->|Yes| E{"Are the conditions inside the same nested query?"}
    E -->|No| F["Combine conditions in a single nested bool"]
    E -->|Yes| G["Run query, compare inner_hits and _source"]
    G --> H["Verify sort / nested aggregations if needed"]
```

In real systems, always test with **counterexample data**: at least one parent where one seller satisfies condition A and a different seller satisfies condition B. Testing only the "happy path" like `p02` will never catch cross-object matching bugs.

## 14. Notes on Java or Spring Data Elasticsearch Integration

Elasticsearch search APIs enforce the same mapping/query semantics regardless of whether requests come from Kibana, the Java HTTP client, or Spring Data Elasticsearch.

Suppose an application has a `Product` entity containing `List<Offer> offers`:

- The Java type only models in-memory structure; **it does not guarantee Elasticsearch treats the field as `nested`**.
- The Elasticsearch mapping for `offers` must explicitly declare `type: nested`, via JSON mapping or the library's mapping mechanism.
- Java-side queries must construct a proper `nested` clause with `path: "offers"` containing all conditions that must match the same element.
- When the UI displays which offer caused the product to match, consider `inner_hits` or explicit source-data handling.
- When migrating a model from `object` to `nested`, rebuild the index/mapping and run a data migration; simply editing a Java class field annotation will not convert an existing Lucene index.

Additionally, **nested child mappings** still need proper field types: seller as `keyword` for exact filtering; price as `long` for `range`, sorting, and aggregations; offer note as `text` if analyzer/relevance is needed; and vector data needs appropriate mappings when working with vector search.

## 15. Self-Check Questions

1. `p01`'s `offers` array has `alpha` at 100000 and `beta` at 300000. Why does a flat query `seller = alpha AND price >= 200000` match `p01`?
2. When `offers` is `nested`, how is each array element indexed differently from regular `object`?
3. Why does switching `bool.must` to `bool.filter` on an `object` mapping fail to fix false positives?
4. On the three sample documents, which product IDs should a correct `nested` query return?
5. Why can two separate `nested` queries—one for `seller = alpha` and one for `price >= 200000`—still reproduce the cross-matching bug?
6. What extra information does `inner_hits` return compared to the parent's `_source`?
7. If you want to exclude products containing **any** `gamma` offer, at which level should `must_not` be placed?
8. When is `score_mode: none` useful? When might `score_mode: max` be appropriate?
9. How do you sort products by **`alpha`'s price**, rather than any other seller's price?
10. What is the nested aggregation `all_offers.doc_count` in the lab? And what is `GET /index/_count`?
11. What problem does `reverse_nested` solve when a product has multiple offers from the same seller?
12. Why can continuously updating thousands of nested offers inside one parent be expensive?
13. Can you convert `offers` from `object` to `nested` via a single field-type update command and have old data convert automatically?
14. For an object with flexible keys, does `flattened` preserve per-element array correlation like `nested`?
15. If a Java entity contains `List<Offer>`, why must you still verify the mapping and Query DSL on Elasticsearch?

**Suggested Answers:**

1. Because fields are evaluated independently on the parent, taking `seller` from the first offer and `price` from the second.
2. Each nested element gets its own hidden Lucene document and is joined to the parent at query time.
3. `must`/`filter` do not restore object boundaries lost in an `object` mapping.
4. Only `p02`.
5. Two `nested` clauses express two independent "child exists" conditions; they must be combined inside one `nested` query to match the same child.
6. Which specific nested child matched, along with its position in the array.
7. At the parent level, wrapping a positive `nested` query for `gamma` inside `bool.must_not`.
8. `none` for filtering without scoring; `max` for relevance driven by the single best-matching child.
9. Use a nested sort on `offers.price_vnd` with `path: offers` and a nested filter for `seller = alpha`.
10. Nested documents = **6 offers**, parent documents = **3 products**.
11. Shifts counting semantics from nested offers back to parent products per bucket.
12. Extra Lucene documents exist, and editing a nested element triggers re-indexing the parent and related children.
13. No; create a new index with a `nested` mapping and reindex/re-ingest.
14. No.
15. Java types do not enforce Lucene nested semantics; mappings and queries must align.

## 16. Takeaway

**`object` breaks the link between fields of individual array elements in combined queries; `nested` preserves that link, provided all clauses meant to match the same element reside inside a single `nested` query with the right `path`.**

The workflow for this problem is:

```text
Business requirement: "same single element"
    → Choose nested mapping for the object array
    → Ingest / reindex source JSON
    → Wrap conditions inside one nested query
    → Verify inner_hits and parent results
    → Use nested sort/aggregations as needed
    → Measure data and query costs on real workloads
```

As you move on to **mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, query optimization, and shard management**, always identify **the unit a condition must match**: the whole parent document or a specific nested child. This is also a core design choice when building Java/Spring Data Elasticsearch APIs to ensure accurate search, accurate analytics, and avoid subtle business-logic bugs.
