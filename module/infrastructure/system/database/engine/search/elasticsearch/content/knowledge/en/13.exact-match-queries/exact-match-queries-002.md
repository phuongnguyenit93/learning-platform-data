# Query Context, Filter Context, and Impact on _score

Elasticsearch can evaluate a document against two different questions: **does the document satisfy the condition?** and **how well does the document match the query?** The first question is the focus of **filter context**; the second belongs to **query context**. Distinguishing between these two contexts helps build accurate queries, control relevance scoring, and avoid unnecessary score computation.

In the **Exact Match Queries** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, this lesson explains how Elasticsearch calculates and combines `_score`, how to place conditions into `must`, `should`, `filter`, and `must_not`, along with tools such as `constant_score`, `post_filter`, `function_score`, and `_explain`. This knowledge applies to full-text search, category filtering, Query DSL, relevance scoring, aggregations, and Java/Spring Data Elasticsearch applications.

## 1. Two Query Contexts

| Context | Question | Result | Typical examples |
| --- | --- | --- | --- |
| **Query context** | How well does the document match the query? | Checks conditions and calculates `_score` | `match`, `multi_match`, conditions inside `bool.must` or `bool.should` |
| **Filter context** | Does the document satisfy the condition? | True/false result, no relevance score calculated for that condition | `term`, `range`, `exists` placed inside `bool.filter` or `must_not` |

A query can be executed in either context. For example, `term` is a **term-level query**, yet if placed inside `must`, it still runs in query context and can contribute to `_score`. If the same condition is placed inside `filter`, Elasticsearch only uses it to decide which documents are retained, without using a score from that condition for ranking.

**The query name does not automatically determine query context or filter context. Where the query is placed in the DSL determines the context.**

### 1.1. Intuitive Example

Suppose we are searching for products:

- The product name must relate to the keywords `tai nghe`.
- The category must be `audio`.
- The price must not exceed 2,000,000.
- Only include products that are in stock.

The product name condition may need **ranking**: products matching the name more clearly should rank higher. Category, price range, and stock status are simply **mandatory conditions**: pass or fail, no need to add points.

~~~mermaid
flowchart TD
    A["Search request"] --> B["Query context"]
    A --> C["Filter context"]
    B --> D["Product name related to tai nghe"]
    D --> E["Calculate _score"]
    C --> F["category = audio"]
    C --> G["price <= 2.000.000"]
    C --> H["in_stock = true"]
    E --> I["Keep only documents passing all filters"]
    F --> I
    G --> I
    H --> I
    I --> J["Sort by relevance score"]
~~~

The final results contain only documents that pass the filters; among them, `_score` primarily reflects how relevant the product name is.

## 2. Query Context: Measuring Relevance

In query context, Elasticsearch determines whether a document matches the query and **calculates a relevance score** for matching documents. The score is returned in the `_score` field of each hit.

Example:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

`match` analyzes the search string using the field's search analyzer, then looks up matching terms. Matching documents may receive different `_score` values depending on term frequency, term rarity, field length, and the similarity algorithm.

### 2.1. `_score` Is Not a Probability

`_score` is a **ranking score**, not a percentage probability that a document is right. A hit with `_score: 8.2` does not mean “82% correct”; nor does the score have a fixed maximum scale for comparing across different queries.

Principles to remember:

- A higher score generally means the document is considered more relevant **within the same query context and result set**.
- The score depends on the query, field, similarity, data in the index, and any applied boosts.
- Changing data or document counts can alter term statistics and BM25 scores.
- Do not directly compare `_score` values across two independent queries or two indices with different schemas as if they shared a common scale.
- If you need deterministic business ordering, design explicit sorts or scoring signals instead of interpreting `_score` as an absolute business metric.

### 2.2. BM25 and Factors Affecting Score

For `text` fields, Elasticsearch typically uses **BM25** as the default similarity. This model considers factors such as:

- **Term frequency (TF):** how many times a term appears in the field.
- **Inverse document frequency (IDF):** terms that are rare across the entire document set typically carry higher distinguishing weight than very common terms.
- **Field length normalization:** field length affects how term density is evaluated.
- **Boost:** weights assigned to a query or field can change its contribution to the score.

You do not need to compute BM25 by hand for regular queries. What matters is understanding why the same `match` query can assign different scores to two documents.

For example, a `match` query:

