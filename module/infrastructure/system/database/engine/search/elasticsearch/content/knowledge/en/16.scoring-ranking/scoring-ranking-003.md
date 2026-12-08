# Function Score with Weights, `field_value_factor`, and Decay

## 1. Context and Objectives

A full-text query can find the right products, yet the result ordering may not reflect business goals or user needs. Two products matching the phrase “coffee grinder” may differ in popularity, update time, price, rating, or fit with a priority category. Elasticsearch computes a relevance score from the query, but ranking often needs additional structured signals.

`function_score` allows modifying a document's score using one or more scoring functions. Three common groups in this lesson:

- **`weight`:** adds a fixed weight for documents matching a filter condition.
- **`field_value_factor`:** turns a numeric document value such as popularity, rating, or sales count into a score signal.
- **Decay functions:** lower scores based on distance from a reference point, such as time since publication, geographic distance, or deviation from a target price.

These functions supplement the query with signals. They do not inherently understand “good product,” “newest,” or “near the user”; the designer must define the business meaning, value scale, and score combination logic.

This lesson belongs to the **Scoring and Ranking** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing, full-text search, and document analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search—alongside shards, query optimization, security, backup, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Explain the role of `function_score` in the ranking process.
2. Distinguish fixed weights, numeric signals, and distance-based decay functions.
3. Use `field_value_factor` with `factor`, `modifier`, and `missing` properly.
4. Choose `gauss`, `exp`, or `linear` for date, numeric, or geo decay.
5. Distinguish `score_mode` and `boost_mode` when multiple functions are present.
6. Design mappings, REST queries, and inspect scores with `_explain`.
7. Evaluate ranking changes using representative query sets, relevance metrics, and latency.

> **Scope:** Examples use Elasticsearch Query DSL and Kibana Dev Tools Console. Specific scores depend on queries, data, shards, and version. Boost/decay numbers in this lesson are starting points for experimentation, not a universal ranking formula for every application.

## 2. Relevance Score and Function Score

### 2.1. Query Score Is the Baseline Signal

A full-text query such as:

~~~http
GET /products/_search
{
  "query": {
    "match": {
      "title": "máy xay cà phê"
    }
  }
}
~~~

can return each hit with a `_score`. This score represents how well a document matches the query according to the scoring algorithm and field/index configuration. It is typically influenced by term frequency, inverse document frequency, field length, and query factors.

`_score` is not a probability, percentage, or absolute rank that can be compared arbitrarily across different queries. A document scoring 8.2 in query A is not necessarily better than a document scoring 5.4 in query B.

### 2.2. When Is Function Score Needed?

Suppose the query “coffee grinder” matches three products:

| Product | Query Relevance | Popularity | Updated Date |
|---|---:|---:|---|
| P-101 | High | 120 | Yesterday |
| P-102 | Very High | 8 | 90 days ago |
| P-103 | Medium | 900 | 5 days ago |

Relying solely on full-text relevance, P-102 might rank first despite low interest and an old update date. Sorting purely by popularity descending, P-103 might rank first even if its content only partially matches. Function Score allows combining multiple signals while keeping query relevance as the foundation.

Signals can include:

- **Editorial/business rules:** prioritizing a specific brand or category.
- **Popularity:** normalized views, purchases, or interactions.
- **Freshness:** prioritizing newer content while decaying gradually over time.
- **Distance:** prioritizing stores near the user's location.
- **Price preference:** prioritizing prices close to a budget/reference price.

Include only signals that are meaningful for the search goal. Authorization rules, hidden statuses, and tenant constraints should be mandatory backend filters, not “score penalties” used to hide results.

### 2.3. General Structure of `function_score`

~~~json
{
  "query": {
    "match": {
      "title": "máy xay cà phê"
    }
  },
  "functions": [
    {
      "filter": {
        "term": {
          "category": "coffee-grinder"
        }
      },
      "weight": 2
    },
    {
      "field_value_factor": {
        "field": "popularity",
        "factor": 1,
        "modifier": "log1p",
        "missing": 0
      }
    },
    {
      "gauss": {
        "updated_at": {
          "origin": "2026-11-29T00:00:00Z",
          "scale": "30d",
          "offset": "0d",
          "decay": 0.5
        }
      }
    }
  ],
  "score_mode": "sum",
  "boost_mode": "sum"
}
~~~

This structure has two layers:

1. `query` selects candidate documents and produces the initial query score.
2. `functions` computes additional scores for documents; `score_mode` combines the functions, while `boost_mode` combines that result with the query score.

The example uses a fixed date so lab results are repeatable. In real applications, a time-based decay `origin` can use `now` if the reference point should track query time.

### 2.4. Function Score Does Not Replace Queries/Filters

`function_score` only scores documents selected by the inner query. If the `match` query does not select a document, a high popularity function will not make it appear.

Example restricting to active results:

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "máy xay cà phê"
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

This is where mandatory conditions belong. Function Score should be used to **rank within the eligible candidate set**. Do not rely on low scores to enforce access control or hide data.

## 3. `weight`: Fixed Weight Based on Condition

### 3.1. One Filter, One Weight

`weight` produces a fixed score value for documents matching a filter:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "máy xay cà phê"
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 3
        }
      ],
      "boost_mode": "sum"
    }
  }
}
~~~

