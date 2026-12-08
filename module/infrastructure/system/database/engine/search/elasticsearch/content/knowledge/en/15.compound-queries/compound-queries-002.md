# Nesting Bool queries and interpreting minimum_should_match in Elasticsearch

A product search page may need to satisfy multiple conditions simultaneously: the product must be active, belong to the right category, fall within an allowed price range, and match at least one of the title, description, or tags fields. Meanwhile, a featured brand or recommended product flag may only be a **score-boosting** signal rather than a mandatory requirement.

Elasticsearch uses the **Bool query** to combine conditions using **must**, **filter**, **should**, and **must_not**. When Bool queries are nested, each level has its own condition scope. The **minimum_should_match** parameter determines how many `should` branches within a Bool query must match. Misunderstanding this scope can cause a query to return overly broad results or filter out documents that should have matched.

This lesson belongs to the **Compound Queries** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers document indexing, full-text search, and analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside hands-on practice with shard administration, query optimization, security, backups, and Java/Spring Data Elasticsearch integration. This lesson focuses on **nesting Bool queries and interpreting `minimum_should_match` accurately at each level**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the roles of `must`, `filter`, `should`, and `must_not` in a Bool query.
2. Distinguish between mandatory conditions, exclusion conditions, and score-boosting signals.
3. State the exact default rule for `minimum_should_match` when a Bool query contains `should`.
4. Read a nested Bool query tree and determine the scope of each `minimum_should_match`.
5. Differentiate Bool-level `minimum_should_match` from the similarly named parameter in `match`/`multi_match`.
6. Use positive integers, negative integers, positive percentages, negative percentages, and conditional expressions.
7. Design a product query with mandatory filters, a mandatory OR search group, and optional boost branches.
8. Inspect queries using the Validate API, Explain API, Profile API, and a hands-on dataset.

## 2. What is a Bool query?

A Bool query is a compound query that combines sub-queries using Boolean logic. It has four clause groups:

| Clause | Meaning | Contributes to `_score`? |
|---|---|---|
| `must` | Sub-queries must match | Yes |
| `filter` | Conditions must match, evaluated in filter context | No |
| `should` | Sub-queries should match; whether required depends on `minimum_should_match` | Yes |
| `must_not` | Sub-queries must not match | No |

A Bool query can contain multiple clauses of the same type and can also nest other Bool queries inside any clause that accepts a query. Example:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "wireless headphones"
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "active"
          }
        }
      ],
      "should": [
        {
          "term": {
            "featured": true
          }
        }
      ],
      "must_not": [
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

Reading the query above:

- `title` must match the search terms.
- `status` must be `active`, though the filter adds no score.
- `featured=true` is a score-boosting signal if the document has that attribute.
- Documents with `is_deleted=true` are excluded.

Key point: because the Bool query has `must` and `filter`, `should` in the example above is **not mandatory by default**. If a document is not featured yet satisfies `must`/`filter` and is not excluded by `must_not`, it can still appear.

## 3. The four clauses and how they work together

### 3.1. must: mandatory with scoring

`must` fits full-text queries that need to participate in ranking:

```json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": "wireless headphones"
        }
      }
    ]
  }
}
```

Every clause in the `must` array must match. The scores of those clauses can be combined into the document's `_score`.

### 3.2. filter: mandatory without scoring

`filter` fits exact-match or range-limiting conditions:

```json
{
  "bool": {
    "filter": [
      { "term": { "status": "active" } },
      { "term": { "category": "headphones" } },
      { "range": { "price_vnd": { "lte": 3000000 } } }
    ]
  }
}
```

Filter conditions must match, but they do not contribute to `_score`. Elasticsearch can optimize filter context and leverage caching where appropriate; however, you should not assume every filter is guaranteed to be cached.

### 3.3. should: alternative choices or score-boosting signals

`should` can play two roles:

- **Mandatory OR condition:** at least one of the branches must match.
- **Optional ranking signal:** matching branches add to the score, but non-matching documents are not excluded.

Which role applies depends on `minimum_should_match` and sibling clauses at the same level. This is the source of many query bugs.

### 3.4. must_not: exclusion

`must_not` excludes documents matching one or more conditions:

```json
{
  "bool": {
    "must_not": [
      { "term": { "is_deleted": true } },
      { "term": { "visibility": "private" } }
    ]
  }
}
```

These conditions run in filter context and add no score. For access permissions or tenant isolation, design filters/exclusions based on server-authenticated identity; never allow clients to omit security conditions.

## 4. Default rules for minimum_should_match

Here is the rule to remember:

- If a Bool query has one or more `should` clauses and **no `must` or `filter`**, at least **one** `should` clause must match by default.
- If a Bool query has `must` or `filter`, `should` is **optional** by default: `minimum_should_match = 0`.
- `minimum_should_match` can be declared explicitly to override the default.

This rule is evaluated **independently on each Bool query**. A child Bool query does not inherit the default from a parent Bool query.

### 4.1. Only should: defaults to at least one branch

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        { "match": { "title": "wireless" } },
        { "match": { "description": "wireless" } }
      ]
    }
  }
}
```

Because this Bool query has no `must` or `filter`, at least one of the two branches must match. This is the familiar OR semantics.

### 4.2. With filter: should becomes optional

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "should": [
        { "match": { "title": "wireless" } },
        { "match": { "description": "wireless" } }
      ]
    }
  }
}
```