~~~json
{
  "query": {
    "match": {
      "description": "tai nghe bluetooth chống ồn"
    }
  }
}
~~~

A document with more matching terms, especially less common terms, may rank higher than a document containing only one generic word. However, BM25 does not understand semantic meaning like humans do; if you need synonyms or similar intent, you need analyzers/synonyms, semantic search, or vector search.

### 2.3. Term Queries Can Also Compute Scores

A common misconception is thinking `term` is always a filter. `term` is a query that performs exact matching against indexed values; it runs in query context if placed inside `must` or `should`.

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

Here `category` is usually mapped as `keyword`. The `term` condition identifies exact-matching documents and also sits in query context. If the goal is solely to restrict the category without letting the category affect the score, place that condition in `filter`.

## 3. Filter Context: True/False Evaluation

In filter context, Elasticsearch only needs to know whether a document satisfies the condition or not. Filters do not contribute a relevance score to `_score`.

Example:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

All conditions are mandatory. Only documents with `category=audio`, price within the threshold, and `in_stock=true` are kept. Because the query has no scoring clauses, hits typically have `_score` equal to `0` when using only filter context.

### 3.1. Queries Commonly Used in Filter Context

The following queries are usually suitable for filters when only a condition is needed:

| Query | Purpose | Example |
| --- | --- | --- |
| `term` | Exact value | `status = active` |
| `terms` | One of multiple values | `category IN (audio, accessory)` |
| `range` | Numeric, date, or range-supported value intervals | `price <= 2000000` |
| `exists` | Field has an indexed value | `published_at` exists |
| `prefix` | String starts with a prefix | SKU code starts with `AUD-` |
| `ids` | ID is in a list | Fetch only a specific set of `_id`s |
| `geo_distance` | Within a geographic radius | Stores within 5 km of user coordinates |

These are **Query DSL** queries that can appear in various positions. They only operate in filter context when placed inside `bool.filter`, `bool.must_not`, `constant_score.filter`, or another position with corresponding filter semantics.

### 3.2. Filter Does Not Mean Zero Resource Usage

Filter context does not calculate scores, yet Elasticsearch still has to perform work to determine which documents satisfy the conditions. Complex filters, high cardinality, or querying across too many shards can still consume CPU, memory, and I/O.

Some filters can have their results cached per segment by the **node query cache** when eligible. Caching is not a guarantee that every filter is cached:

- Caching depends on heuristics, usage frequency, and query type.
- The query cache operates at the node/segment scope, not as a per-user HTTP response cache.
- Constantly changing filters or very high-cardinality filters may not gain significant caching benefit.
- When segments change or merge, related cache entries can be evicted.

Therefore, filters are usually a good choice for exact, reusable conditions, but you should not conclude that **every filter is always faster than every query**. Measure with real data and the Profile API when needed.

## 4. Bool Query: Combining Query Context and Filter Context

The `bool` query is the standard way to combine multiple conditions. Four important clauses:

| Clause | Mandatory or optional? | Context | Impact on `_score` |
| --- | --- | --- | --- |
| `must` | Must match | Query context | Clause score is added to the total score |
| `should` | Depends on `minimum_should_match` and other clauses | Query context | Can boost score; can become a mandatory condition |
| `filter` | Must match | Filter context | Does not contribute to score |
| `must_not` | Must not match | Filter context | Does not contribute to score; used to exclude documents |

### 4.1. Must: Mandatory and Scored

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } },
        { "match": { "description": "chống ồn" } }
      ]
    }
  }
}
~~~

A document must match both conditions. Scores from matching `must` clauses are combined for ranking. If `description` is merely an existence or exact-value check that does not need to affect the score, consider moving it to `filter`.

### 4.2. Filter: Mandatory Without Scoring

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "gte": 500000, "lte": 2000000 } } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

This is a common pattern for product search: `name` determines relevance; category, price, and stock status narrow down the candidate set.

### 4.3. Should: Boosting Score or Acting as a Condition

