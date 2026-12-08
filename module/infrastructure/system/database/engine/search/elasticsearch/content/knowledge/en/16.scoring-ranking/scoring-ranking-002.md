# Boosting by Field, Query, and Business Criteria

## 1. Why Do We Need Boosting When Ranking Results?

In the **Scoring and Ranking** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we examine how Elasticsearch scores documents and orders results. A query may find many matching documents, yet users usually want results **better aligned with their search intent** to appear first.

For example, when a user searches `"tai nghe bluetooth chống ồn"` on a store:

- Products with the phrase in their name are usually more relevant than products that only mention it in a long description.
- An exact brand match can be a useful signal.
- Products currently promoted can be lifted during a campaign.
- Popular products can be favored when textual relevance is comparable.
- New products can be prioritized on a new-arrivals discovery page.

Elasticsearch computes `_score` based on the query and configured signals. **Boosting** is how you adjust the contribution of a query or a signal to the final score.

There are three scopes to distinguish:

1. **Field-level boost:** prioritizing a field such as `name` over `description`.
2. **Query-level boost:** increasing/decreasing the weight of a query branch or type of evidence.
3. **Business-criteria boost:** incorporating signals such as popularity, featured status, or freshness into ranking.

An important principle: **mandatory conditions must use filters/validation; boosts only adjust the ordering of documents that are already allowed to appear**. For example, if out-of-stock products cannot be sold, exclude them with a filter. Do not merely lower the score of out-of-stock items and still leave them in the results.

### Learning Objectives

After this lesson, you will be able to:

1. Explain boosting and its effect on `_score`.
2. Boost fields using the `field^N` syntax in `multi_match` or the query `boost` property.
3. Boost a branch in `bool.should` and distinguish it from mandatory conditions.
4. Combine multiple fields using `best_fields` or `dis_max` when prioritizing the best matching source.
5. Use `function_score` to incorporate business criteria into search scores.
6. Use `field_value_factor`, decay functions, and `rank_feature` for numeric signals.
7. Distinguish soft ranking from hard filtering and authorization.
8. Inspect scores using the Explain API, Profile API, and evaluation query sets.
9. Avoid pitfalls such as excessive boosting, double-counting signals, unstable scores, and data bias.

## 2. `_score` and Boost: Core Concepts

In query context, Elasticsearch can compute relevance scores for documents. For full-text queries, the score typically depends on factors such as:

- Keyword match degree.
- Term frequency in the document and across the dataset.
- Field length.
- Analyzers and generated tokens.
- Scoring algorithm, typically BM25 in common configurations.
- Boosts declared in the query.

`_score` is a **relative ranking score produced by the query**, not the probability that a document is correct and not bounded by default between 0 and 1.

### 2.1. How Does Boost Change Weight?

Suppose a sub-query has a base score `Q` and is assigned a boost `b`. You can picture this simply as:

\[
S_{boosted} \approx Q \times b
\]

Example:

- Query A has a base score of 4 and boost 2, contributing roughly 8.
- Query B has a base score of 6 and boost 1, contributing roughly 6.

In this simplified example, A can rank above B despite having a lower base score. This only illustrates the role of boost; compound queries, BM25, and scoring functions may combine scores according to their own rules.

### 2.2. What Do Boost Values Mean?

| Boost | Interpretation |
| ---: | --- |
| `1` | Keeps the default weight |
| `2` | Increases the query's weight by a factor of 2 |
| `3` | Increases weight more strongly |
| `0.5` | Reduces the query's contribution by half |
| `0.1` | Reduces contribution significantly |

Boost is a **relative multiplier**, not a relevance percentage. A boost of 2 does not mean the document is 200% relevant, and a boost of 0.5 does not mean a 50% probability.

Do not pick boosts by intuition alone. Examine score distributions, top-k quality, and representative queries.

### 2.3. Where Can Boost Be Placed?

Boost can appear in many queries:

- `match`, `term`, and many other queries support the `boost` property.
- `multi_match` can boost individual fields with the `^` notation.
- `bool.should` can boost each clause individually.
- `dis_max` can combine sub-query boosts with `tie_breaker`.
- `function_score` can combine query scores with business signals.
- `constant_score` can assign a fixed score to a filter condition.

Do not confuse query-time boost with a mapping property used to inflate scores at index time. Modern relevance design places weights at the query/scoring layer rather than assuming arbitrary `boost` declarations on field mappings will automatically alter scores.

## 3. Field Boosting with `multi_match`

A product may have multiple text fields:

- `name`: product name.
- `brand`: brand.
- `short_description`: short description.
- `description`: detailed description.

