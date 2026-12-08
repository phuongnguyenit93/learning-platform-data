# Join Fields, Parent-Child Relationships, and Query Costs

## 1. The Problem: When Does One Document Need to Reference Another?

In the **Document Modeling** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we examine how to model related data inside a document search system. Elasticsearch is optimized for **indexing and querying documents**, spanning full-text search with analyzers and Query DSL, relevance ranking, aggregations, vector search, and distributed shard operations. The **`join` field** mechanism is a deliberate exception: it allows representing **parent-child relationships** between documents stored in **the same index**.

Suppose an e-commerce platform has:

- A **product** with `title`, `category`, `brand`, and `price`.
- Thousands of **reviews** for that product, each having `review_text`, `rating`, and `created_at`.
- Products change rarely, whereas reviews are added, edited, or deleted frequently.

Business requirements: "Find products that have a review mentioning *noise cancelling*" or "Find all reviews of products in the `audio` category." If you embed every review into one product JSON document, editing a single review can force re-indexing the root document along with the entire review list. Splitting reviews into independent documents lets each review update individually, but querying across the relationship incurs join overhead.

Elasticsearch supports this pattern via the `join` mapping field type. However, **`join` is not equivalent to a SQL JOIN**: it is constrained by index, shard, and routing rules and carries high memory/CPU cost. For many systems, **denormalization** or `nested` is more efficient.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the differences between **object**, **nested**, **join field**, and **separate denormalized documents**.
2. Create a `join` mapping and index parent-child documents with proper `routing`.
3. Use `has_child`, `has_parent`, and `parent_id` for basic relational queries.
4. Analyze how **global ordinals**, child counts, shards, and refreshes affect performance.
5. Identify limitations around updates, deletes, consistency, relevance scoring, and aggregations.
6. Select a data model based on read/write ratio, child count, update frequency, and SLAs.

> **Scope:** This lesson uses a single-level `product → review` relationship in one Elasticsearch index. REST examples illustrate versions of Elasticsearch that support the `join` field. Always verify against your actual mapping and client before deploying to production.

## 2. Elasticsearch Does Not Operate Like a Relational Database

In a relational database, you can use separate tables and a foreign key:

```sql
SELECT DISTINCT p.id, p.name
FROM products p
JOIN reviews r ON r.product_id = p.id
WHERE r.review_text LIKE '%noise cancelling%';
```

That SQL snippet merely illustrates joining two tables; a real app would use full-text search or other predicates. Elasticsearch lacks foreign keys, multi-row transactions, and general-purpose SQL JOINs across arbitrary datasets in different indices.

A relationship in Elasticsearch can be modeled in several ways:

| Model | How Data Is Stored | When Worth Considering |
|---|---|---|
| **Denormalized document** | Copies related data into the searchable document | Read-heavy workloads where duplicated data changes rarely |
| **Object** | Nested JSON properties inside the root document | Single objects or cases where per-element correlation is unneeded |
| **Nested** | Object list stored as hidden Lucene documents in the same block as root | Must query individual array elements accurately; children change infrequently |
| **Parent-child via `join` field** | Parent and child are **separate Elasticsearch documents** in **the same index and shard** | Large child counts, frequent independent child updates, cross-relation queries needed |
| **Separate indices + app-side join** | Parent and child in different indices; app queries and merges by ID | Clear system boundaries and bounded result sizes to merge |

Key insight: the `join` mechanism is **a search-oriented modeling strategy**, not a way to turn Elasticsearch into an RDBMS. Start from real query patterns before choosing a schema.

## 3. What Is a Join Field?

`join` is a **field type in an Elasticsearch mapping** that declares one or more parent-child relationships between **logical document types** inside a single index.

Example relationship:

```text
product (parent)
  ├── review r-201 (child)
  ├── review r-202 (child)
  └── review r-203 (child)
```

A `product` document and `review` documents are stored under separate `_id`s. The `relation` field holds the document's role:

- Parent document: `"relation": "product"`.
- Child document: `"relation": {"name": "review", "parent": "p-101"}`.

The relationship is declared in the mapping:

```json
{
  "relation": {
    "type": "join",
    "relations": {
      "product": "review"
    }
  }
}
```

Internally, Elasticsearch uses auxiliary structures to query by parent ID. Internal fields such as `relation#product` store parent identifiers for the relationship. Users primarily interact via `relation` and the corresponding Query DSL.

### 3.1. Critical Design Constraints

1. **Parent and child must live in the same index.** You cannot use a `join` field to join index A directly with index B, much less across clusters.
2. **Parent and child must be routed to the same shard.** Every child write requires appropriate `routing`, typically the root ancestor's `_id`.
3. **An index can have only one `join` field** in its mapping, though that field can define multiple relations.
4. **A document can have only one parent in a join relation**; one parent can have many children.
5. **No foreign keys or automatic cascade deletes** like an RDBMS. The application is responsible for referential integrity and cleanup/update workflows.
6. Elasticsearch supports limited multi-level extensions, but adding multiple parent-child levels incurs high cost and is not a default choice.

### 3.2. Why Is Same-Shard Placement Mandatory?