Documents in category `coffee-grinder` receive an extra weight of 3 under the default function combination in this configuration. Documents not matching the filter do not receive that function.

The filter inside each function only determines whether the function applies; it does not produce a relevance score like a scoring query clause. This provides a clear way to express rules such as “prioritize official product lines” or “prioritize editorial picks.”

### 3.2. Distinguishing Query Boost from Function Weight

| Mechanism | Scope | Purpose |
|---|---|---|
| `boost` on a query clause | Adjusts the contribution of a query branch | Prioritizes matches by content/field |
| `weight` in a function | Multiplies the function's score; if standalone, `weight` itself is the score | Rule-based prioritization or scaling a signal's strength |
| `field_value_factor` | Computed from each document's numeric value | Reflects popularity, rating, sales count |
| Decay | Computed from distance to `origin` | Freshness, distance, or closeness to a target |

Do not arbitrarily add `weight` to a query just to “push a group to the top.” Determine the score magnitude relative to actual query scores, then inspect rankings across many queries.

### 3.3. Multiple Weight Rules

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "cà phê"
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "brand_tier": "premium"
            }
          },
          "weight": 2
        },
        {
          "filter": {
            "term": {
              "is_featured": true
            }
          },
          "weight": 4
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum"
    }
  }
}
~~~

With `score_mode: sum`, function scores are combined by addition. A document that is both `premium` and `featured` can receive both weights. With `max`, only the highest-scoring function contributes; `first` uses the first matching function in order; `avg` and `multiply` have their own semantics. If a function has both `weight` and a scoring function, `weight` multiplies the score produced by that function. When `score_mode=avg`, Elasticsearch computes a weighted average if functions have weights.

When multiple rules exist, the order of `functions` matters for `first`; for other modes, understand how non-applicable functions are handled and how results combine. Do not arrange rules randomly if policy depends on order.

### 3.4. When to Use `weight`?

- Editorial tags such as featured, sponsored, or premium.
- Prioritization rules by category/content type.
- A group of documents needing a fixed boost under a product-approved policy.
- A/B testing a weight without transforming a numeric field.

Fixed weights can overwhelm relevance if set too high. For sponsored or commercially boosted content, comply with product transparency/labeling rules and do not turn boosting into a mechanism for surfacing irrelevant results.

## 4. `field_value_factor`: Computing Score from a Numeric Field

### 4.1. Idea and Conceptual Formula

`field_value_factor` reads a numeric value from a document, multiplies it by `factor`, and applies `modifier`:

\[
v = field\_value \times factor
\]

\[
function\_score = modifier(v)
\]

The function value is then combined with other functions via `score_mode` and with the query score via `boost_mode`.

Example:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "máy xay cà phê"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "factor": 1,
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum"
    }
  }
}
~~~

With large popularity values, `log1p` compresses differences so a product with millions of views cannot easily dominate every other signal. This is why `field_value_factor` is usually better than using raw popularity directly.

### 4.2. `factor` and `modifier`

`factor` multiplies the field value before applying the modifier. Common modifiers:

| Modifier | Conceptual Meaning | Notes |
|---|---|---|
| `none` | Keeps the factor-multiplied value | Large values can dominate |
| `log` | Base-10 logarithm | Input must fit domain; non-positive values cause issues |
| `log1p` | Base-10 logarithm of 1 + value | Suitable for non-negative numbers, compresses magnitude |
| `log2p` | Base-10 logarithm of 2 + value | Shifts values in the low range |
| `ln` | Natural logarithm | Requires positive input |
| `ln1p` | Natural log of 1 + value | Suitable for non-negative numbers |
| `ln2p` | Natural log of 2 + value | Transforms the low range |
| `square` | Square | Amplifies large differences |
| `sqrt` | Square root | Compresses differences |
| `reciprocal` | Reciprocal | Must avoid division by zero |

Logarithms can produce negative or invalid values if data falls outside the valid domain. Elasticsearch scores must be non-negative; check your data before picking a modifier. For non-negative popularity/counts, `log1p` is usually an easy-to-control starting point.

### 4.3. `missing` Handles Documents Lacking the Field

If a document does not have the `popularity` field, `missing` specifies the fallback value used when evaluating the function:

~~~json
{
  "field_value_factor": {
    "field": "popularity",
    "factor": 1,
    "modifier": "log1p",
    "missing": 0
  }
}
~~~

Here a document missing `popularity` is evaluated as 0 before applying the modifier. That does not exclude the document from results; it only affects the function score.

Choose `missing` based on business meaning:

- Missing popularity can be treated as 0 interactions.
- Missing rating does not necessarily mean a 0-star rating; you might skip the rating function or use a neutral value.
- Missing stock quantity should not automatically be treated as in stock.
- Missing publication date requires a specific freshness policy.

Do not use the same `missing` value for every field just so the query runs without errors.

### 4.4. Data Types and Doc Values

The field should have an appropriate numeric type such as `integer`, `long`, `float`, `double`, or another supported numeric type; doc values are generally needed for efficient value access. Do not use an analyzed `text` field in `field_value_factor`.

For multi-valued fields, `field_value_factor` uses only one value according to API semantics (not summing/aggregating the whole array). If the business requires max/avg/sum over an array, create a dedicated aggregate field in the pipeline or use another suitable scoring approach.