Usually the product name is a stronger signal than a long description. You can boost fields using `field^boost` syntax in `multi_match`.

```http
POST /products/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth chống ồn",
      "type": "best_fields",
      "fields": [
        "name^4",
        "brand^2",
        "short_description^1.5",
        "description"
      ]
    }
  }
}
```

Meaning:

- `name^4` prioritizes the product name.
- `brand^2` prioritizes the brand.
- `short_description^1.5` slightly increases the short description's weight.
- `description` keeps the default boost of 1.

This is a starting point for experimentation. There is no universal rule that name must always be boosted by 4 or brand by 2. Appropriate weights depend on data, how users search, and ranking goals.

### 3.1. Field Boost Does Not Change Mapping

The `name^4` syntax only applies within the query. It does not alter field type, analyzer, `_source` data, or index structure.

If `name` is currently `keyword` while the business requires full-text search, increasing boost will not turn it into `text`. You must have the proper mapping and analyzer first.

### 3.2. Select Truly Useful Fields

Do not add every field into `multi_match`. An empty field, one with duplicated data, or a weakly relevant field can make queries expensive without improving ranking.

Before boosting, check:

- Is the field consistently ingested?
- Does the field duplicate content from another field?
- Does the field have an analyzer appropriate for the language?
- Do users actually search against that field?
- Does the field carry reliable information or uncurated user input?

### 3.3. `best_fields`, `most_fields`, and `cross_fields`

The three `multi_match` types combine multiple fields differently:

| Type | Interpretation | Common Use Case |
| --- | --- | --- |
| `best_fields` | Prioritizes the best-scoring field; can use `tie_breaker` for others | A single field usually holds most of the evidence |
| `most_fields` | Lets multiple representations of the same content contribute together | A single value indexed with multiple analyzers/subfields |
| `cross_fields` | Searches term-by-term across a group of fields with compatible analyzers | Person names or data split across multiple fields |

`best_fields` example:

```http
POST /products/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth",
      "type": "best_fields",
      "fields": [
        "name^4",
        "short_description^1.5",
        "description"
      ],
      "tie_breaker": 0.1
    }
  }
}
```

Here `tie_breaker` allows secondary matching fields to contribute a fraction of their score. It differs from boost: boost changes each field's weight, whereas `tie_breaker` determines how much additional matching branches contribute in `best_fields`/`dis_max` combination.

## 4. Query Boosting in `bool`

`bool` allows combining mandatory conditions, filters, and optional ranking signals.

