# Bool query with must, filter, should, and must_not

## Lesson objectives

In the **Compound Queries** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, a real-world query often needs to coordinate multiple conditions: matching keywords, belonging to a selected category, satisfying a price limit, boosting certain traits, and excluding documents that must not appear. The `bool` query is the foundational tool for combining these conditions in Elasticsearch Query DSL.

After this lesson, you will be able to:

1. Explain the `bool` structure and the roles of the four clauses: `must`, `filter`, `should`, and `must_not`.
2. Distinguish between **query context** (calculates relevance score) and **filter context** (determines match/no-match only).
3. Combine AND, OR, and NOT conditions accurately according to business requirements.
4. Understand the default rules for `minimum_should_match` and why `should` sometimes only boosts the score without requiring a document to match.
5. Use nested bool queries to group logic, control condition scopes, and avoid errors caused by misplaced clauses.
6. Verify queries using mappings, the Validate API, a reference dataset, and the Search API.
7. Design maintainable bool queries for Java/Spring Data Elasticsearch applications while controlling relevance and performance.

The examples use the Elasticsearch REST API in Kibana Dev Tools. `bool` queries can be nested with many other query types; scoring and rewrite details may vary by configuration and version, so testing on the target cluster is required.

## 1. Why do we need compound queries?

A product search page may need to satisfy all of the following simultaneously:

- The title must be relevant to the keyword "Elasticsearch".
- The product belongs to the `search` category.
- The price does not exceed 300,000 VND.
- Products with the `java` or `vector` tag are prioritized.
- Products with the `draft` status are excluded.

This is not a single condition. There are **mandatory** conditions, **structural filter** conditions, **priority/boost** conditions, and **exclusion** conditions.

A `bool` query allows expressing all of them in a single structure:

```json
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ],
      "must_not": [
        { "term": { "status": "draft" } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

Reading this in business terms:

- `must`: the keyword must be found in the title.
- `filter`: category and price must satisfy the conditions, without needing to compute scores for these filters.
- `should`: prioritize documents with the `java` or `vector` tag; with `minimum_should_match: 1`, at least one tag must match.
- `must_not`: exclude documents with status `draft`.
- `minimum_should_match`: specifies the minimum number of `should` clauses that must match.

**Not every clause in a bool query carries the same semantics.** Placing a condition in `should` instead of `filter` can change the result set; placing it in `must` instead of `filter` can alter the relevance score.

## 2. Bool Query Structure

### 2.1. General syntax

```json
{
  "query": {
    "bool": {
      "must": [],
      "filter": [],
      "should": [],
      "must_not": [],
      "minimum_should_match": 1,
      "boost": 1.0
    }
  }
}
```

The `must`, `filter`, `should`, and `must_not` arrays can contain one or more queries. Attributes such as `minimum_should_match` and `boost` are optional. You do not need to declare an empty array if a clause is not used.

### 2.2. The four clauses and their corresponding logic

| Clause | Meaning | Approximate logic | Scored? |
|---|---|---|---|
| `must` | Sub-queries must match | AND | Yes |
| `filter` | Filter conditions must match | AND | No |
| `should` | Conditions that should match; may be required depending on `minimum_should_match` | OR/boost | Yes |
| `must_not` | Sub-queries must not match | NOT | No |

A bool query can contain multiple clauses of the same type. All `must` and `filter` clauses must match; if any sub-query in `must_not` matches, the document is excluded; `should` is interpreted according to the minimum match rules.

### 2.3. Logic illustration

```mermaid
flowchart TD
    D["Document"] --> M{"All must match?"}
    M -->|No| X["Exclude document"]
    M -->|Yes| F{"All filter match?"}
    F -->|No| X
    F -->|Yes| N{"Any must_not matches?"}
    N -->|Yes| X
    N -->|No| S{"Meets minimum_should_match?"}
    S -->|No| X
    S -->|Yes| H["Document returned"]
    H --> SCORE["Score from matching query-context clauses"]
```

The diagram illustrates document selection logic at a conceptual level. In actual execution, Elasticsearch/Lucene processes query clauses and scoring using internal optimizations; this should not be interpreted as a fixed sequential execution order.

## 3. Query context and Filter context

### 3.1. Query context: how well does a document match?

Query context answers the question:

> Does the document match this query, and how relevant is it?

Queries placed in `must` and `should` typically run in query context. Elasticsearch can calculate `_score` based on query type, term statistics, similarity (usually BM25 for full-text under default settings), boost, and related factors.

Example:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ]
    }
  }
}
```