Normalize numeric fields at ingestion time:

- `popularity_30d` can represent 30-day interactions rather than all-time totals.
- `rating_avg` should have a well-defined range, e.g., 0–5.
- `sales_count` should be a non-negative integer.
- `price_vnd` must use a consistent currency unit.

Do not mix views, purchases, and ratings into a single field without a meaningful conversion rule.

### 4.5. Avoiding Single-Field Score Dominance

Raw values can span orders of magnitude. For example, popularity of 1,000,000 versus 100 differs by 10,000x; query scores typically do not scale proportionally. Use log/sqrt or pipeline normalization to bound the impact.

Example comparing popularity values after natural-log `ln(1 + popularity)`:

| Popularity | `ln(1 + popularity)` |
|---:|---:|
| 0 | 0 |
| 10 | 2.40 |
| 100 | 4.62 |
| 1,000 | 6.91 |
| 100,000 | 11.51 |

The table illustrates the compression effect of natural log; Elasticsearch's `log1p` modifier uses base-10 log. Both transforms have a similar shape, though their numeric values differ. When tuning `factor`/boost, calculate using the exact formula of the configured modifier.


## 5. Decay Functions: Decreasing Score by Distance

### 5.1. General Idea

A decay function assigns the highest score to values near `origin` and decreases gradually as values move away from that point. There are three types:

- **`gauss`:** bell-shaped curve; decays relatively smoothly near origin.
- **`exp`:** exponential decay; drops quickly with relative distance.
- **`linear`:** linear decline down to a floor, suitable when a simple, easily explained rule is desired.

These types work with date, numeric, or geo-point fields depending on data type. Examples:

- `updated_at` near today → newer content is prioritized.
- `location` near store coordinates → closer stores are prioritized.
- `price_vnd` near a reference price → products closer to budget are prioritized.

Decay is only a ranking signal. If an out-of-budget product must not appear, filter by price; do not expect a low decay score to exclude it.

### 5.2. Four Parameters: `origin`, `scale`, `offset`, `decay`

Example:

~~~json
{
  "gauss": {
    "updated_at": {
      "origin": "2026-11-29T00:00:00Z",
      "scale": "30d",
      "offset": "2d",
      "decay": 0.5
    }
  }
}
~~~

| Parameter | Meaning |
|---|---|
| `origin` | Reference value considered the best position, typically receiving score 1 |
| `scale` | Distance from `origin` plus `offset` at which the score equals `decay`; shapes decay speed |
| `offset` | Region around `origin` where decay has not yet begun |
| `decay` | Target score at distance `scale`, typically between 0 and 1 |

For date fields, `scale` and `offset` accept units like `10d`, `2h`; if `origin` is omitted, date decay defaults to `now`. For numeric and geo fields, `origin` must be provided. Numeric fields use numeric distances; geo fields use distance units like `2km`. `scale` is required; if `decay` is omitted, it defaults to 0.5 at distance `scale`.

If `offset=2d`, values within two days of `origin` are not penalized. `scale` controls the width of the decay region. Do not pick `decay`/`scale` purely by intuition; translate them into concrete product behavior.

### 5.3. `gauss`: Smooth Decay Around a Reference Point

Example prioritizing recently updated content:

~~~http
GET /articles/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "hướng dẫn Elasticsearch"
        }
      },
      "gauss": {
        "updated_at": {
          "origin": "2026-11-29T00:00:00Z",
          "scale": "30d",
          "offset": "2d",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

Recently updated documents receive a decay score close to 1; older documents decrease gradually. With `gauss`, the score follows a bell curve, changing smoothly near origin and tapering off with a long tail.

If the field is a publication date and `origin` is today, future-dated documents also sit at a distance from origin; decide whether future dates are allowed. If not, add an appropriate filter or validation.

### 5.4. `exp`: Exponential Decay

~~~json
{
  "exp": {
    "updated_at": {
      "origin": "2026-11-29T00:00:00Z",
      "scale": "14d",
      "offset": "0d",
      "decay": 0.5
    }
  }
}
~~~

`exp` fits when you want the signal to decay exponentially with distance from `origin`. As distance grows, the score contribution drops off rapidly in proportion. Use it when freshness or proximity should fall off more sharply with distance.

### 5.5. `linear`: Linear Decay

~~~json
{
  "linear": {
    "updated_at": {
      "origin": "2026-11-29T00:00:00Z",
      "scale": "30d",
      "offset": "3d",
      "decay": 0.2
    }
  }
}
~~~

`linear` decreases along a straight line within the decay region. It is easy to explain when a product wants freshness to drop steadily over time. Beyond the decay region, the score can hit 0; pick a sufficiently large `scale` and check combination logic so zero scores do not accidentally eliminate results.

### 5.6. Numeric Decay: Price Near a Reference Point

Suppose a user enters a budget of 1,000,000 VND. You can apply decay on `price_vnd`:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "máy xay cà phê"
        }
      },
      "gauss": {
        "price_vnd": {
          "origin": 1000000,
          "scale": 300000,
          "offset": 50000,
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

Prices closer to the reference level receive higher scores; prices much lower or higher decrease with distance. However, this means **close to budget**, not cheapest or best value. If the requirement is “price not exceeding 1 million,” apply a `range` filter first and then decay within the valid set.

### 5.7. Geographic Decay

If `location` is a `geo_point` field:

~~~http
GET /stores/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "cửa hàng cà phê"
        }
      },
      "gauss": {
        "location": {
          "origin": "10.7769,106.7009",
          "scale": "5km",
          "offset": "500m",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

`origin` is the reference coordinates, and `scale` and `offset` use distance units. Coordinates in the example only illustrate syntax. Applications must obtain valid user locations with proper permissions and consent; never treat example coordinates as real locations.

### 5.8. Multi-Valued Fields and `multi_value_mode`

A document may have multiple dates, prices, or coordinates. Decay functions need a rule to select a **distance** from multiple values before computing the score. `multi_value_mode` supports:

- `min`: takes the smallest distance.
- `max`: takes the largest distance.
- `avg`: takes the average of distances.
- `sum`: sums the distances.

The default mode is `min`, choosing the value closest to `origin`. Since decay decreases as distance increases, this usually yields the highest score among the document's values. With multiple store locations, this fits when only one nearby branch is needed; with multi-date histories, choose `min`/`max`/`avg`/`sum` by business meaning. If a document lacks the decay field, the function returns 1; check this if missing timestamps or locations require different handling.

### 5.9. Which Decay Type Should You Choose?

| Need | Starting Choice | Reason |
|---|---|---|
| Smooth freshness decay | `gauss` | Smooth curve around `origin` |
| Exponential proximity/freshness drop | `exp` | Proportional drop with distance |
| Simple decay rule | `linear` | Easy to explain by distance |
| Price near budget | `gauss` or `linear` | Prioritizes closeness to target, not necessarily cheapest |
| Stores near location | `gauss` | Score decreases with geographic distance |

There is no single best decay function for all cases. Express the requirement in business terms first, then choose the curve shape and test sample points.

## 6. Combining Multiple Functions: `score_mode` and `boost_mode`

### 6.1. Two Distinct Combination Layers

This is the most common source of confusion in `function_score`:

- **`score_mode`** combines the scores returned by the functions in the `functions` array.
- **`boost_mode`** combines the aggregated function score with the initial query score (`_score`).

Suppose there are three functions:

- A weight for a priority category.
- A `field_value_factor` for popularity.
- A `gauss` decay for freshness.

`score_mode` decides how to merge these three signals into one function score. `boost_mode` decides how that function score affects the query score.

### 6.2. `score_mode` Values

| Mode | How Functions Combine |
|---|---|
| `multiply` | Multiplies function scores |
| `sum` | Sums function scores |
| `avg` | Takes the average |
| `first` | Uses the first function whose filter matches |
| `max` | Takes the largest function score |
| `min` | Takes the smallest function score |

The default `score_mode` is `multiply`. When `weight` is set, the function's score is multiplied by `weight` before functions are combined; in `avg` mode, the calculation is a weighted average.

Example with two functions having weights 2 and 4:

- `sum` → total contribution 6.
- `max` → contribution 4.
- `avg` → average 3.
- `multiply` → product 8.
- `first` → uses the weight of the first matching function in array order.

When functions have filters, only matching functions enter the combination; test the case where no function applies. Do not assume `first` provides an implicit priority order unless rules are intentionally ordered.

### 6.3. `boost_mode` Values

| Mode | Combining Query Score and Function Score |
|---|---|
| `multiply` | Multiplies query score by function score (default) |
| `sum` | Adds the two scores |
| `avg` | Takes the average |
| `max` | Picks the larger score |
| `min` | Picks the smaller score |
| `replace` | Uses function score instead of query score |

The default `boost_mode` is `multiply`.

Example with query score 4 and function score 3:

| `boost_mode` | Final Score |
|---|---:|
| `multiply` | 12 |
| `sum` | 7 |
| `avg` | 3.5 |
| `max` | 4 |
| `min` | 3 |
| `replace` | 3 |

Numbers only illustrate the combination operations. With `replace`, the query relevance signal no longer affects the final score; be very careful if the function score does not reflect content matching.

### 6.4. `max_boost` and `min_score`

- `max_boost` caps the combined score from functions before combining with the query score.
- `min_score` excludes documents whose final score falls below the configured threshold.

Example:

~~~json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "coffee grinder"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum",
      "max_boost": 5,
      "min_score": 1.5
    }
  }
}
~~~

`max_boost` helps limit the influence of the function score. `min_score` may force Elasticsearch to score many documents before discarding low hits, incurring cost; do not use it in place of a filter when the condition can be expressed in Query DSL.

### 6.5. Controlled Combination Pattern

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 2
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "updated_at": {
              "origin": "2026-11-29T00:00:00Z",
              "scale": "30d",
              "offset": "0d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 20
    }
  }
}
~~~

This pattern preserves match relevance, keeps only active products, and adds category priority, compressed popularity, and freshness. No fixed score value guarantees P-101 always ranks first; outcomes depend on content, query score, field values, and date distances.


## 7. REST API Lab: Building Product Catalog Ranking

This lab uses a new index `products_function_score_demo`. Run on a practice cluster with permissions to create indices, write, and search. If the name already exists, choose another name; do not delete indices holding real data.

### 7.1. Step 1 — Create the Mapping