This query can return **every active product**, even products that do not match the word "wireless". The two `should` branches merely add score to documents that match them. If the intent is "product must be active **and** must match either title or description", you need to add `minimum_should_match: 1` or nest the `should` group inside a mandatory child Bool query.

### 4.3. With must and should: should branches typically only boost

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "wireless headphones" } }
      ],
      "should": [
        { "term": { "brand": "acme-audio" } }
      ]
    }
  }
}
```

Every document must match the title. If the brand is `acme-audio`, the document may receive extra score; otherwise, it is still returned if the other mandatory conditions are satisfied.

### 4.4. Declaring explicitly for query readability

If `should` is only used for boosting, you can write explicitly:

```json
{
  "bool": {
    "must": [
      { "match": { "title": "wireless headphones" } }
    ],
    "should": [
      { "term": { "brand": "acme-audio" } }
    ],
    "minimum_should_match": 0
  }
}
```

If the `should` clauses form a mandatory OR condition:

```json
{
  "bool": {
    "filter": [
      { "term": { "status": "active" } }
    ],
    "should": [
      { "match": { "title": "wireless" } },
      { "match": { "description": "wireless" } }
    ],
    "minimum_should_match": 1
  }
}
```

Being explicit prevents readers and maintainers from having to infer behavior from defaults.

If the goal is to retrieve all documents within the index scope and then boost certain optional signals, put `match_all` in `must`:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match_all": {} }
      ],
      "should": [
        { "term": { "featured": { "value": true, "boost": 2 } } },
        { "term": { "brand": { "value": "acme-audio", "boost": 1.5 } } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Here `match_all` serves as the mandatory baseline condition; the `should` clauses only alter the score. This structure is clearer than using a `should`-only Bool query to mimic match-all.

## 5. Why nest Bool queries?

Suppose the search requirement is:

1. The product must be active.
2. The price must not exceed the budget.
3. At least one of three branches must match: `title`, `description`, or `tags`.
4. If the brand is preferred or the product is marked `featured`, boost the score to prioritize it.
5. Exclude soft-deleted products.

We can represent this as a tree:

```text
OUTER BOOL
|
+-- filter: status = active
|
+-- filter: price <= budget
|
+-- must: INNER BOOL
|   |
|   +-- should: title matches
|   +-- should: description matches
|   +-- should: tags matches
|   +-- minimum_should_match = 1
|
+-- should: brand is preferred (optional boost)
+-- should: featured = true (optional boost)
|
+-- must_not: is_deleted = true
```

The search group is placed inside a child Bool query, which becomes a `must` clause of the parent Bool query. As a result, the condition "at least one text branch matches" stays independent of the outer boost signals.

### 5.1. Bug example: putting all should clauses at the outer level

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "price_vnd": { "lte": 3000000 } } }
      ],
      "should": [
        { "match": { "title": "wireless headphones" } },
        { "match": { "description": "wireless headphones" } },
        { "term": { "tags": "noise-cancelling" } },
        { "term": { "featured": true } }
      ]
    }
  }
}
```

Because the outer Bool has `filter`, `should` defaults to optional. An active product under budget that does not match `title`, `description`, `tags`, and is not `featured` can still satisfy the query. This is a common mistake when an author assumes `should` always means "must match one of the choices".