`should` is often used for additional signals. For instance, matching the product name is mandatory, while also matching `brand` gives a preference:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "should": [
        { "term": { "brand": { "value": "acme", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

A document does not need to match `should` to be returned, but if it matches one or more clauses, its score can increase. `minimum_should_match: 0` makes clear that the two clauses are purely preference signals.

**Easily confused default rule:**

- If a bool query has at least one `should` and **no** `must` or `filter`, by default at least one `should` must match.
- If a bool query has `must` or `filter`, by default `should` is optional (`minimum_should_match: 0`).

To avoid relying on defaults, set `minimum_should_match` explicitly when business rules matter.

For example, requiring at least one of the two additional signals:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "should": [
        { "term": { "brand": "acme" } },
        { "term": { "featured": true } }
      ],
      "minimum_should_match": 1
    }
  }
}
~~~

In this case, a document must match `name` and at least one of the two `should` clauses.

### 4.4. Must_not: Excluding Documents

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "must_not": [
        { "term": { "status": "discontinued" } },
        { "term": { "blocked": true } }
      ]
    }
  }
}
~~~

A document that matches `must` but violates any `must_not` condition is excluded. `must_not` conditions run in filter context and do not subtract points from the document's score; they only decide whether the document is kept or excluded.

## 5. Comparing the Same Condition in `must` vs. `filter`

Suppose `category` is `keyword` and the name query is `match`. The following two requests can return the **same set of documents**, but with different ranking semantics.

### Case A: `category` in `must`

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } },
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

The `category` condition runs in query context and can contribute to the score. An exact category match still affects the score, even though from a business standpoint it is merely a filter condition.

### Case B: `category` in `filter`

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe" } }
      ],
      "filter": [
        { "term": { "category": "audio" } }
      ]
    }
  }
}
~~~

The category condition remains mandatory, but does not affect `_score`. If two products are similarly relevant to `tai nghe`, their scores are determined by the scoring part of the query rather than the category match.

**Practical conclusion:** place conditions in `filter` when only true/false matters; place them in `must`/`should` when match quality should contribute to relevance. Do not choose placement solely based on whether the query is `term` or `match`.

## 6. `constant_score`: Filter That Assigns a Fixed Score

There are cases where you want exact filtering while still giving every matching document the exact same score. Use **`constant_score`**:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "constant_score": {
      "filter": {
        "term": {
          "category": "audio"
        }
      },
      "boost": 2.0
    }
  }
}
~~~

All documents matching the filter receive a fixed `_score` equal to `boost` (2.0 in this example). This turns a filter condition into a uniform scoring signal rather than BM25 term relevance.

You can combine `constant_score` with another query inside `bool.should`:

~~~json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": { "featured": true }
            },
            "boost": 2.0
          }
        }
      ]
    }
  }
}
~~~

Products marked `featured` receive an extra fixed score, while name relevance is still evaluated by `match`. Use boosts intentionally; an overly large value can let business signals overwhelm text relevance.

## 7. `post_filter`: Filtering Hits After Computing Aggregations

`post_filter` is a Search API-level component with a different purpose from `bool.filter`:

- `query.bool.filter` restricts the document set used for **both hits and aggregations**.
- `post_filter` only filters **hits after aggregations have already been calculated**; it does not alter aggregation buckets.

For example, an e-commerce page wants to display facet filters across all products matching the keywords, while the hit list shows only black products:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "term": { "status": "active" } }
      ]
    }
  },
  "aggs": {
    "colors": {
      "terms": {
        "field": "color"
      }
    }
  },
  "post_filter": {
    "term": {
      "color": "black"
    }
  }
}
~~~

In this example:

1. The query and filter determine the set of active products matching `tai nghe bluetooth`.
2. The `colors` aggregation computes the color distribution across that set.
3. `post_filter` keeps only black hits in the returned result list.

If `color=black` were placed inside `query.bool.filter`, the `colors` aggregation would also see only black and would not display all the remaining color options.

`post_filter` is not a general replacement for `bool.filter`. It causes hits and aggregations to be based on two different sets of documents; use it when a faceted UI genuinely requires that behavior.

## 8. Combining Scoring with Business Signals

In practice, relevance does not depend on text alone. An application may want to prioritize in-stock, featured, recently updated, or highly popular products. There are multiple ways to combine signals, and it is necessary to separate **filtering conditions** from **ranking signals**.

| Need | How to express it |
| --- | --- |
| Only include in-stock products | `bool.filter` with `in_stock=true` |
| Exclude blocked products | `bool.must_not` with `blocked=true` |
| Prioritize a specific brand | `bool.should` with an appropriate boost |
| Add a fixed score for featured products | `constant_score` inside `should` |
| Adjust score by popularity/recency | `function_score` or `script_score` when needed |
| Require membership in a customer segment | Appropriate filter or security/authorization; do not use score in place of access control |