Elasticsearch distributes each index across multiple primary shards. If a parent lands on shard 0 while its child lands on shard 2, a join query would require distributed cross-shard joining, which Elasticsearch's join mechanism does not perform.

```mermaid
flowchart TB
    R["routing = p-101"] --> H["Compute target shard"]
    H --> S0["Shard A"]
    P["Product p-101"] --> S0
    C1["Review r-201"] --> S0
    C2["Review r-202"] --> S0
    S0 --> J["Join executes within shard scope"]
    S1["Shard B: other products"] -. "No automatic cross-shard join" .-> J
```

The diagram shows logical placement. Actual shard assignment depends on the routing hash and primary shard count. The rule is that **the same routing key must place parent and children in the same shard group**. Replica shards mirror each shard group and do not alter the routing requirement.

## 4. Creating an Index with a Join Mapping

The following example creates a test index named `catalog-join-lab`. We configure `2` primary shards so routing behavior is observable; replica count can be adjusted for your number of running data nodes.

```http
PUT /catalog-join-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "relation": {
        "type": "join",
        "relations": {
          "product": "review"
        }
      },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "review_text": { "type": "text" },
      "rating": { "type": "byte" },
      "created_at": { "type": "date" }
    }
  }
}
```

This is an **explicit** mapping, preventing field types from shifting based on the first payload:

- `title` and `review_text` are `text` for analysis and full-text search.
- `category` is `keyword` for exact filtering and aggregations.
- `price` is `long` (integer currency units), `rating` is a small integer, and `created_at` is a date.
- `relation` defines the `product` or `review` role; it is not `nested`.
- `dynamic: "strict"` rejects unmapped fields, catching lab ingest mistakes early.

**Note:** `number_of_replicas: 0` merely simplifies a single-node lab. For failover tests or production, design appropriate replicas and backup procedures. Replicas **are not snapshots**.

### 4.1. Inspecting the Mapping

```http
GET /catalog-join-lab/_mapping
```

Expect `relation.type = "join"` and `relation.relations.product = "review"`. If the index already exists with a different mapping, `PUT /catalog-join-lab` will fail; do not overwrite an index holding existing data to run the lab.

## 5. Indexing Parent Documents

Parent documents specify the relation name as a string:

```http
PUT /catalog-join-lab/_doc/p-101?routing=p-101&refresh=wait_for
{
  "relation": "product",
  "title": "Noise-Cancelling Bluetooth Headphones",
  "category": "audio",
  "price": 1490000,
  "created_at": "2026-11-01"
}
```

Create a second product:

```http
PUT /catalog-join-lab/_doc/p-102?routing=p-102&refresh=wait_for
{
  "relation": "product",
  "title": "Wireless Mechanical Keyboard",
  "category": "accessories",
  "price": 890000,
  "created_at": "2026-11-02"
}
```

We pass `routing` explicitly on parents as well to keep consistency clear. In this single-level relation, a child's `routing` equals its parent's `_id`.

Without explicit routing on the parent, Elasticsearch defaults to using `_id` to pick the shard. Still, in real applications, consistent explicit routing is easier to audit, especially when write pipelines are complex or multi-level relations exist.

### 5.1. Inspecting Parent Documents

```http
GET /catalog-join-lab/_doc/p-101?routing=p-101
GET /catalog-join-lab/_doc/p-102?routing=p-102
```

The Index/Get API response includes `_id`, `_index`, `_source`, and metadata such as `_routing`. If you need to see which shard holds a document, you can inspect shard routing, though code should never depend on fixed shard numbers across clusters with different configurations.

## 6. Indexing Child Documents and Routing Rules

Child documents declare both the **child type name** and the **parent ID** inside the `relation` field:

```http
PUT /catalog-join-lab/_doc/r-201?routing=p-101&refresh=wait_for
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "Great noise cancelling on the metro",
  "rating": 5,
  "created_at": "2026-11-10"
}
```

Add two more reviews:

```http
PUT /catalog-join-lab/_doc/r-202?routing=p-101&refresh=wait_for
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "Clear sound, good battery, slightly warm to wear",
  "rating": 4,
  "created_at": "2026-11-12"
}

PUT /catalog-join-lab/_doc/r-203?routing=p-102&refresh=wait_for
{
  "relation": {
    "name": "review",
    "parent": "p-102"
  },
  "review_text": "Smooth typing and stable wireless connection",
  "rating": 5,
  "created_at": "2026-11-15"
}
```

Remember:

- For `r-201` and `r-202`, `routing=p-101` places both on the same shard as `p-101`.
- For `r-203`, `routing=p-102` co-locates it with `p-102`.
- `relation.parent` identifies the **logical parent ID**; `routing` determines the **physical shard**.
- Both must agree. Elasticsearch does not enforce parent ID/routing consistency the way an RDBMS enforces foreign key constraints.

### 6.1. Reading, Updating, and Deleting Children Require Routing

Fetch a child document:

```http
GET /catalog-join-lab/_doc/r-201?routing=p-101
```

Update the review content:

```http
POST /catalog-join-lab/_update/r-201?routing=p-101&refresh=wait_for
{
  "doc": {
    "rating": 4,
    "review_text": "Good noise cancelling but gets slightly warm over long sessions"
  }
}
```