Documents whose title matches "Elasticsearch" receive a relevance score. Two matching documents can still have different `_score` values due to term frequency, field length, similarity, and other scoring factors.

### 3.2. Filter context: does the document satisfy the condition?

Filter context only answers true/false. It does not calculate a relevance score for that condition.

Example:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

The category and price conditions are structural conditions. A product priced at 250,000 is not "more relevant" than one priced at 300,000 simply because its price is lower; they merely both satisfy the filter.

### 3.3. When to use which clause?

| Requirement | Appropriate clause | Reason |
|---|---|---|
| Title must contain the keyword | `must` | Full-text relevance needs to contribute to the score |
| Category must equal search | `filter` | Exact match condition, no score needed |
| Price must be below threshold | `filter` | Structural range condition |
| Tag java or vector makes results more useful | `should` | Boosts score or requires match depending on minimum |
| Must not be a draft product | `must_not` | Exclusion |
| Must have the published_at field | `filter` containing `exists` | Data condition check |

A practical rule of thumb: **use `filter` for stable true/false conditions; use `must`/`should` when the query content needs to affect relevance**. Do not put everything in `must` just to make the query look "readable".

### 3.4. Filter does not mean always cached

Filter context does not compute scores and can leverage Elasticsearch/Lucene optimizations and caching mechanisms. However, you should not claim that every filter is cached or always faster in every scenario. Caching depends on query type, segments, frequency, memory, version, and shard state.

Choose `filter` for accurate business semantics first; then measure performance on actual workloads.

## 4. `must` — all mandatory conditions with scoring

### 4.1. Multiple must clauses equal AND logic

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        },
        {
          "match": {
            "description": "Java"
          }
        }
      ]
    }
  }
}
```

A document must satisfy both sub-queries: title relevant to Elasticsearch **and** description relevant to Java.

Each query in `must` can contribute to the combined score of the bool query. If you only need a true/false check, consider placing the appropriate query in `filter`.

### 4.2. Must with multiple query types

`must` does not only contain `match`. It can contain `term`, `range`, `exists`, `nested`, nested bools, and many other queries. However, clause usage should align with scoring needs.

Example requiring a title match and a phrase in the description:

```json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": "Elasticsearch"
        }
      },
      {
        "match_phrase": {
          "description": "tìm kiếm toàn văn"
        }
      }
    ]
  }
}
```

Both conditions must hold. If the description query is purely an existence check rather than a relevance signal, it can be redesigned to avoid unnecessary scoring.

### 4.3. Must is not always the best choice for exact conditions

Example:

```json
{
  "bool": {
    "must": [
      { "term": { "category": "search" } },
      { "range": { "price_vnd": { "lte": 300000 } } }
    ]
  }
}
```

This query is valid. However, if category and price are merely structural filters, they should be moved to `filter` to express the intent accurately and avoid unnecessary scoring.

## 5. `filter` — mandatory conditions without scoring

### 5.1. Using filter for category, status, date, and price

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "published_at": {
              "gte": "2026-01-01"
            }
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

All filters must be satisfied. None of the filters increase or decrease `_score`.

### 5.2. Combining must and filter

A product search query usually has both relevance and structural conditions:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "term": {
            "status": "published"
          }
        },
        {
          "range": {
            "price_vnd": {
              "lte": 300000
            }
          }
        }
      ]
    }
  }
}
```

A document must be relevant to the keyword while simultaneously meeting category, status, and price criteria. The score primarily comes from the queries in `must`; the filters merely restrict the set of candidate documents.

### 5.3. Filters can be nested

You can place a bool query inside `filter` when you need to group logic:

```json
{
  "bool": {
    "filter": [
      {
        "bool": {
          "should": [
            { "term": { "category": "search" } },
            { "term": { "category": "database" } }
          ],
          "minimum_should_match": 1
        }
      },
      {
        "range": {
          "price_vnd": {
            "lte": 300000
          }
        }
      }
    ]
  }
}
```

This means category must be `search` **or** `database`, and price must not exceed 300,000. Because the inner bool sits inside filter context, this condition group contributes no relevance score.

## 6. `should` — OR conditions and boosting relevance