### 8.1. `function_score`

`function_score` lets you adjust a query's score using one or more functions, such as `field_value_factor`, decay functions, or scripts. For example, combining product name relevance with popularity:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            { "match": { "name": "tai nghe bluetooth" } }
          ],
          "filter": [
            { "term": { "in_stock": true } }
          ]
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "factor": 1.0,
        "missing": 0
      },
      "boost_mode": "sum",
      "max_boost": 5
    }
  }
}
~~~

Here:

- The inner query still searches by name and filters for in-stock products.
- `field_value_factor` takes the `popularity` value to produce a scoring signal.
- `modifier: log1p` dampens overly steep growth from large values.
- `boost_mode: sum` adds the function score to the query score according to configuration.
- `max_boost` caps the maximum score contribution of the function.

This example is illustrative; you must ensure `popularity` data is non-negative and has an appropriate numeric mapping. If using `script_score`, CPU cost can be high; avoid running complex scripts across very large document sets.

### 8.2. Do Not Use Score to Replace Filters or Authorization

If out-of-stock products must never appear, put the `in_stock=true` condition in a filter. Do not simply lower the score of out-of-stock products hoping they drop out of the top results: when few in-stock documents exist or `size` is large, those products can still be returned.

Similarly, tenant, user, or role data access permissions must be enforced using proper authorization and security mechanisms. `boost: 0`, negative scores, or `must_not` do not replace secure access policies.

## 9. Performance Impact of Filters and Queries

Filter context can reduce relevance-scoring work and allow query cache usage when eligible. Query context must compute scores for matching documents, though not every query context is expensive: some simple term queries can execute very efficiently.

| Scenario | Typical impact | Notes |
| --- | --- | --- |
| Repeated exact conditions in `filter` | Can leverage query cache | Caching not guaranteed; measure by frequency and cardinality |
| Full-text `match` in `must` | Computes relevance score | Suitable when text ranking is needed |
| Putting every condition in `must` | Multiple clauses may unintentionally contribute to score | Move true/false conditions to `filter` |
| Using `must_not` for exclusions | Excludes documents without adding/subtracting score | Complex filters still carry cost |
| Sorting by field instead of relevance | Elasticsearch may skip score calculation if unnecessary | Use `track_scores: true` if scores are needed with field sorting |
| `script_score` on a large set | Can be CPU-intensive | Narrow down candidate set first with query/filter |

### 9.1. Sorting by Field and `_score`

By default, search results are typically sorted by `_score` descending. If you request sorting by a field:

~~~http
GET /products/_search
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe"
    }
  },
  "sort": [
    { "price": "asc" }
  ]
}
~~~

Elasticsearch prioritizes sorting by `price`; `_score` may not be computed and the response may show `_score: null`. If you need to sort by price while still seeing the score in the response:

~~~json
{
  "track_scores": true,
  "sort": [
    { "price": "asc" }
  ]
}
~~~

`track_scores` instructs Elasticsearch to compute scores to return along with hits; it **does not change the declared sort order**. If you want price as the primary criterion and score as the secondary criterion, declare an additional sort by `_score` after `price` in the desired priority order.

### 9.2. Do Not Overuse `minimum_should_match`

`minimum_should_match` can make queries more precise, but it also reduces recall if set too high. For example, a 5-term query requiring all 5 terms to match will exclude documents with good content missing just one word. Choose it based on language, query length, analyzer, and data quality.

### 9.3. Profile API and Query Cache

When investigation is needed, you can use:

~~~http
GET /products/_search
Content-Type: application/json

{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "name": "tai nghe bluetooth" } }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

The Profile API provides detailed information about query execution and carries overhead; do not leave it enabled on every production request. To inspect why a specific document received a particular score, use `_explain` in the next section.

## 10. Explaining `_score` with the Explain API

If a document ranks too high or too low in the results, you can use the Explain API:

~~~http
GET /products/_explain/p-1001
Content-Type: application/json