None of these requests had to resend the product's entire review list. That is the core advantage of independent child documents. Even so, **updating a Lucene document still creates a new internal version and re-indexes it**, rather than modifying a few bytes in place.

Delete a review:

```http
DELETE /catalog-join-lab/_doc/r-203?routing=p-102&refresh=wait_for
```

If you need `r-203` for later exercises, recreate it with the request above. For the query labs below, we only need `r-201` and `r-202` to demonstrate the `product → review` relationship.

**Do not delete a parent before handling its children** if your system requires referential integrity. Elasticsearch does not cascade-delete child documents when a parent is removed. Deletion workflows must follow business rules and handle errors explicitly.

### 6.2. Routing Errors Directly Corrupt Query Results

Suppose a request tries to create `r-204` without `routing`:

```http
PUT /catalog-join-lab/_doc/r-204
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "New review",
  "rating": 4
}
```

A child write without routing like this will be rejected because a routing value is required. A more dangerous scenario is passing **a different routing value than the parent's**:

```http
PUT /catalog-join-lab/_doc/r-205?routing=p-102
{
  "relation": {
    "name": "review",
    "parent": "p-101"
  },
  "review_text": "Data indexed with wrong routing",
  "rating": 4
}
```

Because `routing=p-102` does not match `p-101`, the child can end up on a shard that does not contain its parent; join behavior breaks or misses the link. With hashing, two different routing keys can occasionally collide on the same shard by coincidence, so **never rely on a single test request appearing to work as proof that routing is correct**. Applications must enforce the canonical routing key from the start.

If you discover documents indexed with wrong routing, fix them through a controlled read/delete/re-index workflow or full reindex; `_routing` cannot be arbitrarily edited "in place."

## 7. `has_child` Query: Finding Parents from Child Data

Business question: "Which products have **at least one review** containing the phrase 'noise cancelling'?"

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "noise cancelling"
        }
      },
      "score_mode": "none"
    }
  }
}
```

Meaning:

- `type: "review"` specifies the **child type**.
- `query` runs against **child documents**.
- `has_child` maps matching children back to their corresponding **parent documents** to return.
- `score_mode: "none"` ignores child relevance scores when scoring parents from the join branch; appropriate when only existence matters.

With the sample data remaining after section 6, product `p-101` matches if the analyzer and query tokenize the review words as expected.

### 7.1. Combining Conditions on Parent and Child

A store wants only products in the `audio` category that have a review mentioning "noise cancelling":

```http
GET /catalog-join-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        {
          "has_child": {
            "type": "review",
            "query": {
              "match": {
                "review_text": "noise cancelling"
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

`bool.filter` works well for hard criteria that should not affect `_score`. Using `filter` **does not eliminate join cost**; it only prevents the clause from contributing to relevance scoring and may enable certain optimizations.

### 7.2. Thresholds on Matching Child Counts

`has_child` supports bounds like `min_children` and `max_children` to require the number of matching child documents to fall within a range:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "range": {
          "rating": {
            "gte": 4
          }
        }
      },
      "min_children": 2,
      "score_mode": "none"
    }
  }
}
```

This example finds parents with at least two reviews having `rating >= 4`, **not** total reviews regardless of query criteria. Thresholds add counting/matching work across children and should be benchmarked on realistic data.

### 7.3. Fetching Sample Matching Children via `inner_hits`

If the UI wants to show "why this product matched," fetch a few matching reviews:

```http
GET /catalog-join-lab/_search
{
  "size": 10,
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "noise cancelling"
        }
      },
      "score_mode": "none",
      "inner_hits": {
        "name": "matching_reviews",
        "size": 2
      }
    }
  }
}
```

`inner_hits` helps surface matching children but adds fetch, pagination, and serialization cost. Cap `size` and filter returned `_source` fields. Never fetch thousands of children per parent hit on a search results page.

## 8. Relevance Scoring When Searching Parents from Children

With `has_child`, the parent document's score depends on `score_mode`:

| `score_mode` | General Meaning |
|---|---|
| `none` | Do not use child scores in parent score from the join branch |
| `avg` | Average score of matching children |
| `max` | Highest matching child score |
| `min` | Lowest matching child score |
| `sum` | Sum of matching child scores |

Example using the highest review score:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "noise cancelling"
        }
      },
      "score_mode": "max"
    }
  }
}
```

The parent receives relevance signals from children. However, each review's BM25 score depends on analyzers, field length, term statistics, and shard distribution. A higher review `_score` does not mean a higher star rating; `_score` reflects **text match relevance**, not product quality.

If you want to rank products by `title` match plus review signals, design an explicit Query DSL/boost/reranking strategy and test it on an evaluation dataset. Choosing `sum` can unfairly favor products with huge numbers of reviews even when average relevance is weak.

## 9. `has_parent` Query: Finding Children from Parent Data