### 6.1. Multiple should clauses usually mean OR

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "term": {
            "tags": "java"
          }
        },
        {
          "term": {
            "tags": "vector"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

A document must match at least one of the two conditions. If `minimum_should_match` is omitted, you need to understand the default rule before predicting results.

### 6.2. Default `should` behavior may only boost scores

This is one of the most common mistakes.

If a bool query has at least one `must` or `filter` clause, and has `should` clauses **without specifying `minimum_should_match`**, the default value is **0**. That means the `should` clauses are optional: a document does not need to match any `should` clause to be returned as long as it satisfies `must`/`filter`.

Example:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ],
      "should": [
        {
          "term": {
            "tags": "java"
          }
        },
        {
          "term": {
            "tags": "vector"
          }
        }
      ]
    }
  }
}
```

With this query:

- A document must match the title "Elasticsearch".
- A document must belong to category `search`.
- Having the `java` or `vector` tag increases the score.
- Documents without either tag can still appear if they satisfy `must` and `filter`.

If the business requirement is "must have at least one tag: `java` or `vector`", you must write:

```json
{
  "minimum_should_match": 1
}
```

### 6.3. Default rules for minimum_should_match

| Bool structure | Default `minimum_should_match` when `should` is present |
|---|---:|
| Only `should`, no `must` and no `filter` | 1 |
| At least one `must` or `filter` present | 0 |
| `minimum_should_match` explicitly declared | Uses the declared value |

This rule causes the exact same `should` array to be mandatory in one query while acting purely as a score boost in another.

**Explicitly declare `minimum_should_match` whenever the business requirement depends on it.** This saves query readers and test suites from having to infer behavior from the remaining clauses.

### 6.4. Using should for ranking instead of a requirement

For example, finding all products relevant to "Elasticsearch" in category `search`, while prioritizing books with the `java` tag:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ],
      "should": [
        {
          "term": {
            "tags": "java"
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

All relevant products can still appear. Products with the `java` tag are prioritized via the `should` clause score. If a product lacks the `java` tag but still satisfies `must`/`filter`, it is not excluded.

### 6.5. Boosting a should clause

You can set `boost` to adjust a query's contribution:

```json
{
  "bool": {
    "should": [
      {
        "term": {
          "tags": {
            "value": "java",
            "boost": 2.0
          }
        }
      },
      {
        "term": {
          "tags": "vector"
        }
      }
    ],
    "minimum_should_match": 0
  }
}
```

Here, matching the `java` tag receives a higher relative weight. Boosting does not guarantee a fixed ranking order across every corpus; scores and ordering must be evaluated using real test queries.

## 7. `must_not` — excluding matching documents

### 7.1. Syntax

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must_not": [
        {
          "term": {
            "status": "archived"
          }
        },
        {
          "term": {
            "is_deleted": true
          }
        }
      ]
    }
  }
}
```

A document is excluded if it matches **any** sub-query in `must_not`. The logic can be understood as:

```text
NOT status = archived
AND NOT is_deleted = true
```

`must_not` executes in filter context and does not contribute to the score.

### 7.2. Combining must_not with must and filter

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "category": "search"
          }
        }
      ],
      "must_not": [
        {
          "term": {
            "status": "draft"
          }
        },
        {
          "term": {
            "is_deleted": true
          }
        }
      ]
    }
  }
}
```

A document must be relevant to Elasticsearch, belong to category `search`, and simultaneously not be `draft` and not be marked as deleted.

### 7.3. Must_not and missing fields

Example:

```json
{
  "bool": {
    "must_not": [
      {
        "exists": {
          "field": "published_at"
        }
      }
    ]
  }
}
```

This query returns documents that have no indexed value for `published_at`. Results may include documents with a missing field, default explicit `null`, empty arrays, or values ignored due to mapping. Inspect the mapping before interpreting this simply as "JSON lacks the key".

### 7.4. Distinguishing must_not from deleting documents

`must_not` only excludes documents from a query's results. It does not delete data from the index. To delete documents, you need to use the Delete API or Delete By Query through a controlled process.

If the application needs to protect sensitive data, do not rely solely on a client-submitted `must_not` clause. Authorization conditions must be enforced on the server or via Elasticsearch security to prevent users from dropping exclusion clauses.

## 8. Nested bool queries for grouping logic

### 8.1. Combining AND with OR

Requirement: a product must belong to category `search`, and have tag `java` **or** `vector`.

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "category": "search"
          }
        },
        {
          "bool": {
            "should": [
              { "term": { "tags": "java" } },
              { "term": { "tags": "vector" } }
            ],
            "minimum_should_match": 1
          }
        }
      ]
    }
  }
}
```