### 5.2. The fix: group search choices into a child Bool

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "range": { "price_vnd": { "lte": 3000000 } } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless headphones" } },
              { "match": { "description": "wireless headphones" } },
              { "term": { "tags": "noise-cancelling" } }
            ],
            "minimum_should_match": 1
          }
        }
      ],
      "should": [
        { "term": { "brand": { "value": "acme-audio", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Here:

- The outer Bool has `filter`, `must`, and `must_not`.
- The `must` clause contains an inner Bool.
- The inner Bool only has `should` and sets `minimum_should_match: 1`, so at least one search branch must match.
- The outer `should` remains an optional boost because the outer Bool has `must`/`filter`.

This Bool-nesting pattern is very useful for search APIs: **business conditions**, **mandatory search groups**, and **optional ranking signals** have clearly separated scopes.

## 6. Each Bool query has its own minimum_should_match scope

`minimum_should_match` on a Bool query counts only the `should` clauses **directly belonging to that Bool query**. It does not count:

- `should` clauses inside a child Bool query.
- Terms produced by an analyzer inside a `match` query.
- Fields listed inside a `multi_match` query.
- Elements inside a document array.

Example:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } },
              { "term": { "tags": "wireless" } }
            ],
            "minimum_should_match": 2
          }
        }
      ],
      "should": [
        { "term": { "featured": true } },
        { "term": { "brand": "acme-audio" } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Reading across both scopes:

| Scope | `should` clauses counted | Threshold |
|---|---|---|
| Inner Bool inside `must` | `title`, `description`, `tags` | At least 2 |
| Outer Bool | `featured`, `brand` | 0, used only for score boosting |

The outer Bool does not override the inner Bool's threshold of 2. If you remove `minimum_should_match` from the inner Bool, it has only `should` and no `must`/`filter`, so its default becomes 1. If you add `must`/`filter` to the inner Bool, its default shifts to 0 unless explicitly re-declared.

### 6.1. No inheritance rule exists

There is no rule saying "because the parent Bool has a filter, all child Bools also have optional shoulds." Each Bool query evaluates its own direct clauses independently. This is why you must read the JSON structure as a tree rather than lumping every `should` across the entire query into a single group.

### 6.2. Three questions when reading a nested query

For each `bool` object, ask:

1. Which `should` clauses are direct children of this Bool?
2. Does this Bool have any direct `must` or `filter` clauses?
3. What is `minimum_should_match` set to on this specific Bool, or is it relying on a default?

Repeat these three questions for every child Bool. This approach makes it easy to spot exactly where a `minimum_should_match` is missing.

## 7. Value formats of minimum_should_match

The parameter can be an integer, a percentage, or a conditional expression. Each format suits a different type of requirement.

### 7.1. Positive integer: minimum number of clauses that must match

Example with 4 `should` branches:

```json
{
  "bool": {
    "should": [
      { "term": { "tags": "wireless" } },
      { "term": { "tags": "bluetooth" } },
      { "term": { "tags": "noise-cancelling" } },
      { "term": { "tags": "travel" } }
    ],
    "minimum_should_match": 2
  }
}
```

At least 2 out of the 4 clauses must match. A `should` clause can itself be a Bool query or another compound query; it still counts as **one direct clause** in the parent Bool.

### 7.2. Negative integer: number of clauses allowed not to match

With `minimum_should_match = -1` and 4 clauses:

- At most 1 clause is allowed not to match.
- At least 3 clauses must match.

With `-2` and 4 clauses, 2 clauses are allowed not to match, meaning at least 2 clauses must match.

### 7.3. Positive percentage

`75%` means the required number of matching clauses equals 75% of the total clauses, rounded down.

| Number of `should` clauses | `75%` required matches |
|---:|---:|
| 1 | 0 |
| 2 | 1 |
| 3 | 2 |
| 4 | 3 |
| 5 | 3 |
| 8 | 6 |

Special note for 1 clause: some percentage configurations can evaluate to 0; if business logic requires at least one branch, choose an integer or explicit condition rather than relying on a percentage. When a Bool only has `should`, the default is 1 **only when no explicit threshold is declared**.

### 7.4. Negative percentage

`-25%` means 25% of the total clauses are allowed not to match; the allowed non-matching count is rounded down, then subtracted from the total number of clauses.

| Number of `should` clauses | `75%` must match | `-25%` allowed unmatched | `-25%` must match |
|---:|---:|---:|---:|
| 4 | 3 | 1 | 3 |
| 5 | 3 | 1 | 4 |
| 8 | 6 | 2 | 6 |
| 9 | 6 | 2 | 7 |

For 4 or 8 clauses, `75%` and `-25%` yield the same result. For 5 or 9 clauses, they differ because rounding is applied on opposite sides. Thus **a negative percentage is not simply a rewrite of a positive percentage**.

### 7.5. Conditional expressions

When the number of clauses varies per query, you can use conditional thresholds:

```json
{
  "bool": {
    "should": [
      { "term": { "tags": "wireless" } },
      { "term": { "tags": "bluetooth" } },
      { "term": { "tags": "noise-cancelling" } },
      { "term": { "tags": "travel" } },
      { "term": { "tags": "over-ear" } },
      { "term": { "tags": "foldable" } },
      { "term": { "tags": "microphone" } },
      { "term": { "tags": "long-battery" } },
      { "term": { "tags": "usb-c" } },
      { "term": { "tags": "water-resistant" } }
    ],
    "minimum_should_match": "2<-25% 9<-3"
  }
}
```

Interpreting the expression `2<-25% 9<-3`:

- If there are at most 2 `should` clauses: all of them must match.
- If there are between 3 and 9 clauses: 25% of clauses are allowed not to match.
- If there are more than 9 clauses: at most 3 clauses are allowed not to match.

Conditional expressions are useful when an application generates a variable number of branches per query. Test at boundary counts: 2, 3, 9, and 10 clauses to confirm expected behavior.

## 8. Bool's minimum_should_match differs from Match query's

Elasticsearch uses the same parameter name across several query types, but their counting scopes differ.

### 8.1. At the Bool query level: counts `should` clauses

```http
GET /products/_search
{
  "query": {
    "bool": {
      "should": [
        { "match": { "title": "wireless headphones" } },
        { "match": { "description": "wireless headphones" } },
        { "term": { "tags": "travel" } }
      ],
      "minimum_should_match": 2
    }
  }
}
```

Here, at least 2 of the 3 **sub-queries** must match. A `match` query may itself match one or more terms inside a field, but the parent Bool views that entire clause as a single branch.

### 8.2. At the Match query level: counts analyzed terms

```http
GET /products/_search
{
  "query": {
    "match": {
      "title": {
        "query": "wireless noise cancelling headphones",
        "minimum_should_match": "75%"
      }
    }
  }
}
```

Here, `minimum_should_match` applies to the terms/conditions generated from the query text after analysis according to `match` query semantics, rather than counting Bool clauses.

### 8.3. Both scopes can be used together

```http
GET /products/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "match": {
            "title": {
              "query": "wireless noise cancelling headphones",
              "minimum_should_match": "75%"
            }
          }
        }
      ],
      "should": [
        { "term": { "featured": true } },
        { "term": { "brand": "acme-audio" } }
      ],
      "minimum_should_match": 1
    }
  }
}
```

In this example:

- The `match` query in `must` requires at least 75% of the search phrase's terms as interpreted by `match`.
- The outer Bool requires at least 1 of the 2 `should` clauses (`featured` or `brand`) to match.
- The `status: active` filter is mandatory without adding score.

The two identically named parameters do not overwrite each other because they belong to different query objects. Note, however, that this example also requires products to both match the title and satisfy one of the `featured`/`brand` branches; if that is not the business intent, adjust the placement or threshold of the Bool's `should`.

## 9. Designing a nested Bool for product search

Let's create the practice index `bool_nested_demo` with basic fields:

```http
PUT /bool_nested_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "description": { "type": "text" },
      "tags": { "type": "keyword" },
      "status": { "type": "keyword" },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "featured": { "type": "boolean" },
      "price_vnd": { "type": "long" },
      "is_deleted": { "type": "boolean" }
    }
  }
}
```

Add sample data:

```http
PUT /bool_nested_demo/_doc/p-1
{
  "product_id": "p-1",
  "title": "Wireless Noise Cancelling Headphones",
  "description": "Premium over-ear audio with long battery life",
  "tags": ["wireless", "bluetooth", "noise-cancelling"],
  "status": "active",
  "category": "headphones",
  "brand": "acme-audio",
  "featured": true,
  "price_vnd": 2500000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-2
{
  "product_id": "p-2",
  "title": "Wireless Headphones",
  "description": "Noise cancelling audio for travel",
  "tags": ["wireless", "travel"],
  "status": "active",
  "category": "headphones",
  "brand": "sound-lab",
  "featured": false,
  "price_vnd": 1800000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-3
{
  "product_id": "p-3",
  "title": "Wired Studio Headphones",
  "description": "Professional monitoring headphones",
  "tags": ["studio", "wired"],
  "status": "active",
  "category": "headphones",
  "brand": "acme-audio",
  "featured": true,
  "price_vnd": 2200000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-4
{
  "product_id": "p-4",
  "title": "Wireless Speaker",
  "description": "Portable bluetooth audio",
  "tags": ["wireless", "bluetooth"],
  "status": "inactive",
  "category": "speakers",
  "brand": "acme-audio",
  "featured": true,
  "price_vnd": 1200000,
  "is_deleted": false
}

PUT /bool_nested_demo/_doc/p-5
{
  "product_id": "p-5",
  "title": "Noise Cancelling Headphones",
  "description": "Wireless audio for commuting",
  "tags": ["noise-cancelling", "travel"],
  "status": "active",
  "category": "headphones",
  "brand": "sound-lab",
  "featured": false,
  "price_vnd": 3200000,
  "is_deleted": true
}

POST /bool_nested_demo/_refresh
```

Lab objective: find active, non-deleted headphone products priced at most 3,000,000 VND that match at least two of the three branches (`title`/`description`/`tags`), while prioritizing `acme-audio` brand and `featured` products.

### 9.1. Complete query

```http
GET /bool_nested_demo/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        { "term": { "category": "headphones" } },
        { "range": { "price_vnd": { "lte": 3000000 } } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              {
                "match": {
                  "title": {
                    "query": "wireless noise cancelling",
                    "operator": "or"
                  }
                }
              },
              {
                "match": {
                  "description": {
                    "query": "wireless noise cancelling",
                    "operator": "or"
                  }
                }
              },
              {
                "terms": {
                  "tags": [
                    "wireless",
                    "noise-cancelling",
                    "travel"
                  ]
                }
              }
            ],
            "minimum_should_match": 2
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": {
              "value": "acme-audio",
              "boost": 2
            }
          }
        },
        {
          "term": {
            "featured": {
              "value": true,
              "boost": 1.5
            }
          }
        }
      ],
      "must_not": [
        { "term": { "is_deleted": true } }
      ]
    }
  }
}
```

Reading each level:

| Position | Condition | Meaning |
|---|---|---|
| Outer Bool `filter` | `status`, `category`, `price` | All must be true, no score added |
| Inner Bool inside `must` | 3 branches: `title`, `description`, `tags` | This group is mandatory |
| Inner Bool `minimum_should_match: 2` | At least 2 of the 3 branches | Cannot match only a single branch |
| Outer Bool `should` | `brand` and `featured` | Score boost only, not mandatory |
| Outer Bool `must_not` | `is_deleted = true` | Excludes soft-deleted documents |

With the sample data, `p-1` matches the `title` and `tags` branches, while `description` lacks the two search terms; `p-2` can match all three branches. `p-3` does not contain `wireless` or `noise-cancelling` in `title`, `description`, or `tags`, so it fails the threshold of 2. `p-4` is excluded by status/category; `p-5` is excluded by price and `is_deleted`. Exact results must be confirmed by running the query against a cluster rather than inferred solely from descriptions.

### 9.2. Try changing the threshold from 2 down to 1

Change `minimum_should_match` on the inner Bool to 1. The result set may widen because only one branch needs to match. If changed to 3, a document must match all three branches. Experiment with these values to see how thresholds impact recall and precision.

### 9.3. Try placing the threshold mistakenly on the outer Bool

If you delete the inner Bool and move the three search branches up to the outer Bool while the outer Bool still has `filter`, `should` defaults to 0. Even if you set `minimum_should_match: 1` on the outer Bool, the `brand`/`featured` branches at the same level will be counted toward the threshold as well. This can allow a product that does not match any keywords to still pass the OR condition just because it is `featured`. Nesting the search group as a child Bool inside `must` separates **search requirements** from **boost signals**.

## 10. Multi-level nesting and identifying the right scope

A query can have multiple levels:

```json
{
  "bool": {
    "filter": [
      { "term": { "tenant_id": "tenant-1" } }
    ],
    "must": [
      {
        "bool": {
          "should": [
            { "match": { "title": "camera" } },
            {
              "bool": {
                "should": [
                  { "match": { "description": "camera" } },
                  { "term": { "tags": "camera" } }
                ],
                "minimum_should_match": 1
              }
            }
          ],
          "minimum_should_match": 1
        }
      }
    ]
  }
}
```

Here there are three Bool queries:

1. Outer Bool: filters tenant and requires (`must`) a child Bool.
2. Bool inside `must`: at least one of `title` or the deeper nested Bool must match.
3. Deeper Bool: at least one of `description` or `tags` must match.

Each `minimum_should_match` governs only the direct `should` clauses inside its enclosing Bool. The level-3 threshold does not count the `title` branch at level 2; the level-2 threshold does not count the level-3 `should` clauses as direct clauses either.

### 10.1. Using must_not inside a child Bool

For example, requiring at least one of two content types while excluding documents with a blocked tag:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "camera" } },
              { "match": { "description": "camera" } }
            ],
            "minimum_should_match": 1,
            "must_not": [
              { "term": { "tags": "blocked" } }
            ]
          }
        }
      ]
    }
  }
}
```

The child Bool has `should` and `must_not` without `must`/`filter`, so `should` defaults to 1; here it is declared explicitly for readability. A document must match at least one `camera` branch and must not have the `blocked` tag.

### 10.2. Avoiding unnecessary Bool nesting

Nesting Bool queries expresses logical grouping, but you should not create deep layers just to wrap every single simple query when no condition boundary is needed. Overly complex queries are hard to maintain and can increase rewrite/debugging costs. Only create a child Bool when you need to:

- Isolate an OR group as a single mandatory condition.
- Apply an independent `minimum_should_match`.
- Group filters or exclusions that share a common semantic meaning.
- Separate optional ranking signals from match requirements.

## 11. minimum_should_match with percentages and conditional expressions

When an application generates a `should` list of variable length, a fixed threshold can be too strict or too loose. Percentages and conditional expressions allow policies relative to group size.

### 11.1. Positive and negative integers

With 6 `should` clauses:

| Value | Interpretation | Minimum clauses required to match |
|---|---|---:|
| 1 | At least one clause | 1 |
| 3 | At least three clauses | 3 |
| -1 | One clause allowed not to match | 5 |
| -2 | Two clauses allowed not to match | 4 |

### 11.2. Positive and negative percentages

With 5 `should` clauses:

- `75%`: requires `floor(5 × 0.75) = 3` matching clauses.
- `-25%`: allows `floor(5 × 0.25) = 1` unmatched clause, so 4 clauses must match.

As the clause count changes, the two percentage styles can diverge due to rounding rules. Test with small counts, odd counts, and real boundary values.

### 11.3. Conditional minimum

Example:

```json
{
  "bool": {
    "should": [
      { "term": { "tags": "a" } },
      { "term": { "tags": "b" } },
      { "term": { "tags": "c" } },
      { "term": { "tags": "d" } },
      { "term": { "tags": "e" } },
      { "term": { "tags": "f" } },
      { "term": { "tags": "g" } },
      { "term": { "tags": "h" } },
      { "term": { "tags": "i" } },
      { "term": { "tags": "j" } }
    ],
    "minimum_should_match": "2<-25% 9<-3"
  }
}
```

Interpreting `2<-25% 9<-3`:

- If there are at most 2 `should` clauses: all must match.
- If there are 3 to 9 clauses: 25% of clauses are allowed not to match.
- If there are more than 9 clauses: at most 3 clauses are allowed not to match.

Conditional expressions are useful when an application generates a varying number of branches per query. Test at boundaries: 2, 3, 9, and 10 clauses to verify expected behavior.

## 12. Distinguishing Bool should from OR in other queries

Not every multi-choice structure requires Bool `should`.

| Need | Usually appropriate query |
|---|---|
| One field accepting multiple keyword values | `terms` |
| One of multiple full-text queries | `bool.should` |
| One query across multiple fields with a score combination strategy | `multi_match` |
| Exclusion condition | `must_not` |
| Exact condition without scoring | `filter` |
| Multiple terms within text must meet a threshold | `match` with `operator`/`minimum_should_match` |
| Checking numeric/date ranges | `range` or other appropriate queries |

`terms` example:

```http
GET /products/_search
{
  "query": {
    "terms": {
      "category": [
        "headphones",
        "earbuds",
        "speakers"
      ]
    }
  }
}
```

This query finds documents whose `category` equals one of the listed values. If each choice needs a different boost or you are mixing full-text and exact queries, Bool `should` is more flexible.

## 13. Scoring: how do must, should, and filter contribute?

In a Bool query:

- Scores from sub-queries in `must` and matching `should` clauses can be summed into the document's score.
- `filter` and `must_not` do not contribute to the score.
- `minimum_should_match` controls the count condition on `should` branches; it does not create a boost itself.

Example:

```http
GET /products/_search
{
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "wireless headphones" } }
      ],
      "should": [
        { "term": { "brand": { "value": "acme-audio", "boost": 2 } } },
        { "term": { "featured": { "value": true, "boost": 1.5 } } }
      ],
      "filter": [
        { "term": { "status": "active" } }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Documents must match `title` and `status: active`. `brand`/`featured` only boost the score. If you change the outer Bool's `minimum_should_match` to 1, documents must match at least one of the two boost signals; this changes the **qualifying condition**, not just the ranking.

### 13.1. Use constant_score when a condition should not rank by term statistics

In some cases, if you want a condition to participate with a fixed score, you can use `constant_score`, though business filtering attributes usually still belong in filter context. Do not wrap every filter in `constant_score`; only use it when ranking semantics genuinely call for it.

### 13.2. Do not use should as a security boundary

Mandatory tenant, permission, and visibility conditions must be placed in `filter`/`must_not` server-side based on authenticated identity. If a security condition is put into `should` alongside another `filter`/`must`, it can become optional by default and leak documents. `minimum_should_match` serves query logic, not an authorization layer.

## 14. Validating and explaining queries

When a nested query does not return expected results, inspect syntax, clause scopes, and why a specific document failed to match.

### 14.1. Validate API

```http
POST /bool_nested_demo/_validate/query?explain=true
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } }
            ],
            "minimum_should_match": 1
          }
        }
      ]
    }
  }
}
```

The Validate API checks whether a query is valid and shows how it is interpreted/rewritten. It does not prove that production data is right or that relevance meets requirements.

### 14.2. Explain API

```http
GET /bool_nested_demo/_explain/p-1
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } },
              { "term": { "tags": "wireless" } }
            ],
            "minimum_should_match": 2
          }
        }
      ]
    }
  }
}
```

Explain shows whether a document matches and breaks down score components. If a document does not match, inspect the failure explanation to see whether `filter`, `must`, or the `should` threshold caused it. For a non-existent document, the API reports not found rather than performing scoring analysis.

### 14.3. Profile API

```http
GET /bool_nested_demo/_search
{
  "profile": true,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "wireless" } },
              { "match": { "description": "wireless" } },
              { "term": { "tags": "wireless" } }
            ],
            "minimum_should_match": 2
          }
        }
      ]
    }
  }
}
```

Profile reveals per-shard execution components and timings. This tool carries overhead; use it purposefully in dev/test or diagnostics, and do not enable it indiscriminately for every production request.

## 15. Performance and maintainability

Nested Bool queries are expressive, but the query tree should remain well-structured.

| Factor | Impact | Recommendation |
|---|---|---|
| Many `should` clauses | Many branches to rewrite and evaluate | Limit fields/branches by use case |
| Deeply nested Bools | Hard to read and hard to debug failures | Only add levels when a separate logic scope is needed |
| Full-text across many fields | Increases scoring work | Choose fields and boosts intentionally |
| Low/high-cardinality filters | Caching and efficiency depend on data/frequency | Measure on real data; do not assume all filters cache |
| High `minimum_should_match` | Precision may rise, recall may drop | Evaluate on a representative query set |
| Low `minimum_should_match` | Broader results, possible extra noise | Add phrase/boost/filter constraints as needed |
| Wildcards or dynamic query builders | Can generate unexpectedly many clauses | Constrain branch counts and input |
| Tenant/security filters | Wrong placement can cause security bugs | Enforce server-side |

### 15.1. Avoid generating unbounded dynamic queries

If an application generates a `should` clause for every word, tag, field, or variant sent by a client, a single query can balloon to hundreds or thousands of clauses. Do the following:

- Limit input length, token count, and field count.
- Normalize query builders so duplicate clauses are not emitted.
- Use `terms` when the requirement is simply one field matching any of several values.
- Choose `minimum_should_match` based on group size and business semantics.
- Monitor query latency, rejected requests, and profiles on a realistic corpus.

### 15.2. Do not confuse should clause count with word count

If a Bool has 3 `should` clauses, each being a `match` query containing 5 words, Bool `minimum_should_match: 2` requires **2 of the 3 clauses to match**. It does not require 2 out of 15 words. To constrain the word count within a single `match`, set `minimum_should_match` inside the `match` query itself.

## 16. Common mistakes

**Mistake 1 — Thinking `should` is always mandatory.** When a Bool has `must` or `filter`, `should` is optional by default. If a mandatory OR is needed, set a threshold or nest the `should` group.

**Mistake 2 — Placing `minimum_should_match` at the wrong level.** The parameter only counts direct `should` clauses of its enclosing Bool. A parent Bool does not count `should` clauses inside a child Bool.

**Mistake 3 — Assuming parent thresholds propagate down to children.** Each Bool has an independent scope; declare thresholds on each group requiring its own rule.

**Mistake 4 — Putting boost signals and search conditions in the same `should` group.** If the outer Bool has a `filter`, a boost branch can satisfy the OR threshold even when no text matched. Isolate the search group into a child Bool inside `must`.

**Mistake 5 — Confusing Bool MSM with Match MSM.** One counts query clauses; the other evaluates analyzed terms of a text query.

**Mistake 6 — Using percentages without checking rounding rules.** `75%` and `-25%` behave differently for certain clause counts; test at boundaries.

**Mistake 7 — Using a `should`-only Bool to express match-all with boosts.** A `should`-only group acts as an OR query. If the goal is to return all documents and only boost those matching optional signals, place `match_all` in `must` and put `should` in the same Bool with `minimum_should_match: 0`.

**Mistake 8 — Using `must` for all conditions.** Exact conditions such as `status`/`category`/`tenant` usually belong in filter context so they do not distort relevance.

**Mistake 9 — Using `should` for access control.** `should` branches can be optional; access permissions must be mandatory server-enforced conditions.

**Mistake 10 — Nesting Bools too deeply.** The query tree becomes hard to understand and maintain; create new levels only when an independent logical scope is required.

**Mistake 11 — Thinking `must_not` makes `should` mandatory.** The default rule depends on `must`/`filter`; do not infer from `must_not` presence. When explicit behavior is needed, declare `minimum_should_match`.

**Mistake 12 — Blindly relaxing thresholds upon seeing 0 hits.** Inspect mappings, analyzers, `filter`, `must`, nested paths, and the Explain API before loosening thresholds.

## 17. Application examples and integration

### 17.1. Multi-signal article search

Requirements:

- Must be published.
- Must belong to the current tenant.
- Must match at least one of `title`, `summary`, or `body`.
- Boost score if tags match or author is preferred.
- Exclude hidden articles.

```http
GET /articles/_search
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenant_id": "tenant-1" } },
        { "term": { "status": "published" } }
      ],
      "must": [
        {
          "bool": {
            "should": [
              { "match": { "title": "elasticsearch bool query" } },
              { "match": { "summary": "elasticsearch bool query" } },
              { "match": { "body": "elasticsearch bool query" } }
            ],
            "minimum_should_match": 1
          }
        }
      ],
      "should": [
        { "term": { "tags": { "value": "elasticsearch", "boost": 2 } } },
        { "term": { "author_id": { "value": "author-1", "boost": 1.5 } } }
      ],
      "must_not": [
        { "term": { "is_hidden": true } }
      ]
    }
  }
}
```

This is a standard pattern in search applications: tenant/status are mandatory, content must match, and tags/author only boost scores. The tenant filter must be constructed from server-side authenticated info rather than accepting arbitrary client values.

### 17.2. Elasticsearch Java API Client

Illustrative builder example for Java API Client 8.x:

```java
import co.elastic.clients.elasticsearch.ElasticsearchClient;
import co.elastic.clients.elasticsearch._types.FieldValue;
import co.elastic.clients.elasticsearch.core.SearchResponse;
import java.io.IOException;

public class ProductSearchService {
    private final ElasticsearchClient client;

    public ProductSearchService(ElasticsearchClient client) {
        this.client = client;
    }

    public SearchResponse<ProductDocument> search(String text)
            throws IOException {
        return client.search(s -> s
                .index("bool_nested_demo")
                .size(20)
                .query(q -> q.bool(outer -> outer
                    .filter(f -> f.term(t -> t
                        .field("status")
                        .value(FieldValue.of("active"))))
                    .must(m -> m.bool(inner -> inner
                        .should(sh -> sh.match(mt -> mt
                            .field("title")
                            .query(text)))
                        .should(sh -> sh.match(mt -> mt
                            .field("description")
                            .query(text)))
                        .minimumShouldMatch("1")))
                    .should(sh -> sh.term(t -> t
                        .field("featured")
                        .value(FieldValue.of(true))
                        .boost(1.5f)))
                )),
                ProductDocument.class);
    }
}
```

`ProductDocument` is an application-defined DTO. This example highlights a key point: the outer Bool has `filter`/`must` and an optional `should` boost; the inner Bool inside `must` has only `should`, so it sets `minimumShouldMatch("1")`. Builder names and data types should be checked against your project's specific Java API Client version.

With Spring Data Elasticsearch, queries can be built using the version-appropriate native query/builder to preserve nested Bool structure. Do not build JSON strings via manual string concatenation from untrusted input.

## 18. Practice exercises

### Exercise 1 — Observe default should behavior

Create two documents: one with a title matching the query, and one that only satisfies a `status` filter. Run a `should`-only Bool query, then add a `filter` and run again.

**Expected result:** observe that a `should`-only Bool requires at least one branch by default, whereas adding a `filter` makes `should` optional by default.

### Exercise 2 — Fix a query with the wrong scope

Place `title`, `description`, `tags`, and `featured` inside the same `should` of an outer Bool that has a `filter`. Observe that a document matching no text content but having `featured=true` can still be returned. Then nest the three content branches into a child Bool inside `must`.

**Expected result:** separate the mandatory OR group from the boost group.

### Exercise 3 — Test thresholds 1, 2, and 3

Using the `bool_nested_demo` index, run queries with the child Bool's `minimum_should_match` set to 1, 2, and 3 respectively. Record the IDs and explain which documents are excluded.

**Expected result:** understand the impact on recall and precision.

### Exercise 4 — Compare negative integers and percentages

Create a Bool with 5 `should` clauses. Compare `75%`, `-25%`, `-1`, and `-2`. Calculate the required matching branches before running.

**Expected result:** explain differences caused by rounding rules and "allowed unmatched" semantics.

### Exercise 5 — Conditional expressions at boundaries

Use `2<-25% 9<-3` with 2, 3, 9, and 10 `should` clauses. Record the minimum number of clauses required to match in each case.

**Expected result:** understand how the expression switches policies as clause count grows.

### Exercise 6 — Bool MSM vs. Match MSM

Create a Bool with three `should` clauses, one of which is a multi-word `match` query. Set `minimum_should_match` on both the Bool and the Match. Vary each threshold and note the difference.

**Expected result:** distinguish counting clauses from counting post-analysis terms.

### Exercise 7 — Explain and Profile

Run `_explain` for a non-matching document and a matching document; use the Profile API to observe branches. Identify whether `filter`, the `must` group, or the `should` threshold caused the result.

**Expected result:** evidence-based diagnosis rather than randomly tweaking thresholds.

### Exercise 8 — Write a query builder

In Java or Spring Data Elasticsearch, build a query with tenant/status filters, a child Bool searching `title`/`description`/`tags` with MSM=1, and `should` boosts for `featured`/`brand`. Add a test for a document that does not match the text.

**Expected result:** ensure documents failing the text group cannot slip through solely via boost branches.

## 19. Self-check questions

1. How do the four clauses of a Bool query differ?
2. When does `should` require at least one branch by default?
3. Why can a Bool with `filter` and `should` return documents that match none of the `should` clauses?
4. Which components does `minimum_should_match` on a Bool count?
5. Does a child Bool inherit thresholds from its parent Bool?
6. Why should a mandatory OR text group be nested in a child Bool placed inside `must`?
7. What does `minimum_should_match: 0` mean when a Bool only has `should`?
8. How do positive integers and negative integers differ?
9. How do `75%` and `-25%` differ in the 5-clause case?
10. How is the expression `2<-25% 9<-3` interpreted?
11. What does `minimum_should_match` on a Match query count?
12. Can Bool MSM and Match MSM be used in the same query?
13. How do `must` and `filter` differ regarding scoring?
14. Can `should` act as both an OR condition and a boost signal?
15. Why shouldn't tenant/authorization conditions be placed in `should`?
16. Does a `should` clause containing a child Bool count as multiple clauses in the parent Bool?
17. When do you need to add a nested Bool query?
18. What two different questions do the Explain API and Validate API answer?
19. Why can a high `minimum_should_match` increase precision while reducing recall?
20. When a query returns zero hits, what should you inspect before relaxing the threshold?

## 20. Key takeaways

A Bool query is a logical tree, not a flat list of conditions. `must` and `filter` require documents to match; `must` can contribute to the score while `filter` does not. `must_not` excludes documents. `should` can act as a mandatory OR condition or a ranking signal depending on sibling clauses and `minimum_should_match`.

The most important rule: **each Bool query has its own `should` scope and threshold**. If a Bool has `should` without `must`/`filter`, at least one `should` is required by default; if `must`/`filter` is present, `should` is optional by default. When a group of search branches must match at least one, nest them in a child Bool inside `must` and set the threshold on that child Bool itself. Clearly distinguish Bool MSM from Match MSM, then verify queries using sample data, Explain/Profile, and business tests before integrating into Java/Spring Data Elasticsearch.