The reverse direction: "Retrieve reviews belonging to products with `category = audio`."

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "term": {
          "category": "audio"
        }
      },
      "score": false
    }
  }
}
```

Explanation:

- `parent_type` names the parent role in the join relation.
- `query` runs against parent documents.
- Returned hits are **child documents** whose parent matches the query.
- `score: false` prevents parent relevance scores from propagating to children. If parent relevance is genuinely needed, evaluate `score: true` and measure its cost.

This query is useful when the UI works with **reviews** but needs to filter by **product** attributes.

### 9.1. Combining Conditions on Child and Parent

For example, fetching reviews rated at least 4 stars for products in the `audio` category:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "range": {
            "rating": {
              "gte": 4
            }
          }
        },
        {
          "has_parent": {
            "parent_type": "product",
            "query": {
              "term": {
                "category": "audio"
              }
            },
            "score": false
          }
        }
      ]
    }
  }
}
```

When results are large, apply pagination, stable sorting, and child-level filters such as `created_at` to bound scanned data.

### 9.2. Limitations of `has_parent`

If many parents match the condition, mapping across to all their children can be resource-intensive. An application that frequently filters reviews by `category` should consider **copying `category` onto each review** (denormalization) instead of running `has_parent` on every query. When a product changes category, the pipeline must update its reviews—the classic trade-off between **read cost** and **duplicated-data update cost**.

## 10. `parent_id` Query: Finding Children of a Specific Parent

If you already know the product's `_id`, you do not need a join query to find its reviews:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "parent_id": {
      "type": "review",
      "id": "p-101"
    }
  }
}
```

`parent_id` is a dedicated query type for finding children of a specific parent ID, where `type` is the **child type name**.

You can restrict the search to a single shard using routing:

```http
GET /catalog-join-lab/_search?routing=p-101
{
  "query": {
    "parent_id": {
      "type": "review",
      "id": "p-101"
    }
  }
}
```

Because `p-101`'s children were indexed with `routing=p-101`, passing the same routing at search time avoids fanning out to unrelated shards. This is a useful optimization when the parent ID is known, though routing **is not an access-control mechanism** and never replaces document authorization checks.

### 10.1. Can You Use a Regular `parent_id` Keyword Field Instead of `join`?

Yes. A design without `join` can store reviews like:

```json
{
  "product_id": "p-101",
  "review_text": "Good noise cancelling",
  "rating": 4
}
```

With `product_id` mapped as `keyword`, the application queries directly:

```http
GET /reviews-denorm/_search
{
  "query": {
    "term": {
      "product_id": "p-101"
    }
  }
}
```

This assumes `reviews-denorm` has been created and populated. It is **not** a join query and is usually simpler when you only need "reviews by product ID"; if filtering by parent attributes is also required, you can copy those attributes onto child documents or issue a two-step lookup.

## 11. Joins and Global Ordinals: Where the Cost Comes From

A signature cost of parent-child relationships comes from **global ordinals**. Lucene organizes terms per segment; to execute joins efficiently, Elasticsearch maps parent IDs across all segments of a shard.

Conceptually:

```text
Lucene segment A: parent IDs → local ordinals
Lucene segment B: parent IDs → local ordinals
                    |
                    v
      Per-shard global ordinal mapping
                    |
                    v
        has_child / has_parent join