{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

The response includes a `matched` field and an `explanation` tree describing how the score was computed, including components such as term weight, IDF, term frequency, field length, or boosts depending on the query and version. It is helpful for understanding why a document matched and how its score was formed.

Notes:

- `_explain` explains **one document** for one query; it does not replace benchmarking or evaluating relevance across a large dataset.
- If the document does not match, `matched` can be `false`.
- The explanation tree can be long; read from the total score down to its subcomponents.
- Explain has execution cost and is typically used for debugging, not as an endpoint called for every result in a UI.

### 10.1. Debugging Field Names and Mappings

If a `term` does not match, before checking the score, verify:

1. Is the field `keyword`, numeric, boolean, date, or `text`?
2. If it is `text`, what tokens did the analyzer produce from the value?
3. Does the query use `term` or `match` with the right semantics?
4. Is the field indexed, or does it only exist in `_source`?
5. Has the document been refreshed so the Search API can see it?

A non-matching query cannot be “fixed” by increasing boost. **Get the right document set first, rank second.**

## 11. Lab: Separating Filtering Conditions from Scoring Conditions

Create a test index with product data:

~~~http
PUT /products-score-lab
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "name": { "type": "text" },
      "brand": { "type": "keyword" },
      "category": { "type": "keyword" },
      "price": { "type": "long" },
      "in_stock": { "type": "boolean" },
      "featured": { "type": "boolean" },
      "popularity": { "type": "integer" },
      "status": { "type": "keyword" }
    }
  }
}
~~~

Index three documents:

~~~http
PUT /products-score-lab/_doc/p-1?refresh=wait_for
{
  "name": "Tai nghe Bluetooth chống ồn",
  "brand": "acme",
  "category": "audio",
  "price": 1290000,
  "in_stock": true,
  "featured": true,
  "popularity": 80,
  "status": "active"
}
~~~

~~~http
PUT /products-score-lab/_doc/p-2?refresh=wait_for
{
  "name": "Tai nghe có dây",
  "brand": "other",
  "category": "audio",
  "price": 390000,
  "in_stock": true,
  "featured": false,
  "popularity": 20,
  "status": "active"
}
~~~

~~~http
PUT /products-score-lab/_doc/p-3?refresh=wait_for
{
  "name": "Tai nghe Bluetooth gaming",
  "brand": "acme",
  "category": "gaming",
  "price": 1890000,
  "in_stock": false,
  "featured": true,
  "popularity": 95,
  "status": "active"
}
~~~

### Step 1. Query Context Only

~~~http
GET /products-score-lab/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  }
}
~~~

Observe the `_score` of each hit. `p-1` and `p-3` contain all terms in their names; `p-2` contains only a subset. Exact score values depend on BM25 and index statistics and should not be hardcoded as fixed numbers in the lab.

### Step 2. Move `category` into `filter`

~~~http
GET /products-score-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } },
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

Expected result: only `p-1` remains: `p-3` is excluded for being out of stock and having the wrong category; `p-2` is excluded for not containing all three terms required by `operator: "and"`. Filter conditions do not contribute to the score.

### Step 3. Place `category` in `must` to Observe Score Changes

~~~http
GET /products-score-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        },
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ],
      "filter": [
        { "range": { "price": { "lte": 2000000 } } }
      ]
    }
  }
}
~~~

The document set may match Step 2, but the `category` and `in_stock` terms also run in query context and can contribute to `_score`. Compare `_score` values to observe the difference; do not expect the score to always increase by a fixed amount.

### Step 4. Add `should` to Prioritize Brand

~~~http
GET /products-score-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ],
      "should": [
        { "term": { "brand": { "value": "acme", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
~~~

`p-1` matches the name, has brand `acme`, and has `featured=true`, so it can receive a higher score. If `minimum_should_match` is changed to `1`, at least one of the two signals becomes a mandatory condition.

### Step 5. Use Explain to Analyze a Document

~~~http
GET /products-score-lab/_explain/p-1
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth",
            "operator": "and"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "in_stock": true } }
      ]
    }
  }
}
~~~

Read `matched`, `value`, and the child nodes inside `explanation`. The `name` query contributes points; filters only restrict which documents can be returned.

## 12. Integration in Java and Spring Data Elasticsearch

When using the Elasticsearch Java API Client or Spring Data Elasticsearch, the principle remains unchanged: **the Query DSL structure determines the context**. Place full-text queries in `must`/`should` when relevance is needed, and exact conditions in `filter`/`must_not` when only true/false evaluation is needed.

Example with the Java API Client (assuming `client` is configured and DTO `ProductDoc` exists):

~~~java
import co.elastic.clients.elasticsearch._types.FieldValue;