Example: search products by name, while prioritizing the Acme Audio brand and featured products:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 3
            }
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": {
              "value": "Acme Audio",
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
      "filter": [
        {
          "term": {
            "available": true
          }
        }
      ]
    }
  }
}
```

Explanation:

- `must` requires the product name to match and its match score contributes to ranking.
- `should` adds score for brand or featured status when the corresponding condition matches.
- `filter` keeps only in-stock products without adding score.

Because `bool` has `must` and `filter`, `should` clauses are optional by default. If you want to require at least one `should` clause to match, set `minimum_should_match` explicitly. In this example, we want brand/featured to be preference signals rather than mandatory requirements.

### 4.1. When Should You Boost a Sub-Query?

Sub-query boosting fits when one type of match is more meaningful than another:

- A phrase match in the name can be more important than individual-word matches in the description.
- An exact brand code match can be more important than description text.
- An official synonym can be more important than a loose near-synonym.
- A document title can be more important than a snippet in the body.

If a sub-query is mandatory, use `must`. If you only want to raise rank when extra signals exist, use a boosted `should`.

### 4.2. Boost Does Not Make a Document Eligible

Suppose a product is out of stock. If a query puts `available=true` in `should` with a boost of 10, out-of-stock products can still appear if they match other branches.

If an item must not be sold, put the condition in `filter`:

```json
{
  "bool": {
    "must": [
      {
        "match": {
          "name": "tai nghe bluetooth"
        }
      }
    ],
    "filter": [
      {
        "term": {
          "available": true
        }
      }
    ]
  }
}
```

Do not use ranking to replace eligibility rules, tenant isolation, or authorization.

## 5. Combining Exact Match and Full-Text Match

A query can prioritize an exact SKU or exact name match while still allowing full-text search.

Example:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "term": {
            "sku": {
              "value": "HP-0007/XL",
              "boost": 10
            }
          }
        },
        {
          "match_phrase": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 4
            }
          }
        },
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 2
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "boost": 1
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

When a user enters the exact SKU, the exact-match branch receives a strong boost. When no SKU matches, the full-text branches can still return results.

In real applications, detect whether input is an SKU or a search phrase with explicit logic if the two modes have different semantics. Do not rely solely on a huge boost to replace intent routing.

## 6. Boost and `dis_max`: Two Different Combination Mechanisms

`dis_max` takes the highest score among matching sub-queries, then adds a fraction of the remaining branches' scores via `tie_breaker`.

`boost` changes the weight of a query/field. Both concepts can be used together:

```http
POST /products/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 4
            }
          }
        },
        {
          "match": {
            "short_description": {
              "query": "tai nghe bluetooth",
              "boost": 1.5
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth",
              "boost": 1
            }
          }
        }
      ],
      "tie_breaker": 0.15
    }
  }
}
```

Here:

- Name is weighted by a boost of 4.
- Short description is weighted by 1.5.
- Detailed description stays at the default.
- If multiple fields match, secondary fields contribute only 15% of their scores.

Use this pattern when fields are alternative/complementary sources for the same intent and you want to avoid summing all scores like a regular `bool.should`.

## 7. Boosting by Business Criteria

Text relevance is not the only signal. A system may want to prioritize popular, featured, recently updated, or campaign-relevant products.

Common signals:

| Signal | Meaning | Suggested Approach |
| --- | --- | --- |
| `popularity` | Popularity level | `field_value_factor` or `rank_feature` |
| `sales_30d` | Recent sales count | `field_value_factor`, usually needing log/saturation |
| `featured` | Editorially marked as featured | Filtered weight or `bool.should` |
| `created_at` | Freshness | Decay function |
| `rating` | User rating | Field value factor after accounting for review count |
| `inventory` | Stock level | Filter if mandatory; small boost if backed by a clear business goal |
| `margin` | Profit margin | Only use when ranking policy allows, with bias controls |

Not every signal belongs in the score. For instance, zero inventory is typically an exclusion condition, whereas stock of 5 versus 50 does not necessarily need to alter relevance.

### 7.1. Hard Filter vs. Soft Boost

| Need | How to Express | Why |
| --- | --- | --- |
| Show only sellable products | `bool.filter` | Ineligible items must not appear |
| View only current tenant's data | Authorization + appropriate filter/routing | Boost cannot be used to protect data |
| Price within budget | `range` in filter | Mandatory business constraint |
| Prioritize featured products | Boost/weight | Still lets other relevant items appear |
| Slightly favor popularity | `rank_feature` or `field_value_factor` | Soft signal complementing text relevance |
| Prioritize new products | Decay function | Score decreases gradually with data age |

**Key rule:** if violating a condition could cause an invalid transaction, unauthorized access, or invalid eligibility, filter/authorize. Only use boosts for preferences or ranking priorities.

## 8. `function_score`: Combining Relevance with Business Logic

`function_score` lets you compute scores from a main query and one or more functions. It is useful when incorporating signals like popularity, featured status, or recency into ranking.

General structure:

```json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "weight": 1.5
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 3
    }
  }
}
```

There are two combination steps:

1. `score_mode` combines the scores of functions applied to a document.
2. `boost_mode` combines the combined function score with the main query's score.

Common modes:

| Parameter | Value | General Meaning |
| --- | --- | --- |
| `score_mode` | `multiply` | Multiplies function scores |
| | `sum` | Sums function scores |
| | `avg` | Takes the average |
| | `first` | Uses the first matching function |
| | `max` | Takes the largest function score |
| | `min` | Takes the smallest function score |
| `boost_mode` | `multiply` | Multiplies function score with query score |
| | `replace` | Uses function score instead of query score |
| | `sum` | Adds query score and function score |
| | `avg` | Takes the average |
| | `max` | Takes the larger value |
| | `min` | Takes the smaller value |

If omitted, the default modes are typically `multiply`; check the documentation for your version when relying on defaults.

### 8.1. Example: Popularity and Featured

Suppose documents have fields:

- `popularity`: non-negative aggregated interaction count.
- `featured`: whether marked as featured.

Query:

```http
POST /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "name": "tai nghe bluetooth"
              }
            }
          ],
          "filter": [
            {
              "term": {
                "available": true
              }
            }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "featured": true
            }
          },
          "weight": 1.5
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.1,
            "modifier": "log1p",
            "missing": 0
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 3
    }
  }
}
```

Meaning:

- The main query selects in-stock products whose name matches.
- The first function adds a weight of 1.5 for featured products.
- The second function uses `popularity` after a logarithmic transform to prevent huge values from dominating.
- `score_mode: "sum"` adds the function scores.
- `boost_mode: "sum"` adds the business component to the query score.
- `max_boost` caps the combined function score before combining with the query score.

This example is an illustrative configuration, not a default ranking formula for every store. You must calibrate `factor`, `weight`, and `max_boost` on real data.

### 8.2. Why Use `log1p` for Popularity?

If popularity grows from 10 to 20 versus from 10,000 to 10,010, the business impact is not necessarily linear. The `log1p` modifier dampens marginal increases at large values.

With `field_value_factor`:

```json
{
  "field_value_factor": {
    "field": "popularity",
    "factor": 0.1,
    "modifier": "log1p",
    "missing": 0
  }
}
```

Ensure input values fit the modifier. Logarithms on invalid values can cause errors or unexpected scores. If a field can be negative, clean/normalize it before indexing.

### 8.3. Functions with Filters

A function can apply only when a document satisfies a filter. For example, adding points only for featured products:

```json
{
  "filter": {
    "term": {
      "featured": true
    }
  },
  "weight": 1.5
}
```

A filter inside a function determines which documents receive that function score. It does not exclude non-featured documents from the results; they can still match the main query and receive scores from other functions.

### 8.4. Choosing `boost_mode` Carefully

- `sum` is intuitive when adding a business bonus to a text score.
- `multiply` fits when a business signal scales relevance up or down, though a function score of 0 can zero out the final score.
- `replace` fits when functions should determine the entire score, though it discards text relevance unless explicitly combined back in.
- `avg`, `max`, `min` are used when policy calls for those combination operations.

Do not pick `multiply` merely assuming all signals should be multiplied together. Check edge cases where popularity is missing, zero, or extremely large.

## 9. `field_value_factor`: Using Numeric Values to Adjust Score

`field_value_factor` reads a numeric field and transforms it into a function score. Structure:

```json
{
  "field_value_factor": {
    "field": "popularity",
    "factor": 0.1,
    "modifier": "log1p",
    "missing": 0
  }
}
```

Components:

- `field`: numeric field.
- `factor`: multiplier applied before transformation according to function rules.
- `modifier`: transformation function such as `log1p`, `sqrt`, `reciprocal`.
- `missing`: fallback value if the document lacks the field.

Common modifiers:

| Modifier | Meaning |
| --- | --- |
| `none` | No transformation |
| `log`, `log1p`, `log2p` | Base-10 logarithm |
| `ln`, `ln1p`, `ln2p` | Natural logarithm |
| `square` | Square |
| `sqrt` | Square root |
| `reciprocal` | Reciprocal |

Verify the modifier list and valid input domain for your version. Some modifiers do not support negative or zero values.

### 9.1. `missing` Values Should Be Intentional

If a document lacks `popularity`, `missing` determines what value the function receives. Setting `missing` to 0 means the document receives no popularity boost; setting a positive value can create a baseline bonus.

Do not let documents with missing data accidentally outrank documents with real values. Monitor missing rates and field update pipelines.

### 9.2. Do Not Let Popularity Overwhelm Relevance

If popularity spans from 0 to millions, using it directly can make the business score dwarf the text score. Use `factor`, `modifier`, or `rank_feature` to control the score scale.

Compare score distributions before and after applying `function_score`, especially for documents with huge popularity.

## 10. Decay Functions: Prioritizing by Freshness or Distance

Elasticsearch supports decay functions such as `gauss`, `exp`, and `linear` to gradually lower scores as a field value moves away from an `origin`.

Applications:

- Slightly prioritizing new products.
- Showing newer articles first in a recent news section.
- Prioritizing stores near the search location.
- Prioritizing upcoming events over past events according to time policy.

Example using creation date:

```http
POST /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "gauss": {
            "created_at": {
              "origin": "now",
              "scale": "30d",
              "offset": "7d",
              "decay": 0.5
            }
          }
        }
      ],
      "boost_mode": "multiply"
    }
  }
}
```

Explanation:

- `origin` is the reference point in time.
- `scale` defines the distance at which the score decays to `decay`.
- `offset` defines the region around origin with no decay according to the decay function rules.
- `decay` is the score level at distance `scale`, typically between 0 and 1.

### 10.1. `gauss`, `exp`, and `linear`

| Function | General Characteristics |
| --- | --- |
| `gauss` | Decays along a Gaussian curve, gentle near origin then tapering off with distance |
| `exp` | Exponential decay |
| `linear` | Linear decay with distance until hitting a floor |

All three require choosing `origin`, `scale`, and optionally `offset` and `decay`. Do not pick one by name alone; visualize the score curve against document age or distance.

### 10.2. Recency Is Not Always Better

Always favoring newer documents can push older, accurate content down. For products, a newer creation date does not imply better quality. For technical documentation, an older accurate guide may be far more helpful than a newer flawed article.

Use decay when freshness genuinely aligns with search intent, and bound it so textual relevance still plays its part.

## 11. `rank_feature`: Dedicated Numeric Ranking Signals

If a numeric field is primarily used for ranking, the `rank_feature` mapping type can be better suited than treating it as an ordinary numeric field evaluated repeatedly via scripts.

Mapping example:

```http
PUT /products-rank-feature-lab
{
  "mappings": {
    "properties": {
      "name": {
        "type": "text"
      },
      "popularity_signal": {
        "type": "rank_feature"
      }
    }
  }
}
```

Index a document with a positive value:

```http
PUT /products-rank-feature-lab/_doc/1
{
  "name": "Tai nghe Bluetooth",
  "popularity_signal": 12
}
```

Query:

```http
POST /products-rank-feature-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "popularity_signal",
            "saturation": {
              "pivot": 10
            },
            "boost": 0.3
          }
        }
      ]
    }
  }
}
```

`rank_feature` is designed to use feature values in ranking. Values must meet the field type's constraints (typically positive numbers); do not use it for negative numbers or invalid data. If a feature can be zero, decide on an appropriate representation and mapping before ingestion.

### 11.1. `saturation`, `log`, and `sigmoid`

The `rank_feature` query supports transformation functions to prevent large signals from dominating:

- `saturation`: score increases and gradually saturates around a pivot.
- `log`: score increases logarithmically.
- `sigmoid`: tunable S-shaped saturation curve.

Saturation example:

\[
score \propto \frac{S}{S + pivot}
\]

Where `S` is the feature value. The formula shows that as `S` grows much larger than `pivot`, the score approaches an upper bound instead of growing unchecked.

### 11.2. `rank_feature` or `field_value_factor`?

| Criterion | `rank_feature` | `field_value_factor` |
| --- | --- | --- |
| Purpose | Numeric feature dedicated to ranking | Transform a numeric field inside `function_score` |
| Mapping | Requires `rank_feature` field type | Uses ordinary numeric fields |
| Scoring functions | Query-level saturation/log/sigmoid | Various factors and modifiers |
| Flexibility | Focused on ranking features | More flexible inside `function_score` |
| Data | Features meeting `rank_feature` constraints | Numbers that may need 0/negative/missing handling |

If popularity is a frequent ranking signal, `rank_feature` is worth considering. If you need formulas combining multiple fields or flexible numeric transformations, `field_value_factor` may fit better.

## 12. `boosting` Query: Demoting a Group of Results

The `boosting` query lets you keep documents matching a positive condition while lowering their scores if they also match a negative condition.

Example: still match relevant products, but demote discontinued ones:

```http
POST /products/_search
{
  "query": {
    "boosting": {
      "positive": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "negative": {
        "term": {
          "discontinued": true
        }
      },
      "negative_boost": 0.2
    }
  }
}
```

Documents matching both `positive` and `negative` have their scores reduced by `negative_boost`. Documents not matching `negative` keep their positive score.

**If discontinued products must never appear**, use `must_not` or an appropriate filter. The `boosting` query only demotes; it is not a hard exclusion.

### 12.1. When to Use the `boosting` Query?

- Prioritizing current content while keeping older content in results.
- Lowering the rank of less-recommended documents.
- Demoting results with an undesirable trait that still retain search value.

Do not use `negative_boost` to replace legal, security, stock, or mandatory transaction status rules.

## 13. `constant_score` and `weight` for Fixed Priorities

If a condition does not need relevance scoring but should produce a fixed score level, you can use `constant_score`:

```http
POST /products/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        }
      ],
      "should": [
        {
          "constant_score": {
            "filter": {
              "term": {
                "featured": true
              }
            },
            "boost": 1.5
          }
        }
      ]
    }
  }
}
```

Featured products receive a fixed score from this branch when the filter matches. This is a simple approach when you only want a fixed bonus without a complex function score.

Inside `function_score`, `weight` can also provide a fixed weight, optionally paired with a filter to target a group of documents.

Do not add a fixed bonus so large that an irrelevant document can jump ahead of highly relevant results.

## 14. Combining Text Relevance and Business Criteria

A real-world query may need:

- Name and description to determine relevance.
- Category and price to constrain the result set.
- Stock availability to exclude unsellable items.
- Popularity and featured status for soft prioritization.
- Freshness to slightly lift relevance on discovery pages.

Complete example:

```http
POST /products/_search
{
  "query": {
    "function_score": {
      "query": {
        "bool": {
          "must": [
            {
              "multi_match": {
                "query": "tai nghe bluetooth chống ồn",
                "type": "best_fields",
                "fields": [
                  "name^4",
                  "brand^2",
                  "short_description^1.5",
                  "description"
                ],
                "tie_breaker": 0.1
              }
            }
          ],
          "filter": [
            {
              "term": {
                "available": true
              }
            },
            {
              "term": {
                "category": "audio"
              }
            },
            {
              "range": {
                "price": {
                  "lte": 3000000
                }
              }
            }
          ]
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "featured": true
            }
          },
          "weight": 1.2
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.1,
            "modifier": "log1p",
            "missing": 0
          }
        },
        {
          "gauss": {
            "created_at": {
              "origin": "now",
              "scale": "60d",
              "offset": "7d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 4
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "sku": "asc"
    }
  ],
  "size": 20,
  "_source": [
    "sku",
    "name",
    "brand",
    "price",
    "available",
    "featured",
    "popularity",
    "created_at"
  ]
}
```

How to read this:

1. `multi_match` determines textual relevance and prioritizes `name`.
2. `filter` excludes out-of-stock items, wrong categories, or items above the price cap.
3. The `weight` function adds a bonus for featured products.
4. `field_value_factor` adds a log-scaled popularity signal.
5. `gauss` adds a freshness signal.
6. `score_mode` sums the function scores.
7. `boost_mode` adds the function score to the text score.
8. `max_boost` caps the function score before combination.
9. Sorting by `_score` descending then `sku` ascending ensures deterministic tie-breaking.

This is an illustrative configuration that requires tuning. If the function score is too large, popularity or recency can overwhelm relevance. Measure score distributions, inspect top-k results, and tune coefficients.

### 14.1. Why Must Filters Be Inside the Main Query?

If you place `available=true` as a function filter, it only decides whether that function applies; it does not exclude out-of-stock products. Eligibility conditions belong in `bool.filter` of the main query.

This is a critical distinction between:

- Main query filter: restricts which documents are eligible to appear.
- Filter inside a function: only selects which documents receive a specific score signal.

### 14.2. Business Signals Require Data Governance

Popularity, sales, rating, and featured flags may come from multiple systems. Define:

- Authoritative data source.
- Update cadence.
- Missing/default values.
- Anti-manipulation or anti-fraud rules.
- Scope by tenant/market/sales channel.
- Retention window for historical interaction data.
- Handling of extreme or anomalous values.

A corrupted score field can break ranking even when the Query DSL is completely valid.

## 15. Sorting by Field vs. `_score`

By default, queries with scoring sort by `_score` descending. You can declare sorting explicitly:

```http
POST /products/_search
{
  "query": {
    "match": {
      "name": "tai nghe bluetooth"
    }
  },
  "sort": [
    {
      "_score": "desc"
    },
    {
      "price": "asc"
    }
  ]
}
```

In this example, relevance is the primary criterion; price only breaks ties when scores are equal.

If you reverse the order:

```json
{
  "sort": [
    { "price": "asc" },
    { "_score": "desc" }
  ]
}
```

then price becomes the primary sort criterion. Cheaper items can rank above more relevant ones. This is a business decision, not merely syntax.

### 15.1. Tracking Scores When Sorting by Field

When sorting by a field instead of `_score`, Elasticsearch may skip score computation when unnecessary. If the application still needs to display or analyze scores, you can use `track_scores` appropriately.

Do not request scores if the application only needs sorting by price/date; computing extra scores consumes resources.

### 15.2. Tie-Breakers for Stable Ordering

If multiple documents share the same score or price, add a deterministic secondary sort field such as SKU or business ID. This makes pagination more predictable. For deep pagination over changing data, consider `search_after` combined with PIT.

## 16. Explain API: Knowing Which Boost Took Effect

When a document unexpectedly jumps to the top or drops down, use the Explain API:

```http
GET /products/_explain/product-101
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "name": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "filter": {
            "term": {
              "featured": true
            }
          },
          "weight": 1.5
        },
        {
          "field_value_factor": {
            "field": "popularity",
            "factor": 0.1,
            "modifier": "log1p",
            "missing": 0
          }
        }
      ],
      "score_mode": "sum",
      "boost_mode": "sum",
      "max_boost": 3
    }
  }
}
```

Explain can show:

- Whether the document matched the main query.
- Where the text score came from.
- Which functions applied.
- How the popularity value was transformed.
- How the function score combined with the query score.
- Which boosts influenced the result.

### 16.1. Explaining Multiple Hits in the Search API

You can add `"explain": true` to the Search API to receive score explanations for each returned hit. Responses will be large and computing explanations adds overhead.

Enable it only when debugging specific documents. Do not enable it by default on high-traffic endpoints.

### 16.2. Profile API vs. Explain API

- **Explain:** explains why a document received its score or did not match.
- **Profile:** provides timing and execution breakdown of queries per shard.

Profile does not replace understanding the scoring formula; Explain is not a system-wide latency benchmark tool. When investigating both ranking and performance, you may need both in a test environment.

## 17. Evaluating Ranking Quality

Syntactically valid boosts do not guarantee good ranking. You need an evaluation query set with relevance judgments.

### 17.1. Creating Relevance Judgments

For each query, record which documents are:

- Highly relevant.
- Relevant.
- Partially relevant.
- Not relevant.

For instance, the query `tai nghe bluetooth chống ồn` can have products rated 3, 2, 1, or 0 according to consistent criteria agreed upon by the product team.

Do not rely solely on click data as ground-truth labels: display position biases click probability, and promoted products may receive more clicks even when they are not the best match.

### 17.2. Common Metrics

| Metric | Meaning |
| --- | --- |
| Precision@k | Share of relevant results in the top k |
| Recall@k | Share of relevant documents found in the top k |
| MRR | Position of the first relevant result |
| nDCG@k | Quality of ranking order accounting for graded relevance |
| CTR/conversion | User behavior signals, requiring bias control |

When tuning boosts, nDCG@k is especially useful when relevance judgments have multiple grades. MRR fits when the very first relevant result is critical.

### 17.3. Comparing Baseline and Variants

An evaluation workflow:

1. Save the baseline query configuration.
2. Make a single change, e.g., raise `name` boost from 2 to 3.
3. Run the same query set and relevance judgments.
4. Compare Precision@k, MRR, or nDCG@k.
5. Inspect query cohorts where quality regressed.
6. Measure latency and resource usage.
7. Select a configuration balancing relevance, performance, and business goals.

Do not change field boosts, `tie_breaker`, popularity factor, and decay scale all at once if you want to know which factor caused the difference.

## 18. Common Mistakes When Using Boosts

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Boost too large | Secondary signals overwhelm text relevance | Inspect score distribution, reduce multipliers |
| Using boost to exclude invalid items | Documents can still appear | Use filters or authorization |
| Using raw popularity | Huge values dwarf query scores | Use log/saturation or `rank_feature` |
| Missing field values unhandled | Unexpected score disparities | Define `missing`/default behavior |
| Summing scores across duplicate-content fields | One piece of evidence rewarded multiple times | Use `dis_max`/`tie_breaker` or reduce fields |
| Confusing `boost` with `tie_breaker` | Tuning the wrong knob | Boost scales weights; `tie_breaker` adds secondary branches |
| Confusing `boost` with `minimum_should_match` | Documents appear without meeting match requirements | Set explicit match conditions |
| Putting eligibility filter inside `function_score` | Only gates the function, does not exclude documents | Put eligibility filters in the main query |
| Sorting by price before `_score` | Relevance is no longer the primary criterion | Define sort order according to business requirements |
| Treating score as probability | Unfounded business thresholds | Evaluate ranking with a judgment set |
| Tuning on a single query | Ranking degrades on other query groups | Use a representative query set |
| Manipulated popularity data | Results artificially pushed up | Control sources, add anti-fraud and caps |

### 18.1. Do Not Let Revenue Criteria Break Relevance

If the system always prioritizes high-margin products, users may see poorly matching results. This erodes trust and degrades the search experience.

If commercial signals are used, cap their contribution, measure relevance impact, and keep product-level policies transparent. Safety, legal, and access-control requirements must be enforced via separate mandatory conditions.

## 19. Java and Spring Data Elasticsearch Integration

In Java, boosts can be constructed via the Elasticsearch Java API Client or Spring Data Elasticsearch. Specific APIs depend on the library version; use query builders instead of concatenating JSON strings manually.

Pseudocode:

```java
// Pseudocode: builder names/APIs vary by client version.
Query textQuery = multiMatchQuery(
    "tai nghe bluetooth",
    Map.of(
        "name", 4.0,
        "short_description", 1.5,
        "description", 1.0
    )
);