~~~http
PUT /products_function_score_demo
{
  "mappings": {
    "properties": {
      "product_id": { "type": "keyword" },
      "title": { "type": "text" },
      "category": { "type": "keyword" },
      "is_active": { "type": "boolean" },
      "popularity": { "type": "long" },
      "updated_at": { "type": "date" },
      "price_vnd": { "type": "long" }
    }
  }
}
~~~

`popularity` and `price_vnd` are numeric fields; `updated_at` is a date; `category` is a `keyword` for filtering. The lab uses simple data to clearly show the effect of each function.

### 7.2. Step 2 — Index Sample Documents

~~~http
POST /products_function_score_demo/_bulk?refresh=wait_for
{ "index": { "_id": "P-101" } }
{ "product_id": "P-101", "title": "Coffee grinder mini", "category": "coffee-grinder", "is_active": true, "popularity": 120, "updated_at": "2026-11-28T00:00:00Z", "price_vnd": 950000 }
{ "index": { "_id": "P-102" } }
{ "product_id": "P-102", "title": "Coffee grinder pro", "category": "coffee-grinder", "is_active": true, "popularity": 800, "updated_at": "2026-09-01T00:00:00Z", "price_vnd": 1750000 }
{ "index": { "_id": "P-103" } }
{ "product_id": "P-103", "title": "Coffee beans roasted", "category": "coffee-beans", "is_active": true, "popularity": 5000, "updated_at": "2026-11-27T00:00:00Z", "price_vnd": 180000 }
{ "index": { "_id": "P-104" } }
{ "product_id": "P-104", "title": "Coffee grinder compact", "category": "coffee-grinder", "is_active": true, "updated_at": "2026-11-15T00:00:00Z", "price_vnd": 720000 }
{ "index": { "_id": "P-105" } }
{ "product_id": "P-105", "title": "Coffee grinder industrial", "category": "coffee-grinder", "is_active": false, "popularity": 12000, "updated_at": "2026-11-29T00:00:00Z", "price_vnd": 8500000 }
{ "index": { "_id": "P-106" } }
{ "product_id": "P-106", "title": "Coffee grinder accessories", "category": "coffee-accessory", "is_active": true, "popularity": 300, "updated_at": "2026-11-26T00:00:00Z", "price_vnd": 250000 }
~~~

P-104 intentionally omits `popularity` to test `missing`. P-105 has high popularity but `is_active=false` to demonstrate that filters exclude documents before display ranking.

### 7.3. Step 3 — Run Full-Text Relevance Baseline

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "category", "popularity"],
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": {
              "query": "coffee grinder",
              "operator": "and"
            }
          }
        }
      ],
      "filter": [
        { "term": { "is_active": true } }
      ]
    }
  }
}
~~~

Save the hit order and `_score`. `operator: and` requires all query terms to match; P-103 only has “coffee beans” so it is not in the candidate set. P-105 is filtered out as inactive. The baseline helps compare before and after adding functions.

### 7.4. Step 4 — Boost Category Using `weight`

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "category"],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 2
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum"
    }
  }
}
~~~

P-106 has both terms to match, but belongs to `coffee-accessory`, so it does not receive weight 2. The `coffee-grinder` products receive the extra weight; the candidate set remains unchanged.

### 7.5. Step 5 — Score by Popularity

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "popularity"],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "factor": 1,
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum"
    }
  }
}
~~~

P-102 has popularity 800, so it receives a higher signal than P-101 with 120. P-104 lacks the field and uses `missing: 0`. Final scores also depend on the query score; do not assert an absolute order without checking the response.

### 7.6. Step 6 — Add Freshness Decay

~~~http
GET /products_function_score_demo/_search
{
  "_source": ["product_id", "title", "updated_at"],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "gauss": {
        "updated_at": {
          "origin": "2026-11-29T00:00:00Z",
          "scale": "30d",
          "offset": "0d",
          "decay": 0.5
        }
      },
      "boost_mode": "multiply"
    }
  }
}
~~~

P-101, updated one day earlier, gets a high freshness score; P-102, updated in early September, drops considerably. P-104 sits in between. Decay does not modify date values stored in documents; it only affects query-time scoring.

### 7.7. Step 7 — Compare `gauss`, `exp`, and `linear`

Try replacing the `gauss` key with `exp` or `linear` in the Step 6 query while keeping `origin`, `scale`, `offset`, and `decay` constant. Compare `_score` and hit ordering. Do not change multiple parameters at once if you want to isolate which change caused the difference.

### 7.8. Step 8 — Combine Three Signals

~~~http
GET /products_function_score_demo/_search
{
  "_source": [
    "product_id",
    "title",
    "category",
    "popularity",
    "updated_at"
  ],
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": {
                  "query": "coffee grinder",
                  "operator": "and"
                }
              }
            }
          ],
          "filter": [
            { "term": { "is_active": true } }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "category": "coffee-grinder"
            }
          },
          "weight": 2
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "updated_at": {
              "origin": "2026-11-29T00:00:00Z",
              "scale": "30d",
              "offset": "0d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 20
    }
  }
}
~~~

Observe how P-101, P-102, and P-104 change scores. Popularity may lift P-102 despite lower freshness; P-101 benefits from freshness; P-104 receives the default popularity of 0 while retaining query relevance and decay. This is a trade-off to measure, with no automatically “correct” ordering.