var response = client.search(s -> s
        .index("products-score-lab")
        .query(q -> q.bool(b -> b
            .must(m -> m.match(mm -> mm
                .field("name")
                .query("tai nghe bluetooth")
            ))
            .filter(f -> f.term(t -> t
                .field("category")
                .value(FieldValue.of("audio"))
            ))
            .filter(f -> f.term(t -> t
                .field("in_stock")
                .value(FieldValue.of(true))
            ))
        )),
    ProductDoc.class
);
~~~

This snippet illustrates how to construct `bool.must` and `bool.filter`; exact builder/import names depend on the Java API Client version. With Spring Data Elasticsearch, you can build a corresponding `CriteriaQuery`/`NativeQuery` and execute it via `ElasticsearchOperations`; when complex DSL is required, `NativeQuery` typically allows direct expression of bool clauses and scoring.

Do not rely solely on repository abstractions if they obscure scoring semantics you need to control. Inspect the actual query JSON sent, run it against test datasets, and evaluate top-k, `_score`, and latency.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing every condition in `must` | Filter conditions may unintentionally contribute to score | Move true/false conditions to `filter` |
| Assuming `term` always runs in filter context | Misinterpreting `_score` when `term` is inside `must` | Determine context by position in the DSL |
| Using `should` without setting `minimum_should_match` | Clauses may become optional when `must`/`filter` exists | Explicitly set the minimum number of matching clauses |
| Using `filter` for signals needing ranking | Documents do not get boosted for desired signals | Move signals to `should`/scoring functions |
| Using score to exclude unauthorized data | Documents may still be returned at lower positions | Use proper filters and authorization |
| Treating `_score` as a probability | Misinterpreting confidence level | Treat score as a relative ranking measure |
| Assuming every filter is cached | Wrong performance expectations | Measure query cache, cardinality, and workload |
| Using `post_filter` instead of `bool.filter` | Aggregations and hits may be based on unintended datasets | Only use `post_filter` when independent facets are required |
| Sorting by a field while still expecting `_score` | Score may not be computed | Enable `track_scores` when genuinely needed |
| Using `script_score` on a large candidate set | Increases CPU and latency | Narrow candidate set first; benchmark scripts |

## 14. Self-Check Exercises

1. A query has `must: match(name)` and `filter: term(category)`. Which condition affects `_score`? Why?
2. If `term(category)` is moved from `filter` to `must`, does the result set necessarily change? How might `_score` change?
3. A bool query has two `should` clauses and no `must` or `filter`. Does at least one `should` have to match by default? What happens if a `filter` is added without setting `minimum_should_match`?
4. Explain why `must_not` does not subtract points from a score yet still excludes documents from results.
5. When should `constant_score` be used instead of a `term` inside `must`?
6. A product page needs to show full color facets while only displaying black hits. Why is `post_filter` more suitable than putting black inside `query.bool.filter`?
7. Why cannot `_score: 8.2` be interpreted as an 82% probability? Name at least two factors that cause scores to change.
8. If sorting by `price` ascending while still wanting to read `_score`, which parameter needs to be enabled? Does that parameter change the sort order?
9. An out-of-stock product must not be shown. Why is merely lowering its boost a flawed design?
10. Use the Explain API to compare the scores of two documents; identify the contributions of text queries, boosts, and filter clauses.

## 15. Summary

**Query context** is used to evaluate relevance and produce `_score`; **filter context** is used to determine whether a document satisfies conditions without adding relevance points. Inside `bool`, `must` and `should` execute in query context; `filter` and `must_not` execute in filter context. `should` can be optional or mandatory depending on `minimum_should_match` and the remaining clauses.

Place full-text queries where ranking is needed, exact conditions in filters, and use `constant_score`/`function_score` only when you want explicit control over scoring signals. Use `post_filter` when filtering hits after aggregations; use `_explain` and the Profile API to investigate results, while measuring performance rather than assuming every filter is free.

By properly understanding both contexts, learners can build accurate queries and better relevance in Elasticsearch, from Java/Spring Data applications to search systems with aggregations, large datasets, and vector search.

### References

- [Elasticsearch – Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context)
- [Elasticsearch – Boolean query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-bool-query)
- [Elasticsearch – Constant score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-constant-score-query)
- [Elasticsearch – Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query)
- [Elasticsearch – Post filter](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/filter-search-results)
- [Elasticsearch – Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain)
- [Elasticsearch – Profile search requests](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile)
- [Elasticsearch – Similarity settings](https://www.elastic.co/docs/reference/elasticsearch/index-settings/similarity)