```

**Global ordinals consume memory and CPU** to build and maintain lookup structures. Join fields typically build them **eagerly** on refresh to avoid paying that cost on the first query; the `eager_global_ordinals` setting controls when this work happens.

### 11.1. Why Can Refresh Become Expensive?

After an indexing batch or child updates, a refresh can force rebuilding structures to reflect newly created segments. When there are many distinct parent IDs, many segments, and high churn, this work consumes memory/CPU, lengthens refresh times, and degrades latency for concurrent requests.

Do not assume every new document simply appends one ordinal in a trivial manner; internal behavior depends on segments, caches, and version. What matters is observing **the interplay among update rate, refresh, fielddata/global ordinals, and latency**.

### 11.2. Eager vs. Lazy Global Ordinals

You can explicitly configure this setting on the `join` field at index creation:

```http
PUT /catalog-join-ordinals-lab
{
  "mappings": {
    "properties": {
      "relation": {
        "type": "join",
        "relations": {
          "product": "review"
        },
        "eager_global_ordinals": true
      }
    }
  }
}
```

With eager loading, the system pays the build cost during refresh, avoiding latency spikes on the first join query after data changes. If eager is disabled where supported, the first join query after changes may have to build ordinals and experience a latency spike.

| Ordinal Strategy | Advantage | Trade-off |
|---|---|---|
| **Eager** | Reduces risk of the first join query paying the build cost | Increases refresh work and memory/CPU on index changes |
| **Lazy** | Reduces eager work at refresh time | First query after changes can be slow; tail latency less predictable |

No single setting fits every workload. When parent counts are large, write rates are high, and join queries are frequent, test both on your actual Elasticsearch version and measure **refresh time, p95/p99 latency, heap, fielddata, and throughput**.

### 11.3. Observing Cluster Costs

APIs you can inspect in the lab:

```http
GET /_nodes/stats/indices/fielddata,segments,search,refresh?pretty
GET /catalog-join-lab/_stats/search,refresh,segments,fielddata?pretty
GET /_cat/shards/catalog-join-lab?v
```

Many stats are cumulative counters since node startup. Compute **deltas between two timestamps** to measure current impact. Also monitor heap after GC, disk I/O, and shard/segment counts—not just fielddata memory.

### 11.4. Global Ordinals Do Not Make Joins Cheap

Having prebuilt ordinals does not make a join as cheap as a simple `term` filter. Elasticsearch still evaluates matching children/parents, maps hits across the relationship, combines scores, and potentially fetches `inner_hits`. As the number of matching children grows, join work scales up accordingly.

## 12. How Parent Counts, Child Counts, and Shards Affect Performance

Key metrics are the **child-to-parent ratio** and skew across parents.

| Data Characteristic | Potential Impact |
|---|---|
| Very many children under one parent | Writes and lookups for that routing key concentrate on one shard |
| Many parent IDs | Parent identifier structures and global ordinals grow larger |
| Frequently updated children | Refreshes, segment merges, and ordinal rebuilds consume more resources |
| `has_child` matching large child sets | Many documents evaluated and mapped to parents |
| `has_parent` matching many parents | Many candidate child documents selected |
| `inner_hits` returning many children per parent | Increases fetch, memory, and response payload size |
| Too many small shards | Increases metadata, coordination, and heap overhead |
| Skewed routing keys | Hot shards and uneven load across data nodes |

### 12.1. Routing Hotspots

If one popular product accumulates millions of reviews and all of them must share the parent's shard, **you cannot arbitrarily spread that parent's children across multiple shards** and still use `join` properly.

This is a fundamental trade-off of parent-child in Elasticsearch. When a relationship grows huge and hot, consider an alternative model—such as a standalone review index partitioned as needed or an aggregation pipeline that avoids runtime joins.

Never increase primary shard counts indefinitely hoping to fix a single parent's hotspot; in this model, a single routing key still targets one shard at a time.

### 12.2. How Do Replicas Help?

Replicas provide redundant shard copies for high availability and read scaling. However, **all related documents in a shard group are replicated together**; replicas do not change per-shard join boundaries.

Under heavy query load, replicas help distribute reads when the coordinator selects available copies. Actual gains depend on node resources, query routing, caching, shard placement, and workload shape.

## 13. When Are `has_child`/`has_parent` Especially Expensive?

Watch out for these scenarios:

1. **Many matching children:** a common word in `review_text` produces huge match sets.
2. **Many candidate parents:** a broad parent filter requires scanning many associated children.
3. **Multi-level joins:** e.g., `product → review → comment` multiplies traversal steps and cost.
4. **Nested queries with scoring and `inner_hits`:** combining filtering, scoring, and multi-document fetches.
5. **Frequent refreshes:** generating constant new segments and global ordinal rebuilds.
6. **Tight heap budgets:** fielddata/ordinals, caches, and collectors compete for memory.
7. **Scanning many indices/shards:** broad search scopes force the coordinator to fan out heavily.

Elasticsearch provides `search.allow_expensive_queries` to block certain costly queries. When disabled, join queries such as `has_child` and `has_parent` can be rejected. Do not disable safety guardrails in production just to let slow queries run; revisit the data model, API, and business requirements instead.

### 13.1. Pre-Compute Signals Instead of Joining at Read Time?

If the UI only needs to know "which products have reviews meeting X," `has_child` can help. But if the UI wants all children, rich parent details, and multiple aggregations, combining joins with `inner_hits` amplifies cost.

A cheaper pattern is **storing pre-computed summary signals** on the parent:

```json
{
  "product_id": "p-101",
  "title": "Noise-Cancelling Bluetooth Headphones",
  "review_count": 1200,
  "average_rating": 4.4,
  "has_noise_cancelling_reviews": true
}
```

If you only filter on `review_count` and `average_rating`, updating summary fields via an ingest/sync pipeline eliminates read-time joins. You must build a sync pipeline, handle eventual consistency lag, and define clear calculation rules.

## 14. Comparing `nested`, `join`, and Denormalization

Both `nested` and `join` preserve links between root data and related items, but **their update models and query costs differ sharply**.

### 14.1. `nested` Documents

A product with a few variants:

```json
{
  "title": "Sports Jacket",
  "variants": [
    {"color": "red", "size": "L"},
    {"color": "blue", "size": "S"}
  ]
}
```

When preserving `color + size` pairs per variant, `nested` lets queries match per element without cross-object leaks. However, nested objects are tightly bound to the root document; updating one element typically re-indexes the entire root document and its nested documents.

### 14.2. Parent-Child Documents

With `join`, the product and each review are separate documents. Updating review `r-201` does not require resending `p-101` or its other reviews.

In exchange, querying from reviews to products requires `has_child` or `has_parent`, subject to routing and global ordinal costs.

### 14.3. Denormalized Documents

A review-only index can copy product fields:

```json
{
  "review_id": "r-201",
  "product_id": "p-101",
  "product_category": "audio",
  "product_title": "Noise-Cancelling Bluetooth Headphones",
  "review_text": "Good noise cancelling",
  "rating": 4
}
```

When filtering reviews by `product_category`, the application uses a simple `term` filter instead of `has_parent`. If a product changes category, all affected reviews carrying that copy must be updated—or eventual consistency accepted per business rules.

### 14.4. Decision Matrix

| Criterion | `nested` | `join` Parent-Child | Denormalized |
|---|---|---|---|
| Update unit | Usually re-indexes root document on nested changes | Parent and child are independent documents | Each document is independent; updating copied data fans out |
| Relationship scope | Inside one root document | Inside one index and one shard | Logical link via copied IDs/fields |
| Relational queries | `nested` query | `has_child`, `has_parent`, `parent_id` | Direct queries/filters |
| Query cost | Adds nested overhead, generally lighter than joining separate docs | Expensive join/global ordinals | Usually fast and simple for targeted read patterns |
| High child volume | Root document grows too large/expensive to update | Worth considering if children are numerous and updated separately | Depends on split and sync strategy |
| Parent changes often | Root re-indexes on change | Parent updates independently | May require updating many copied child documents |
| Routing constraints | No per-nested-object routing needed | Mandatory same-shard routing for parent and children | Depends on index and routing design |
| Referential integrity | Nested lives inside root | Application manages parent/child lifecycle | Application manages duplicated data |

**Preferred default:** if queries can be served cleanly via denormalization or `nested` with acceptable update cost, choose that simpler option. Parent-child should be **a deliberate, justified choice**, not a default reflex just because data is relational.

## 15. Multiple Child Types and Multi-Level Hierarchies: Supported but Restricted

A single `join` field can map multiple child types under one parent:

```http
PUT /catalog-multi-child-lab
{
  "mappings": {
    "properties": {
      "relation": {
        "type": "join",
        "relations": {
          "product": ["review", "question"]
        }
      }
    }
  }
}
```

This configuration models:

```text
product
  ├── review
  └── question