### 7.9. Step 9 — Explain a Document's Score

~~~http
GET /products_function_score_demo/_explain/P-102
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": {
            "query": "coffee grinder",
            "operator": "and"
          }
        }
      },
      "functions": [
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "updated_at": {
              "origin": "2026-11-29T00:00:00Z",
              "scale": "30d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum"
    }
  }
}
~~~

`_explain` shows whether the document matched the query and how each component contributed to the score. It is very helpful for debugging a specific document, though costly; do not enable detailed explanations for all production requests just to inspect scores.

### 7.10. Step 10 — Controlled Parameter Experiments

Create variants:

- Change `popularity` modifier from `log1p` to `sqrt`.
- Change `factor` from 1 to 0.1.
- Change freshness `scale` from 30 days to 7 days.
- Change `offset` from 0 to 3 days.
- Change `score_mode` from `sum` to `max`.
- Change `boost_mode` from `sum` to `multiply`.

Change only one parameter per run, saving the query and results. Then compare hit order, score gaps, and which queries saw ranking shifts.


## 8. Design Principles for Controllable Scoring

### 8.1. Keep Mandatory Conditions in Filters

Distinguish three kinds of logic:

- **Eligibility:** Is the document allowed to appear? Use `bool.filter`.
- **Content relevance:** How well does the document match the query? Use full-text queries and query boosts.
- **Priority signals:** Among eligible documents, which should rank higher? Use Function Score.

For example, an out-of-stock product might remain a candidate if the product supports pre-orders; a policy-hidden product must be excluded by a filter. Never use negative weights or low decay scores to simulate access control.

### 8.2. Normalize Score Scales Before Combining

Query score, popularity, rating, and decay typically span different ranges:

- Query score varies with content and term rarity.
- Popularity can range from 0 to millions.
- Rating is usually only 0 to 5.
- Decay score typically falls in the 0 to 1 range.

Adding raw popularity directly to the query score lets popularity dominate. Multiplying a 0–5 rating with the query score can zero out or penalize unrated documents unintentionally.

A practical workflow:

1. Identify each field's data range and units.
2. Handle missing, zero, negative, and outlier values.
3. Choose a modifier or normalize during ingestion.
4. Set initial `weight`/`factor` values.
5. Check the score breakdown with `_explain`.
6. Measure relevance across multiple queries before further tuning.

There is no rule requiring every signal to be normalized to 0–1, but scales must be understood and comparable.

### 8.3. Popularity Can Create a Feedback Loop

If already popular products receive high boosts, they appear more often; appearing more often earns them more clicks/purchases, leading to even higher boosts. Newer products get little chance for discovery even if they are a better match.

Ways to mitigate this risk:

- Use windowed popularity such as `popularity_7d` or `popularity_30d`.
- Use log/sqrt to compress differences.
- Decay older interaction data where appropriate.
- Cap contributions via `factor`/`max_boost`.
- Evaluate cohorts of new, low-interaction products and rare queries.
- Separate impressions, clicks, and conversions instead of treating all interactions equally.

Popularity is a biased behavioral signal, not ground truth of quality.

### 8.4. Design Freshness by Content Type

Freshness means different things across domains:

- News: new content is usually critical; decay can be fairly steep.
- Technical docs: newer versions may matter, yet older docs remain valuable.
- Products: stock/price update timestamps are not necessarily content publication dates.
- Immutable records: do not boost freshness merely because a timestamp field is recent.

Choose the right timestamp. If every sync refreshes `updated_at` even when content has not changed, freshness reflects pipeline activity rather than real user value. You may need separate `published_at`, `content_changed_at`, or `last_stock_update` fields.

### 8.5. Price Near Budget Does Not Mean Lowest Price

Price decay scores highest around `origin`, meaning prices both below and above the target drop as they move away. If users want:

- “Price at most 1 million” → use a `range` filter.
- “Cheapest” → sort by price ascending or use a matching scoring goal.
- “Near 1 million budget” → decay around `origin` 1 million.
- “Good value” → requires a validated model combining price, quality, warranty, and other signals.

Do not use a decay function to approximate a different business requirement.

### 8.6. When Using Multi-Valued Fields

For multi-valued fields, `multi_value_mode` chooses a distance before the decay function computes the score. For example, a document with multiple store locations and price points:

- `min` selects the smallest distance, typically yielding the largest decay score.
- `max` selects the largest distance, typically yielding the smallest decay score.
- `avg` computes the score from the average distance.
- `sum` sums distances before computing decay.

For “at least one branch near the user,” `min` usually makes more sense than `avg` because it picks the shortest distance before decaying. Build a small lab with two coordinates to verify.

### 8.7. Impact of Sorting on Relevance

If a search request specifies `sort` on a field like price, Elasticsearch orders by that sort; `_score` is no longer the primary criterion unless you include `_score` in `sort`. Function Score still runs if requested, yet may not control display order as expected.

Example sorting by price first, then `_score` as tie-breaker:

~~~http
GET /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "coffee grinder"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "missing": 0
      }
    }
  },
  "sort": [
    { "price_vnd": "asc" },
    { "_score": "desc" }
  ]
}
~~~

If sorting by a field while still needing scores computed, `track_scores` may be required depending on response needs. Establish sort priority before fine-tuning boosts.