The inner bool expresses OR. The outer bool places both the inner bool and the category condition in `filter`, so both the category and the OR group must be satisfied.

### 8.2. Combining NOT with an OR group

Requirement: retrieve products that do not belong to category `database` and do not have status `draft` or `archived`.

```json
{
  "bool": {
    "must_not": [
      {
        "terms": {
          "category": ["database"]
        }
      },
      {
        "terms": {
          "status": ["draft", "archived"]
        }
      }
    ]
  }
}
```

Sub-queries in `must_not` are combined with exclusion logic: a document matching either group will be excluded.

### 8.3. Avoiding logical grouping errors when translating business requirements to DSL

Requirement:

```text
(category = search OR category = database)
AND price_vnd <= 300000
AND status != archived
```

Corresponding DSL structure:

```json
{
  "bool": {
    "filter": [
      {
        "bool": {
          "should": [
            { "term": { "category": "search" } },
            { "term": { "category": "database" } }
          ],
          "minimum_should_match": 1
        }
      },
      {
        "range": {
          "price_vnd": {
            "lte": 300000
          }
        }
      }
    ],
    "must_not": [
      {
        "term": {
          "status": "archived"
        }
      }
    ]
  }
}
```

When a query has multiple levels of AND/OR/NOT, write out the business expression first before translating it into nested bools. This helps prevent placing `minimum_should_match` at the wrong level or accidentally turning an OR group into an optional condition.

### 8.4. Nested bools do not automatically create nested document semantics

A nested bool query only groups query logic. It is not equivalent to a `nested` mapping.

If a document contains an array of objects and multiple conditions must match **the same array element**, you must use a `nested` query targeting the right path. Placing two bool clauses inside a regular bool on an `object` field does not automatically preserve correlation across array elements.

## 9. `minimum_should_match` in more detail

### 9.1. Integer

With four `should` clauses:

```json
{
  "minimum_should_match": 2
}
```

The document must match at least two out of the four sub-queries.

### 9.2. Percentage

```json
{
  "minimum_should_match": "75%"
}
```

With four clauses, 75% corresponds to at least three clauses. For other clause counts, Elasticsearch applies rounding rules according to the `minimum_should_match` syntax; verify specific cases instead of assuming arbitrary rounding behavior.

### 9.3. Negative value

```json
{
  "minimum_should_match": "-1"
}
```

With four clauses, `-1` means one clause is allowed to be missing, so three matching clauses are required. Negative values are useful when the number of clauses varies dynamically while you still want to permit a fixed number of non-matching clauses.

### 9.4. Conditional minimum

Conditional syntax can express a threshold that changes depending on the total number of `should` clauses, for example:

```json
{
  "minimum_should_match": "2<-25% 9<-3"
}
```

This is an advanced syntax: the effective threshold changes based on clause count. When using it in a dynamic query builder, consult the documentation for your Elasticsearch version and write tests for representative clause counts (low, medium, high). Do not deploy a complex expression to production without tests proving the required match counts.

## 10. Hands-on lab: building a Bool Query with a reference dataset

This lab uses the Kibana Dev Tools Console. Use a dedicated index named `es-lab-bool-001`. You need permissions to create an index, write documents, and search. Check before creating:

```http
HEAD /es-lab-bool-001
```

If the index already exists, pick a new name and replace it consistently across all requests; do not delete or overwrite other data.

### Step 1 — Create the mapping

```http
PUT /es-lab-bool-001
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "title": { "type": "text" },
      "description": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "price_vnd": { "type": "long" },
      "stock": { "type": "integer" },
      "tags": { "type": "keyword" }
    }
  }
}
```

The fields are chosen by role:

- `title` and `description` are `text` for full-text queries.
- `category`, `status`, and `tags` are `keyword` for exact term/filter matching.
- `price_vnd` is `long` for numeric range/sort.
- `stock` is `integer` for quantity conditions.

Read back the mapping:

```http
GET /es-lab-bool-001/_mapping
```

### Step 2 — Ingest six documents

The dataset includes cases to distinguish each clause:

```http
POST /es-lab-bool-001/_bulk
{"index":{"_id":"p01"}}
{"sku":"ES-001","title":"Elasticsearch căn bản","description":"Học tìm kiếm và Java","category":"search","status":"published","price_vnd":250000,"stock":12,"tags":["java","elasticsearch"]}
{"index":{"_id":"p02"}}
{"sku":"ES-002","title":"Elasticsearch bản nháp","description":"Tài liệu đang biên tập","category":"search","status":"draft","price_vnd":290000,"stock":5,"tags":["legacy"]}
{"index":{"_id":"p03"}}
{"sku":"DB-003","title":"SQL và cơ sở dữ liệu","description":"Truy vấn quan hệ","category":"database","status":"published","price_vnd":299999,"stock":8,"tags":["sql","database"]}
{"index":{"_id":"p04"}}
{"sku":"ES-004","title":"Elasticsearch nâng cao","description":"Tối ưu truy vấn phân tán","category":"search","status":"published","price_vnd":450000,"stock":3,"tags":["search"]}
{"index":{"_id":"p05"}}
{"sku":"API-005","title":"API tích hợp","description":"Kết nối dịch vụ Java","category":"application","status":"archived","price_vnd":250000,"stock":5,"tags":["java","api"]}
{"index":{"_id":"p06"}}
{"sku":"ES-006","title":"Elasticsearch và Vector Search","description":"Tìm kiếm vector kết hợp","category":"search","status":"published","price_vnd":280000,"stock":2,"tags":["vector","search"]}
```

`_bulk` uses NDJSON: each action line is paired with a document line, and the payload ends with a newline. Check `errors: false` along with each entry in `items[].index`; HTTP 200 does not guarantee that every item succeeded.

Refresh so that searches see the fixtures:

```http
POST /es-lab-bool-001/_refresh
GET /es-lab-bool-001/_count
```

Expect `count: 6`. If it does not equal 6, stop and resolve ingest errors before evaluating queries.

### Step 3 — T01: Using must only

Find products whose title is relevant to Elasticsearch:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "status"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p02`, `p04`, `p06`**. All of them have a title containing the word "Elasticsearch". `_score` may differ depending on content and similarity configuration.

### Step 4 — T02: Using filter only

Filter products belonging to `search` with a price not exceeding 300,000:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "category", "price_vnd"],
  "query": {
    "bool": {
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p02`, `p06`**. `p04` is excluded because its price is 450,000. This is filter context; these conditions do not need to contribute to the score.

### Step 5 — T03: Combining must and filter

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "category", "price_vnd"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p02`, `p06`**. The title keyword is mandatory, while category and price must also be satisfied.

### Step 6 — T04: Adding must_not

Exclude documents with status `draft`:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "status", "price_vnd"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "must_not": [
        {
          "term": {
            "status": "draft"
          }
        }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01` and `p06`**. `p02` satisfies `must` and `filter` but is excluded by `must_not`.

### Step 7 — T05: should is optional by default when must/filter is present

Add two priority conditions without setting a minimum:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "tags"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "Elasticsearch"
          }
        }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ]
    }
  }
}
```

Expected IDs: **`p01`, `p02`, `p06`**. `should` is optional by default because the bool query has `must` and `filter`. `p01` has tag `java` and `p06` has tag `vector`, so these two documents may receive a higher score than `p02`. Do not predict exact scores because they depend on the corpus and similarity.

### Step 8 — T06: Setting minimum_should_match = 1

Keep the previous query and add:

```json
{
  "minimum_should_match": 1
}
```

Full request:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "title", "tags"],
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ],
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ],
      "minimum_should_match": 1
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01` and `p06`**. `p02` is excluded because it matches neither the `java` nor `vector` tag. This is a difference in the **result set**, not just the score.

### Step 9 — T07: Grouping OR using a nested bool