Query businessQuery = functionScoreQuery(
    textQuery,
    List.of(
        featuredWeight("featured", true, 1.5),
        popularityFactor("popularity", 0.1, "log1p")
    ),
    "sum",
    "sum"
);

// Add eligibility filters such as available=true in the main query.
```

This pseudocode illustrates the idea, not a drop-in API to use verbatim. When implementing:

- Use builders matching your library version.
- Verify mappings and data types of score fields.
- Control boost/factor values on the backend.
- Keep eligibility filters separate.
- Verify responses and scores in integration tests.
- Never allow the frontend to submit arbitrary scripts or query functions.
- Avoid logging full documents containing personal data.

### 19.1. Configuring Boosts Per Use Case

You can maintain separate configurations per search type:

- Product search: prioritize `name`, `brand`; popularity as a secondary signal.
- Document search: prioritize `title` and body; recency may help.
- Support ticket search: prioritize exact ticket ID, status, and relevant content.
- Catalog search: exact identifiers can be handled via a dedicated high-boost branch.

Do not reuse one set of multipliers across every index or language without inspecting analyzers and data distributions.

## 20. Comprehensive Lab

This lab uses the `products-dismax-lab` index from the previous lesson or creates a new index whose mapping includes business fields. Example mapping:

```http
PUT /products-ranking-lab
{
  "mappings": {
    "properties": {
      "sku": {
        "type": "keyword"
      },
      "name": {
        "type": "text"
      },
      "short_description": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "available": {
        "type": "boolean"
      },
      "featured": {
        "type": "boolean"
      },
      "price": {
        "type": "long"
      },
      "popularity": {
        "type": "float"
      },
      "created_at": {
        "type": "date"
      }
    }
  }
}
```

Index at least four products with varying popularity values, some featured items, and varying creation timestamps. Ensure one product is out of stock to test filtering.

### Task A — Unboosted Baseline

Use `multi_match` across `name`, `short_description`, and `description` with default boosts. Record top hits and scores.

### Task B — Field Boosting

Try `name^4`, `short_description^1.5`, `description`. Compare rankings against the baseline.

### Task C — Query Boosting

Add a high-boost `term` branch for exact SKU and a moderate-boost `featured` branch. Verify that exact SKU is prioritized and `featured` only affects ordering.

### Task D — `function_score`

Add popularity using `field_value_factor` with `log1p`. Compare when:

- `factor = 0.01`.
- `factor = 0.1`.
- `factor = 1`.

Do not draw conclusions from a single document; check top-k and different queries.

### Task E — Time Decay

Add `gauss` on `created_at`. Test scales of 7 days, 30 days, and 90 days. Determine whether freshness pushes older relevant products down too far.

### Task F — Hard Filter

Put `available=true` in `filter`. Verify out-of-stock products never appear even when they have high popularity or featured boosts.

### Task G — Explain

Run the Explain API for a product receiving multiple signals. Record the query score, function score, and combination logic.

### Task H — Recording Evaluation Results

| Configuration | Top 1 | Top 2 | Top 3 | Precision@3/nDCG@3 | Notes |
| --- | --- | --- | --- | --- | --- |
| Baseline | … | … | … | … | … |
| Field boost | … | … | … | … | … |
| Query boost | … | … | … | … | … |
| Popularity | … | … | … | … | … |
| Recency | … | … | … | … | … |
| Combined | … | … | … | … | … |

Fill in measurements from a real cluster. Record the query, mapping, document count, version, and multipliers used for repeatability.

## 21. Self-Check Questions

1. Conceptually, how does boost affect `_score`?
2. Why does a boost of 2 not mean relevance probability doubles?
3. What does the `name^4` syntax in `multi_match` do?
4. How does query boost differ from field boost in scope?
5. How can `bool.should` be used as a ranking signal?
6. When should you use a filter instead of a boost?
7. How does `tie_breaker` differ from boost?
8. What are the two score combination steps in `function_score`?
9. How does `score_mode` differ from `boost_mode`?
10. What problem do `field_value_factor` and the `log1p` modifier solve?
11. Why must missing values be handled?
12. Which signals are decay functions suited for?
13. How does `rank_feature` differ from ordinary numeric fields?
14. When should you use a `boosting` query to demote results?
15. Why does a filter inside a function not exclude documents from results?
16. How do the Explain API and Profile API differ?
17. Which metrics help evaluate ranking quality?
18. Why must you use multiple evaluation queries instead of one example?
19. Why should popularity or margin not overwhelm text relevance?
20. When does sorting by a field make `_score` no longer the primary criterion?

**Key Takeaway:** Boosting adjusts the contribution of fields, queries, and business signals to `_score`. Use field/query boosts to reflect content importance; use `function_score`, `field_value_factor`, decay, or `rank_feature` for numeric and business signals. Keep mandatory conditions in filters/authorization and reserve boosts for soft preferences. Inspect the Explain API, evaluate top-k on representative query sets, and tune multipliers based on evidence rather than intuition.