## 9. Testing and Evaluating Ranking Quality

### 9.1. Use a Labeled Query Set

Prepare a query set reflecting real needs and evaluate result relevance. Each query should include:

- Query text.
- List of relevant documents and relevance grades (if using graded relevance).
- Filters users commonly apply.
- Language variants, accented/unaccented text, short/long queries.
- New documents, low-popularity items, missing fields, or multi-valued cases.

Example:

| Query | Expectation |
|---|---|
| `coffee grinder` | Matching coffee grinders rank first |
| `coffee beans` | Coffee beans prioritized over accessories |
| `espresso grinder` | Content match first, popularity as secondary signal |
| `new grinder model` | Freshness can boost priority without burying strong matches |
| `budget 1 million grinder` | Price filter and decay around budget have clear semantics |

Do not test only the single query you used to build the example. A configuration can improve one query while degrading many others.

### 9.2. Measure Appropriate Metrics

- **Precision@k:** how many relevant results are in the top-k.
- **Recall@k:** how many known relevant documents are retrieved in the top-k.
- **MRR:** rank of the first relevant result.
- **NDCG@k:** suitable when multi-level relevance labels exist and rank order matters.
- **Zero-result rate:** share of queries returning no hits.
- **Latency p50/p95/p99:** ensures scoring does not slow down search excessively.

CTR or conversion can be useful online signals, but they are influenced by display position, UI, and popularity bias. Never treat high clicks as automatic proof of good relevance.

### 9.3. Comparing Baseline and Function Score

A workflow:

1. Save baseline queries and result sets prior to changes.
2. Run `weight`, `field_value_factor`, and decay variants individually.
3. Run the combined configuration.
4. Compute offline metrics over the same query set.
5. Inspect improved queries and regressed queries.
6. Benchmark latency and resources with near-production data.
7. Release only when overall gains and trade-offs are acceptable.

You can use `_explain` on representative documents to see why scores changed. Do not rely on a single score value or one hit ordering to declare a model superior.

### 9.4. Distinguishing Relevance from Business KPIs

Ranking might increase CTR while hurting diversity, pushing popular items and hiding new products. No single metric captures all goals. Track:

- Proportion of relevant results in top-k.
- Brand/category diversity.
- Exposure for new products.
- Click, add-to-cart, or conversion rates by query cohort.
- Rate of hidden/out-of-stock items slipping into top hits.
- p95/p99 search latency.

If boosting sponsored or commercial content, check product/legal requirements for result labeling and explanations.

## 10. Common Errors and Fixes

### 10.1. Popularity Overwhelms Query Relevance

**Symptom:** weakly relevant documents with huge view counts outrank exact matches.

**Cause:** raw field values are too large or `factor`/boost is too high.

**Fix:** use `log1p`/`sqrt`, lower `factor`, cap with `max_boost`, and evaluate across many queries.

### 10.2. Documents Missing a Field Disappear or Score Anomalously

**Cause:** `missing` not declared, unsuitable `missing` value chosen, or unexpected null/negative/zero data in the field.

**Fix:** verify mapping and source data; choose a fallback matching business semantics; test missing/zero/negative cases separately.

### 10.3. Log Modifier Produces Errors

**Cause:** input value falls outside valid log domain after multiplying by `factor`.

**Fix:** inspect min/max and null/negative values, pick an appropriate modifier like `log1p`, or normalize at ingestion. Do not silently coerce negative values to 0 if negatives carry meaning.

### 10.4. Freshness Prioritizes the Wrong Timestamp

**Symptom:** recently synced documents always rank first even when content has not changed.

**Cause:** using technical `updated_at` instead of actual content modification/publication time.

**Fix:** separate business timestamps, verify ingestion pipelines, and tune `origin`/`scale`/`offset`.

### 10.5. Wrong `score_mode` or `boost_mode`

**Symptom:** a function alters scores unpredictably.

**Cause:** confusing `score_mode` (combining functions) with `boost_mode` (combining function result and query score).

**Fix:** test each function individually, calculate small numerical examples, and use `_explain` to confirm the score breakdown.

### 10.6. Using Decay to Implement Filtering

**Symptom:** out-of-range documents still appear at the bottom of the list.

**Cause:** decay only lowers scores; it does not guarantee exclusion.

**Fix:** use `bool.filter`/`range`/geo filters for mandatory constraints; reserve decay for ranking within eligible items.

### 10.7. Adding Function Score Leaves Ordering Unchanged

**Possible causes:** function filter did not match; field missing; function score equals 0/1; `score_mode` or `boost_mode` creates no differentiation; or the request sorts by another field.

**Fix:** check filters, field values, sort clauses, query scores, and `_explain`.

### 10.8. Using `min_score` Instead of Filters

**Symptom:** high CPU usage just to exclude out-of-stock or wrong-tenant items.

**Cause:** `min_score` forces scoring before filtering results out.

**Fix:** move structured conditions into filters; keep `min_score` only for genuine relevance thresholds.


## 11. Self-Check Exercises

### Exercise 1 — Distinguishing Two Score Mode Layers

A query has a query score of 4 and two function scores of 2 and 5.

1. With `score_mode=sum`, what is the combined function score?
2. With `boost_mode=multiply`, what is the final score?
3. What happens if `boost_mode=replace` is used?