Requirement: products with category `search` or `database`, and status `published`:

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "category", "status"],
  "query": {
    "bool": {
      "filter": [
        {
          "bool": {
            "should": [
              { "term": { "category": "search" } },
              { "term": { "category": "database" } }
            ],
            "minimum_should_match": 1
          }
        },
        {
          "term": {
            "status": "published"
          }
        }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Expected IDs: **`p01`, `p03`, `p04`, `p06`**. `p02` is `draft`; `p05` is `archived` and has category `application`.

### Step 10 — T08: Bool with only should

```http
POST /es-lab-bool-001/_search
{
  "size": 10,
  "_source": ["sku", "tags"],
  "query": {
    "bool": {
      "should": [
        { "term": { "tags": "java" } },
        { "term": { "tags": "vector" } }
      ]
    }
  },
  "sort": [
    { "sku": "asc" }
  ]
}
```

Because the bool query has only `should` and no `must`/`filter`, the default `minimum_should_match` is 1. Expected IDs: **`p01`, `p05`, and `p06`**. `p01`/`p05` have `java`; `p06` has `vector`.

### Step 11 — Expected IDs reference table

| Test | Logic | Expected IDs |
|---|---|---|
| T01 | must title Elasticsearch | `p01, p02, p04, p06` |
| T02 | filter category search AND price ≤ 300000 | `p01, p02, p06` |
| T03 | must title AND filter category/price | `p01, p02, p06` |
| T04 | T03 AND NOT status draft | `p01, p06` |
| T05 | T03 + should java/vector optional by default | `p01, p02, p06` |
| T06 | T03 + should java/vector, minimum 1 | `p01, p06` |
| T07 | category search OR database AND status published | `p01, p03, p04, p06` |
| T08 | Only should java OR vector | `p01, p05, p06` |

When testing, compare both the **ID set** and the total hit count. If ordering is a requirement, declare an explicit sort as in the examples; do not use arbitrary ordering in assertions.

## 11. Debugging Bool Queries

### 11.1. Validate the query before searching

You can verify the query structure:

```http
POST /es-lab-bool-001/_validate/query?explain=true&rewrite=true
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } }
      ],
      "should": [
        { "term": { "tags": "java" } }
      ],
      "must_not": [
        { "term": { "status": "draft" } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

The Validate API confirms whether the query is valid for the target/mapping and can provide explanation details. It does not prove that expected IDs are right; you still need to run Search against fixtures.

### 11.2. Search explain to understand scoring

```http
POST /es-lab-bool-001/_search
{
  "explain": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "should": [
        { "term": { "tags": { "value": "java", "boost": 2.0 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Search explain helps explain why a hit has a particular `_score`. It can display contributions from sub-queries, though the detailed output can be verbose and version-dependent.

### 11.3. Profile API to inspect execution cost

```http
POST /es-lab-bool-001/_search
{
  "profile": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "category": "search" } },
        { "range": { "price_vnd": { "lte": 300000 } } }
      ]
    }
  }
}
```

Profile provides query execution information per shard. Enabling profile introduces overhead; use it purposefully for investigation, not by default on every production request.

### 11.4. Questions to ask when a query returns wrong results

1. Is a mandatory condition sitting in `should` where `minimum_should_match` defaults to 0?
2. Is a filter-only condition placed in `must`, affecting the score unnecessarily?
3. Is a `must_not` clause excluding too broadly?
4. Is a child bool placed at the wrong level, making AND/OR differ from the business expression?
5. Is the query referencing the wrong field or wrong field type?
6. Does a nested array require a `nested` query instead of a regular bool?
7. Is the analyzer altering terms before matching?

Writing the requirement back out as a logical expression before editing the DSL often helps locate bugs faster.

## 12. Common pitfalls and how to avoid them

| Pitfall | Consequence | Fix |
|---|---|---|
| Using `should` for mandatory conditions without `minimum_should_match` | Documents not matching `should` still appear when `must`/`filter` is present | Set the minimum explicitly |
| Using `must` for all filters | Computes scores for conditions that only need true/false | Move structural conditions to `filter` |
| Thinking `must_not` deletes documents | Confusing search results with storage state | Use the Delete API if actual deletion is needed |
| Placing `minimum_should_match` at the wrong bool level | The OR group has unintended logic | Group with nested bools and test separately |
| Not understanding default `should` behavior | Same sub-query changes result sets when adding `must`/`filter` | Specify minimum explicitly and write regression tests |
| Placing two nested conditions in two separate `nested` queries | Can match two different array elements | Combine conditions targeting the same element into one `nested` query |
| Using nested bools instead of `nested` | Fails to preserve object element correlation | Use `nested` mapping/query with the right path |
| Combining multiple ORs without negative tests | Query may return extra documents | Add forbidden IDs to tests |
| Relying on scores to verify filter correctness | Score does not prove business logic accuracy | Compare expected IDs and filter assertions |
| Omitting sort when testing ordering | Order between runs may change | Use deterministic sorting and tie-breakers |
| Assuming filters are always cached | Wrong performance predictions | Measure real queries and monitor cache/cluster |
| Using `must_not` as the sole authorization mechanism | Clients can alter the query and drop the clause | Enforce security at the server/cluster level |

## 13. Notes for Java / Spring Data Elasticsearch integration

Java applications can build bool queries using the Elasticsearch Java API Client, Spring Data Elasticsearch Criteria/NativeQuery, or the corresponding query builder for their version.

Regardless of the API used, preserve the semantics:

- `must` for full-text or queries that need to contribute to relevance.
- `filter` for structural conditions like category, status, price, and dates.
- `should` for OR choices or score-boosting signals; declare `minimum_should_match` if a minimum match is required.
- `must_not` for exclusion conditions; do not treat it as a delete operation or standalone security mechanism.
- Nested bools to express AND/OR/NOT logic groups.
- Dedicated `nested` queries when relationships between fields of the same nested array element must be preserved.

When building dynamic queries from user requests:

1. Check for empty filter lists and invalid values.
2. Distinguish OR within a group from AND across groups.
3. Only add `should` when you know whether it is optional or mandatory.
4. Avoid creating an empty `should` array while still setting an incompatible minimum.
5. Never concatenate untrusted input into Query DSL; use controlled builders/APIs.
6. Write unit tests for query builder structure and integration tests against a realistic dataset.

Class names, builders, and methods for setting minimums depend on the Spring Data Elasticsearch / Java Client version. Check the API matching your project dependencies.

## 14. Self-check questions

1. What are the four clauses of a `bool` query, and what are their semantics?
2. How do query context and filter context differ?
3. When should a condition be placed in `must` instead of `filter`?
4. If `must` has multiple conditions, how many must a document match?
5. Does `filter` contribute to `_score`?
6. If a bool query has `must`, `filter`, and `should` without an explicit minimum, is `should` mandatory?
7. If a bool query only has `should`, what is the default minimum?
8. How do you require at least two out of four `should` clauses to match?
9. What logic does `must_not` use to combine multiple sub-queries?
10. Why is a nested bool useful when expressing `(A OR B) AND C`?
11. Does a nested bool replace a `nested` query?
12. When a query uses `should` purely for boosting, what minimum should be declared?
13. Why shouldn't you rely on scores to verify that a business filter is correct?
14. When should `must_not` containing `exists` be used?
15. If a mandatory condition is accidentally placed in `should` with minimum 0, what bug can occur?
16. How do you verify that a query is valid and returns accurate results against a reference dataset?
17. Why doesn't filter context mean every filter is always cached?
18. In Java/Spring Data Elasticsearch, why are both query builder unit tests and integration tests needed?

**Guided answers:**

1. `must`, `filter`, `should`, `must_not`: mandatory with score; mandatory without score; optional/OR or mandatory by minimum; exclusion.
2. Query context computes relevance; filter context only checks true/false.
3. When the query needs to contribute to the relevance score.
4. All sub-queries in `must` must match.
5. No.
6. No; the default minimum is 0 when `must` or `filter` is present.
7. 1.
8. Set `minimum_should_match: 2`.
9. Matching just one sub-query in `must_not` excludes the document.
10. To group the OR into a single sub-condition, then combine it with C via AND.
11. No; `nested` preserves array element correlation at the Lucene level.
12. 0.
13. Score reflects relevance, not correctness of the filter/ID set.
14. When finding documents that lack an indexed value for a field.
15. Documents failing the condition can still appear if the other `must`/`filter` clauses match.
16. Run the Validate API, then the Search API on a golden dataset and compare expected IDs.
17. Caching depends on query type, segments, frequency, memory, and system state.
18. Unit tests verify builder structure; integration tests verify semantics against actual mappings and a live cluster.

## 15. Key takeaways

A `bool` query combines four ways of handling conditions: **`must` requires a match and calculates score; `filter` requires a match without scoring; `should` represents OR or a relevance-boosting signal; `must_not` excludes documents matching its sub-conditions.** The most common pitfall is the default rule for `minimum_should_match`: when `must` or `filter` is present, `should` clauses are optional by default.

When designing queries, write the business expression first, pick clauses according to scoring intent, group AND/OR/NOT with nested bools, set minimums explicitly, and validate using a dataset with expected/forbidden IDs. In Java/Spring Data Elasticsearch, maintaining tests for both the query builder and actual search results keeps search logic reliable as mappings, analyzers, and product requirements evolve.