```

Each child still uses its own type name and routes to the product's shard.

Elasticsearch can also model multi-level hierarchies within a single `join` field. However, **practical guidance is to avoid multi-level joins**: every extra level adds lookup work, complicates routing, and strains resources. With multiple levels, every descendant must route to the **root ancestor's** shard, not merely its immediate parent's ID.

If requirements start resembling `product → review → reply → reaction`, redesign: store replies in a separate index, partially denormalize, maintain summary counts, or keep transactional relationships in a dedicated database.

## 16. Updates, Deletes, Data Integrity, and Index Lifecycle

### 16.1. Elasticsearch Has No Cascade Delete for Joins

Deleting a parent document does not delete its children. Leaving children behind creates **orphan documents**: reviews referencing a nonexistent parent ID.

Application deletion flow typically involves:

1. Mark the parent hidden or transition its business status.
2. Query children using `parent_id` and parent routing.
3. Batch-delete, hide, or update children while checking per-item errors.
4. Delete the parent once child cleanup succeeds.
5. Run reconciliation jobs to detect orphaned children left by mid-flight pipeline failures.

There is no cross-document ACID transaction covering these steps; design for idempotency, retries, and partial-batch errors. If strict transactional integrity is mandatory, keep the source of truth in an appropriate operational database.

### 16.2. Updating a Parent Does Not Auto-Update Children

If `p-101.category` changes from `audio` to `office`, `has_parent` queries see the new value after refresh. However, if you **copied** `category` onto child documents for faster queries, those copies **do not update automatically**; the sync pipeline must update them.

This is the fundamental trade-off between `join` and denormalization. Never mix both models without clearly defining the source of truth and its synchronization pipeline.

### 16.3. Changing a Child's Parent May Require Moving the Document

Moving a child from parent `p-101` to `p-102` cannot be done by merely editing `relation.parent` and ignoring routing. Because the two parents can live on different shards, you must move the document in controlled steps: read the old record, delete it using the old routing, and index the new document using the new routing and parent link.

Failures mid-way can cause temporary missing or duplicate records. Implement compensation or reconciliation as needed. Never treat reparenting as a simple field update.

### 16.4. Mapping Upgrades and Reindexing

Minor schema additions may work in place, but major parent-child restructures, relation renames, or routing changes should be planned as formal **migrations**.

Operationally safe approach:

- Create a new index version with revised mappings and shard counts.
- Migrate parents, children, and exact routing; verify IDs and relations afterward.
- Validate counts, shard distribution, `has_child`/`has_parent` queries, and p95 latency.
- Catch up concurrent changes written during reindex; never assume a single pass captures live traffic.
- Swap aliases only after data and queries are verified.

**Critical risk:** when reindexing `join` documents, take extreme care to preserve **`_routing`** and the `relation` field. Documents whose `_source` looks complete will still fail join queries if children land on a different shard than their parent.

## 17. Query Costs: Measure Instead of Guessing

Roughly model the latency of a parent-child query as:

```text
Client latency
 ≈ network + queue + per-shard query
   + join / ordinals work + fetch + merge + serialization