**Answer:** (1) 7; (2) 4 × 7 = 28; (3) the final score uses the function score of 7 and drops the query score from the final combination.

### Exercise 2 — Choosing a Modifier for Popularity

A `view_count` field ranges from 0 to several million, and you do not want high-view documents to overwhelm relevance.

**Suggested answer:** Start with `log1p` or `sqrt`, pick an appropriate `factor`, check missing/negative handling, and evaluate on a labeled query set. Raw values or `square` usually widen disparities.

### Exercise 3 — Document Missing Popularity

Document P-101 lacks `popularity`. The query uses `field_value_factor`.

**Question:** Does `missing: 0` exclude P-101 from results?

**Answer:** No. It uses 0 to compute the function score; the document can still appear via the query score and other functions.

### Exercise 4 — Freshness Decay

One article was updated yesterday and another 90 days ago. Both match the query.

**Question:** Which parameters control the decay span and the score at the distance mark?

**Answer:** `origin` sets the best reference point; `offset` defines the un-decayed zone; `scale` shapes the distance span; `decay` sets the score at distance `scale`. Pick `gauss`/`exp`/`linear` based on the desired curve shape.

### Exercise 5 — Price Near Budget

A user requests “price at most 1,000,000 VND.” You plan to use `gauss` around `origin` 1,000,000.

**Answer:** Decay around a budget can favor prices near the target from both sides, so it does not guarantee excluding prices above budget. Apply a `range` filter `price_vnd <= 1000000` first, then score if needed.

### Exercise 6 — One Document with Multiple Stores

A document has three store coordinates. The goal is to prioritize it if at least one store is close to the user.

**Suggested answer:** Evaluate an appropriate `multi_value_mode` to pick the best score among values; verify how decay maps distance to score. Do not use `avg` or `sum` if it inadvertently advantages documents simply for having multiple stores.

### Exercise 7 — Popularity Inverts Ordering

After adding `field_value_factor`, a less relevant yet very popular product ranks first.

**Answer:** Check popularity scale, `factor`, `modifier`, `boost_mode`, and query relevance. Apply log/sqrt, cap contributions, and evaluate offline. Do not filter out the product because of score; fix the ranking model.

### Exercise 8 — Ranking Unchanged Despite Adding `weight`

**Reference answer:** Check whether the function's filter matches, whether documents belong to the target group, whether `sort` prioritizes another field, and which mode combines the function score. Use `_explain` to inspect the score breakdown.

## 12. Pre-Release Checklist for Function Score

- [ ] Base query selects the right documents; filters enforce mandatory conditions and ACLs.
- [ ] Each signal's goal is defined: editorial, popularity, freshness, distance, or price.
- [ ] `field_value_factor` uses numeric fields with clear value ranges and units.
- [ ] `factor` and `modifier` are chosen after inspecting data distributions.
- [ ] Missing, zero, negative, and outlier values are handled.
- [ ] Multi-valued fields have verified semantics and `multi_value_mode`.
- [ ] Decay has `origin`, `scale`, `offset`, and `decay` aligned with business goals.
- [ ] `gauss`, `exp`, and `linear` have been compared on sample data points.
- [ ] `score_mode` and `boost_mode` are clearly distinguished.
- [ ] `max_boost` and `min_score` are used only with clear justification.
- [ ] Scores are not used to enforce permissions or mandatory exclusions.
- [ ] `sort` does not accidentally bypass relevance scores.
- [ ] Score breakdowns have been verified with `_explain` on sample documents.
- [ ] Baseline and variants have been evaluated on labeled queries.
- [ ] p50/p95/p99 latency and near-production load tests have been run.
- [ ] Popularity bias, freshness bias, and exposure of new documents have been checked.
- [ ] Monitoring and rollback to the previous ranking configuration are in place.

## 13. Key Takeaways

`function_score` keeps the query as the basis for selecting documents and supplements ranking signals. `weight` adds a fixed score by condition; `field_value_factor` turns numeric values into scores via `factor` and `modifier`; decay functions reduce scores by distance from `origin`.

`score_mode` governs how multiple functions merge; `boost_mode` governs how the function score merges with the query score. `max_boost` caps function contributions, whereas `min_score` filters on final score and can increase cost. Mandatory conditions should remain in filters.

No single set of weights, factors, or scales works well for every index. Understand data distributions, handle missing values, verify with `_explain`, and evaluate across many labeled queries. The goal is to improve result ordering for real user needs while preserving relevance, latency, and fairness across the result set.

## Official References

- [Elasticsearch — Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query): functions, `score_mode`, `boost_mode`, `max_boost`, and `min_score`.
- [Elasticsearch — Field value factor](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query#function-field-value-factor): `factor`, `modifier`, and `missing`.
- [Elasticsearch — Decay functions](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query#function-decay): `gauss`, `exp`, `linear`, `origin`, `scale`, `offset`, and `decay`.
- [Elasticsearch — Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain): explaining a document's score.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): Query DSL, `sort`, scores, and responses.
- [Elasticsearch — Mapping numeric fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number): numeric field types for scoring.
- [Elasticsearch — Mapping date fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date): date fields and time formats.
- [Elasticsearch — Geo-point field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/geo-point): coordinates and geographic distance.