```

This is an observational breakdown; many stages run in parallel. Measure against workloads with **realistic parent counts, child counts, and skew**.

### 17.1. Meaningful Benchmark Queries

Prepare functionally equivalent queries across models:

1. `has_child` finding products from reviews.
2. `has_parent` finding reviews by product category.
3. `parent_id` finding reviews by product ID.
4. `term` on `product_category` in a denormalized review index.
5. `nested` query on an equivalent document if child counts are small enough for `nested`.

Measure **update costs** alongside read latency—benchmarking reads alone favors denormalization while hiding fan-out overhead when parents change.

### 17.2. Metrics to Collect

| Metric | Explanation |
|---|---|
| Client p50, p95, p99 latency | Typical and tail query experience |
| Elasticsearch `took` | Server-side processing time; differs from end-to-end latency |
| Heap used / GC pauses | Do joins/global ordinals and collectors cause memory pressure? |
| Fielddata / global ordinal memory | How large are join-related structures? |
| Refresh time / count | Does continuous child ingestion make refreshes costly? |
| Search thread pool / rejected requests | Are queues backing up or requests dropping under load? |
| Shard count and routing skew | Is a parent with huge child counts creating hot shards? |
| Disk I/O, CPU, and segment count | Are indexing/merges or queries dominating resources? |
| Write item errors and sync lag | Does denormalization introduce update overhead or staleness? |

Observation API examples:

```http
GET /_cat/nodes?v&h=name,heap.percent,ram.percent,cpu
GET /_cat/shards/catalog-join-lab?v
GET /_nodes/stats/indices/search,fielddata,refresh,segments?pretty
GET /catalog-join-lab/_stats/search,refresh,segments,fielddata?pretty
```

For slow queries, use the Search Profile API in the lab:

```http
GET /catalog-join-lab/_search
{
  "profile": true,
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "noise cancelling"
        }
      },
      "score_mode": "none"
    }
  }
}
```

`profile` adds overhead and primarily measures shard-level query execution—not full end-to-end costs like network, queuing, or fetch. Always pair it with client latency, node stats, and I/O metrics.

### 17.3. Do Not Optimize Based on Three Lab Documents

Three documents run instantaneously with both `join` and `nested` because everything fits in memory and data is tiny. Before making architectural decisions, generate test data with:

- Varying `child / parent` ratios (dozens, hundreds, thousands).
- A few massive parents alongside many small ones (realistic skew).
- Production-like read/write ratios; measure immediately after refresh and at steady state.
- Primary shard, data node, and replica counts matching the target environment.
- Identical analyzers, document sizes, query bodies, and payload sizes.
- Concurrent client traffic rather than single-threaded sequential calls.

Hold configurations steady and compare across multiple runs rather than taking the single fastest run as your baseline.

## 18. Lab: Verifying All Three Query Directions

To keep lab results consistent, use the data created in sections 5 and 6 (`p-101`, `p-102`, `r-201`, and `r-202`; `r-203` may have been deleted earlier).

### Exercise A — Find Products by Review Content

Run:

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_child": {
      "type": "review",
      "query": {
        "match": {
          "review_text": "noise cancelling"
        }
      },
      "score_mode": "none"
    }
  }
}
```

**Observe:** `hits.hits` returns **products**; inspect `_id`, `_source.relation`, and parent fields. Try adding `inner_hits` to see which reviews matched.

### Exercise B — Find Reviews by Product Category

```http
GET /catalog-join-lab/_search
{
  "query": {
    "has_parent": {
      "parent_type": "product",
      "query": {
        "term": {
          "category": "audio"
        }
      },
      "score": false
    }
  }
}
```

**Observe:** returned hits are **reviews** of products in `audio`. If you filter category `accessories` and `r-203` was deleted, no sample reviews match.

### Exercise C — Find Children by Parent ID

```http
GET /catalog-join-lab/_search?routing=p-101
{
  "query": {
    "parent_id": {
      "type": "review",
      "id": "p-101"
    }
  }
}
```

**Observe:** `r-201` and `r-202` belong to `p-101`; check `_routing` and compare results when omitting the `routing` query parameter. Both return the documents, while passing `routing` restricts execution to the target shard.

### Exercise D — Count Reviews per Product

Explore using the **`children` aggregation** (where supported by your version) to step from parent buckets into child documents, or consider maintaining `review_count` on product documents during ingest. Measure both query-time computation cost and ingest update cost.

Note: parent-child aggregations are not arbitrary joins across two indices. Some queries/aggregations leverage internal fields like `relation#product` or dedicated mechanisms; verify mappings and test with real examples.

### Exercise E — Investigating Routing

Suppose a child has `relation.parent = "p-101"` but was indexed with `routing=p-102`. Explain why:

- `has_child` results cannot be trusted.
- A query scoped with `routing=p-101` can miss the child.
- Inspecting `_source` alone does not verify where the document is physically placed.
- Fixing the issue requires checking parent ID, routing, and relocating the document.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming Elasticsearch has general SQL JOINs | Cross-index search designs fail to work as expected | Use document modeling/denormalization or `join` within its limits |
| Putting parents and children in two different indices | Cannot link them via a `join` field | Put them in the same index or join at the application layer |
| Indexing a child without routing | Request rejected or child misrouted | Always supply routing matching the parent/root ancestor |
| Indexing a child with another parent's routing | Relationship queries miss or behave inaccurately | Validate parent ID and routing; fix misrouted documents |
| Forgetting refresh before searching in the lab | Newly written documents are invisible | Use `refresh=wait_for` deliberately |
| Searching for parents using `has_parent` | Returns the wrong document type | `has_child` returns parents; `has_parent` returns children |
| Confusing `parent_id` with an arbitrary keyword field | Query does not match the intended relation | Specify the mapped child `type` and parent ID |
| Using unbounded `inner_hits` | Bloated responses; fetch/heap/latency spikes | Cap `size` and filter `_source` |
| Increasing shard count to spread one parent's children | Same routing key still targets one shard | Re-model or handle hot parents separately |
| Deleting a parent assuming children auto-delete | Orphaned documents remain | Implement application-level cleanup/cascade |
| Looking only at `took` on tiny requests | Misses skew, GC, ordinals, and concurrency effects | Benchmark with realistic scale and full metrics |
| Using `join` for every relationship | Pays join cost where denormalization/nested suffices | Design from query patterns, measure read and write costs |
| Reindexing without preserving routing | Parents and children land on different shards | Reindex carefully and verify routing |

## 20. Java and Spring Data Elasticsearch Integration

In Java/Spring Boot, enforce routing as a **strict contract** in the write layer. Whether using the Elasticsearch Java API Client, Spring Data Elasticsearch, or direct HTTP calls, application logic must ensure:

1. **The `join` mapping is created prior to ingest** with relation names matching the payloads.
2. Parents and children use stable IDs without mixing `productId` and `reviewId`.
3. All child operations pass the right routing key—including Get, Update, Delete, and Bulk.
4. For the Bulk API, inspect `errors` and each item status; HTTP 200 does not prove every child succeeded.
5. Handle search responses, shard failures, timeouts, and resource pressure when invoking `has_child`/`has_parent`.
6. Maintain child cleanup, reparenting, and orphan reconciliation workflows at the business layer.

Service-layer pseudocode:

```java
void indexReview(Review review) {
    String productId = review.productId();
    String reviewId = review.id();

    // Exact builder/API depends on Elasticsearch Java Client version.
    index(
        "catalog-join-lab",
        reviewId,
        productId, // _routing: mandatory so child shares shard with parent
        Map.of(
            "relation", Map.of(
                "name", "review",
                "parent", productId
            ),
            "review_text", review.text(),
            "rating", review.rating()
        )
    );
}
```

This is **pseudocode illustrating the routing contract**, not a ready-made SDK method. In real code, use your client version's builders, configure TLS/credentials properly, inspect responses, and apply timeouts/retries. If using annotations or `JoinField` in Spring Data Elasticsearch, verify how entity routing is configured in your installed library version.

In upcoming lessons, optimizing Query DSL, relevance scoring, and aggregations becomes far cleaner once the right document structure is chosen. Vector search also requires dedicated design: never assume a kNN query across children shares the same semantics or cost profile as keyword parent-child search.

## 21. Self-Check Questions and Design Decisions

### Question 1 — Why Same-Shard Placement?

A product has `_id = p-101` on shard A. Why must its child use `routing=p-101`? If the child lands on shard B, can Elasticsearch automatically execute a cross-shard SQL-style join?

### Question 2 — Choosing `nested` or Parent-Child?

One product has 5 color/size variants updated a few times per month. Another product has 200,000 reviews added continuously. For each case, which model should you evaluate first and why?

### Question 3 — Translating Business Questions to Query DSL

Write queries for three needs:

1. Find **products** with a review mentioning "bluetooth".
2. Find **reviews** of products with `category = audio`.
3. Find reviews whose parent is `p-101`.

Explain which document type is returned by `has_child`, `has_parent`, and `parent_id`.

### Question 4 — Understanding Cost

A cluster has high review ingest throughput and heavy `has_child` query volume. After every refresh, p95 latency spikes noticeably. How might global ordinals be involved? Which metrics should you measure before tuning `eager_global_ordinals`?

### Question 5 — Orphaned Data

A product was deleted, yet its reviews remain. Does Elasticsearch automatically delete the reviews? How should the application design its deletion and reconciliation workflows when a Bulk request partially fails?

### Decision Exercise

A team needs two features:

- **Product search page:** prioritizes search speed, category filters, and popularity; can use periodically updated `review_count` and `average_rating`.
- **Review admin page:** continuously edits/deletes individual reviews, looks up reviews by product ID, and filters some reports by product category.

Compare three options: (A) embed reviews as `nested` inside products, (B) use a `join` field, (C) split reviews into a separate index and copy parent attributes needed for filtering. Build a comparison table covering write cost, query latency, child volume, consistency, routing, scalability, and operations. Choose an approach based on **expected load and SLAs**, not merely query syntax brevity.

**Takeaway:** A `join` field allows parent and child documents to live independently inside **the same index and same shard**, enabling isolated child updates without re-indexing the whole parent. In return, `has_child`, `has_parent`, and global ordinal structures add query, memory, and operational overhead. Favor the data model that satisfies query patterns at the lowest overall cost; use parent-child only when independent child update savings clearly outweigh join and routing costs.
