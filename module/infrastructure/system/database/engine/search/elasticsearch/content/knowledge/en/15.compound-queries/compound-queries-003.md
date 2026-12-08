# Dis Max and tie_breaker when combining multiple scoring sources

## 1. Why combine multiple scoring sources?

In the **Compound Queries** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, we build Query DSL from multiple conditions and relevance signals. Elasticsearch serves full-text search, document indexing, data analysis, aggregations, and vector search; when a document has multiple text fields, a system often needs to evaluate relevance across several places at once.

A product might contain:

- `name`: product name.
- `short_description`: short description.
- `description`: detailed description.
- `brand`: brand name.
- `tags`: labels and keywords.
- `name.exact`: keyword representation of the name for exact-phrase matching.

When a user searches for `"tai nghe chống ồn"`, one product might match the phrase in its name, another in its description, and a third in both places. We need to decide **whether one very strong field match should be enough to rank high or whether matching multiple fields should add extra score**.

Elasticsearch provides the `dis_max` (Disjunction Max) query and the `tie_breaker` parameter to handle this scenario.

`dis_max` picks the highest score among matching sub-queries, then adds a fraction of the scores from the remaining sub-queries. Thus it keeps a primary scoring source as the focal point while still allowing extra evidence to be rewarded.

### Learning objectives

After this lesson, you will be able to:

1. Explain `dis_max` semantics and its score calculation formula.
2. Understand the role of `tie_breaker` when a document matches multiple sub-queries.
3. Distinguish `dis_max` from `bool.should` and other score-combination methods.
4. Use `dis_max` across multiple fields, phrase matches, synonyms, or multiple text signal sources.
5. Tune `tie_breaker` and boosts based on ranking goals.
6. Understand the relationship between `dis_max` and `multi_match` types `best_fields` and `most_fields`.
7. Inspect scores using `explain`, the Profile API, and evaluation query sets.
8. Avoid double-counting scores from fields that contain duplicate content.

## 2. What is Disjunction Max?

`dis_max` is a compound query that accepts a list of sub-queries in its `queries` array. A document only needs to match **at least one sub-query** to be returned.

Each sub-query computes its score according to its own logic. `dis_max` then takes the highest-scoring query as the primary score. If `tie_breaker` is greater than 0, other matching sub-queries also contribute a portion of their scores.

Basic structure:

```json
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe chống ồn"
          }
        },
        {
          "match": {
            "description": "tai nghe chống ồn"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

In this example:

- The first query searches in `name`.
- The second query searches in `description`.
- Documents matching either field can appear.
- If a document matches both, the higher query score is kept intact and the remaining query contributes 20% of its score.

`dis_max` does not merge two fields into a single text field. Each sub-query still executes according to its respective field's mapping, analyzer, boost, and semantics.

## 3. Score formula of dis_max

Suppose a document matches sub-queries with scores:

- `s_1`
- `s_2`
- `s_3`

Let `s_max` be the highest score and `t` be `tie_breaker`. Conceptually, the combined score is calculated as:

\[
score = s_{max} + t \times \sum_{i \ne max} s_i
\]

Only sub-queries that **actually match the document** contribute scores.

For example, a document has scores from three sources:

| Sub-query | Score |
| --- | ---: |
| `name` | 8.0 |
| `short_description` | 3.0 |
| `description` | 2.0 |

If `tie_breaker = 0`:

\[
score = 8.0
\]

If `tie_breaker = 0.2`:

\[
score = 8.0 + 0.2 \times (3.0 + 2.0) = 9.0
\]

If `tie_breaker = 0.5`:

\[
score = 8.0 + 0.5 \times (3.0 + 2.0) = 10.5
\]

If `tie_breaker = 1`:

\[
score = 8.0 + 3.0 + 2.0 = 13.0
\]

These numbers merely illustrate the formula. Actual scores are computed by the sub-queries and depend on analyzers, BM25, field length, term statistics, boosts, and shard data.

### 3.1. What when a sub-query does not match?

Suppose a document only matches `name` and `description`, while `short_description` does not match. Non-matching queries contribute no score:

\[
score = \max(s_{name}, s_{description}) + t \times s_{other}
\]

A zero score from a non-matching sub-query is not added in a way that alters the result. The document can still be returned because at least one branch matched.

### 3.2. What range does tie_breaker have?

`tie_breaker` is a floating-point factor between 0 and 1:

| Value | Behavior |
| ---: | --- |
| `0` | Uses only the highest score; other matching queries contribute nothing |
| `0.1` | Each secondary matching query contributes 10% of its score |
| `0.2` | Each secondary matching query contributes 20% of its score |
| `0.5` | Each secondary matching query contributes 50% of its score |
| `1` | Sums the full scores of all matching sub-queries |

By default, `tie_breaker` is `0`. When omitted, `dis_max` uses only the best score.

There is no single best value for every system. Choose the factor based on **how much extra reward secondary evidence deserves** in your business domain.

## 4. What problem does tie_breaker solve?

Suppose a system searches products across two fields:

- Product name is the primary signal.
- Description is a supporting signal.

If `dis_max` is used with `tie_breaker = 0`, a product matching strongly on the name is ranked by its name score. Matching on the description as well does not increase its score. This is a reasonable choice when two fields contain similar content and you do not want a product scored twice for the same evidence.

If `tie_breaker = 0.2` is set, a product matching both name and description can be prioritized over one matching only the name, while the extra bonus stays smaller than the main score.

If `tie_breaker = 1` is set, scores from all matching fields are summed. A product with matches across multiple fields can then overtake a product with a single very strong field match. This may be desirable when multiple matching sources are truly independent evidence, but it can also skew rankings if fields contain repeated content.

### 4.1. Example with two products (and a third comparison)

Suppose a user searches for `"tai nghe bluetooth"`:

| Product | Name score | Description score | Meaning |
| --- | ---: | ---: | --- |
| A | 9.0 | No match | Product name matches very strongly |
| B | 7.0 | 4.0 | Name matches well, description also supports it |
| C | 5.0 | 5.0 | Both fields match moderately |

With `tie_breaker = 0`, the order by primary score is A, B, C (assuming no other factors).

With `tie_breaker = 0.2`:

- A: `9.0`
- B: `7.0 + 0.2 × 4.0 = 7.8`
- C: `5.0 + 0.2 × 5.0 = 6.0`

The order remains A, B, C, but B is rewarded for having additional evidence.

With `tie_breaker = 1`:

- A: `9.0`
- B: `11.0`
- C: `10.0`

B can overtake A because its multi-field sum is higher. This is why the factor must be chosen according to field semantics and tested on real queries.

## 5. Preparing the practice index

Create the index `products-dismax-lab` with separate text fields. We will use `name` as the primary signal and `short_description`, `description` as supporting signals.

```http
PUT /products-dismax-lab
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
      "brand": {
        "type": "keyword"
      },
      "category": {
        "type": "keyword"
      },
      "price": {
        "type": "long"
      }
    }
  }
}
```

Ingest sample data:

```http
PUT /products-dismax-lab/_doc/a?refresh=wait_for
{
  "sku": "HP-1001",
  "name": "Tai nghe Bluetooth chống ồn",
  "short_description": "Tai nghe không dây cao cấp",
  "description": "Thiết kế chụp tai, thời lượng pin dài và chống ồn chủ động",
  "brand": "Acme Audio",
  "category": "audio",
  "price": 2490000
}

PUT /products-dismax-lab/_doc/b?refresh=wait_for
{
  "sku": "HP-1002",
  "name": "Tai nghe Bluetooth",
  "short_description": "Chống ồn chủ động cho văn phòng",
  "description": "Kết nối không dây ổn định, pin dùng cả ngày",
  "brand": "Sound Lab",
  "category": "audio",
  "price": 1890000
}

PUT /products-dismax-lab/_doc/c?refresh=wait_for
{
  "sku": "HP-1003",
  "name": "Tai nghe chụp tai",
  "short_description": "Âm thanh Bluetooth rõ nét",
  "description": "Tai nghe không dây có chống ồn khi di chuyển",
  "brand": "Acme Audio",
  "category": "audio",
  "price": 1590000
}

PUT /products-dismax-lab/_doc/d?refresh=wait_for
{
  "sku": "KB-1004",
  "name": "Bàn phím cơ không dây",
  "short_description": "Bàn phím Bluetooth nhỏ gọn",
  "description": "Kết nối ổn định cho máy tính để bàn",
  "brand": "Key Works",
  "category": "accessories",
  "price": 890000
}
```

These four documents are only for observing semantics. Specific scores may differ when document count, shards, analyzers, or versions change.

Verify:

```http
GET /products-dismax-lab/_count
GET /products-dismax-lab/_mapping
```

If the index only contains the four documents above and all write requests succeeded, the expected count is 4.

## 6. Basic dis_max query

Search for the phrase `tai nghe bluetooth` in name or descriptions:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth"
            }
          }
        },
        {
          "match": {
            "short_description": {
              "query": "tai nghe bluetooth"
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe bluetooth"
            }
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Documents can match through any field. If multiple fields match, secondary scores contribute 20% to the best score.

### 6.1. Reading results

In the response, pay attention to:

- `hits.hits`: returned documents.
- `_id`: document ID.
- `_score`: combined score produced by `dis_max`.
- `_source`: source content.
- `sort`: if the request specifies a custom sort.

Do not conclude that one product is more relevant solely because its score is higher in a small test run. Inspect the query, mapping, analyzer, and contributing fields.

### 6.2. tie_breaker equal to 0

Run again with:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0
    }
  }
}
```

Now the document uses only the highest score among matching fields. If a product matches both name and description, the description score is not added.

### 6.3. tie_breaker equal to 1

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 1
    }
  }
}
```

With a factor of 1, the scores of all matching sub-queries are summed. Compare the top hits with the two previous runs to see how products matching across multiple fields can rise in rank.

## 7. Distinguishing dis_max and bool.should

Both `dis_max` and `bool.should` can express "match one of multiple conditions." However, their score aggregation differs.

### 7.1. bool.should sums scores of matching branches

Example:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "should": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

With scoring clauses in `should`, a document's score is typically the sum of contributions from matching clauses. `minimum_should_match: 1` ensures at least one branch must match.

### 7.2. dis_max prioritizes the best branch

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.1
    }
  }
}
```

With `tie_breaker = 0.1`, the best score plays the primary role; each secondary matching branch contributes only 10%.

### 7.3. Comparison table

| Criterion | `dis_max` | `bool.should` |
| --- | --- | --- |
| Inclusion condition | Matches at least one sub-query | Depends on `minimum_should_match` and other bool clauses |
| Score aggregation | Max score + factor of remaining scores | Sum of score contributions from matching clauses |
| Goal | Pick best matching source, lightly reward others | Combine multiple signals, letting many signals contribute |
| Tuning | `tie_breaker` | Per-clause boosts and `minimum_should_match` |
| When fields share duplicate content | Can limit double counting via low factor | Matching clauses can sum full scores |
| Other mandatory conditions | Can be placed inside `bool.must`/`filter` | Used directly inside the same bool |

**Choosing by intent:**

- Use `dis_max` when fields are **alternative sources** for the same search intent, and the best-matching field should mostly decide the ranking.
- Use `bool.should` when clauses are **independent additive signals** and you want each signal's score summed.
- Use `bool.must` if all conditions must hold.
- Use `bool.filter` if conditions only define the valid document set without needing score contributions.

### 7.4. minimum_should_match is not tie_breaker

`minimum_should_match` controls **how many clauses must match for a document to be accepted** in a bool query. `tie_breaker` controls **how much additional matching sub-queries contribute to the score** in `dis_max`.

The two parameters solve different problems:

- A query can require matching at least two of three clauses using `minimum_should_match: 2`.
- A query can allow a single clause match while rewarding extra matching clauses using `tie_breaker`.

One parameter cannot substitute for the other.

## 8. Combining dis_max with filter conditions

In product search applications, name/description are relevance signals, whereas category and availability are mandatory conditions.

We can place `dis_max` inside `bool.must` alongside filters:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "dis_max": {
            "queries": [
              {
                "match": {
                  "name": {
                    "query": "tai nghe bluetooth",
                    "boost": 3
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
      ],
      "filter": [
        {
          "term": {
            "category": "audio"
          }
        },
        {
          "range": {
            "price": {
              "lte": 2500000
            }
          }
        }
      ]
    }
  }
}
```

Meaning:

- The product must belong to category `audio`.
- Price must not exceed 2,500,000.
- Among text fields, `name` receives the highest boost.
- `short_description` and `description` contribute less.
- When multiple fields match, a `tie_breaker` of 0.15 lightly rewards secondary signals.

Filters do not contribute to the score, while `dis_max` sits in query context so its score is used for ranking.

### 8.1. Do not put dis_max in filter if you want tie_breaker to affect ranking

If you place `dis_max` inside `bool.filter`, Elasticsearch only uses the match/no-match result of that query. Sub-query scores are not used for ranking from filter context.

The example below still filters documents by one of the fields, but `tie_breaker` no longer affects result scores:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "filter": [
        {
          "dis_max": {
            "queries": [
              {
                "match": {
                  "name": "tai nghe bluetooth"
                }
              },
              {
                "match": {
                  "description": "tai nghe bluetooth"
                }
              }
            ],
            "tie_breaker": 0.5
          }
        }
      ]
    }
  }
}
```

If the goal is ranking by match quality, place scoring queries inside `must` or an appropriate query context position.

## 9. Boosting individual scoring sources

`boost` and `tie_breaker` are two distinct mechanisms:

- `boost` adjusts the weight of a query or field.
- `tie_breaker` determines the fraction of additional matching branches' scores added to the best score.

Example:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe chống ồn",
              "boost": 4
            }
          }
        },
        {
          "match": {
            "short_description": {
              "query": "tai nghe chống ồn",
              "boost": 2
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "tai nghe chống ồn",
              "boost": 1
            }
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Product name is treated as a stronger source of evidence. However, a boost of 4 does not mean the final score is always four times that of any other query in all situations. Boost interacts with sub-query scoring and other score components.

### 9.1. Boost on the outer query

You can apply `boost` to the entire `dis_max` query:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2,
      "boost": 1.5
    }
  }
}
```

The outer boost affects the combined score of the `dis_max` query. If both child queries and the parent query are boosted, document the intent of each factor to avoid multiplying weights excessively.

### 9.2. Do not use boost in place of filter

If out-of-stock products must not appear, do not merely lower their boost. Boost only affects ranking; the documents can still appear.

Use filters or business rules to exclude invalid documents:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "bool": {
      "must": [
        {
          "dis_max": {
            "queries": [
              { "match": { "name": "tai nghe bluetooth" } },
              { "match": { "description": "tai nghe bluetooth" } }
            ],
            "tie_breaker": 0.2
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "available": true } }
      ]
    }
  }
}
```

The earlier lab mapping did not declare the `available` field. This example illustrates a structure for a mapping with a boolean `available` field; if running on the current index, add the field to a new index or remove that filter.

## 10. Dis_max in multi-field search

An application frequently searches the same phrase across multiple fields. You can write out each sub-query explicitly using `dis_max`:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.25
    }
  }
}
```

The advantage is seeing each field, query type, and score combination explicitly. The drawback is verbose requests when there are many fields or query variants.

### 10.1. multi_match with type best_fields

`multi_match` with `type: best_fields` is designed for searching the same content across multiple fields while prioritizing the best-scoring field. This type combines match queries with semantics close to `dis_max` and also supports `tie_breaker`.

```http
POST /products-dismax-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth",
      "type": "best_fields",
      "fields": [
        "name^3",
        "short_description^1.5",
        "description"
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Here:

- `name^3` boosts the `name` field.
- `short_description^1.5` boosts the short description.
- `description` uses the default boost.
- `tie_breaker` lets secondary matching fields contribute a fraction of their score.

`best_fields` fits when an individual field holds most of the relevant evidence. If a multi-word query needs terms matched across different fields, consider `cross_fields` semantics instead of defaulting to `best_fields`.

### 10.2. multi_match with type most_fields

`most_fields` fits when the same content is indexed in multiple ways—for instance, a standard text field, a folded-accent field, or a field using another analyzer. Matching fields can combine their scores.

Example:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe bluetooth",
      "type": "most_fields",
      "fields": [
        "name",
        "name.folded",
        "name.shingles"
      ]
    }
  }
}
```

This example assumes the mapping has subfields `name.folded` and `name.shingles`. `most_fields` favors summing scores across matching fields, unlike `best_fields`' goal of prioritizing a single best field.

Do not create analyzer subfields solely to inflate scores; every field should serve an explainable and testable search purpose.

### 10.3. best_fields, most_fields, and cross_fields

| Type | General combination approach | Appropriate use case |
| --- | --- | --- |
| `best_fields` | Prioritizes best-scoring field; optional `tie_breaker` for others | A single field typically contains most relevant info |
| `most_fields` | Sums contributions from matching fields | Multiple representations of the same content complement each other |
| `cross_fields` | Searches term-by-term across fields with compatible analyzers | Person names or data split across fields where terms can reside in different fields |

`cross_fields` has term-centric semantics and is not simply a standard `dis_max`. You must examine analyzers, field grouping, and boosts. Do not choose based solely on the query type name; base your choice on how data is split across fields and your search goal.

## 11. Combining phrase match and regular match

A common strategy is prioritizing exact phrase matches in the name while still allowing matches on individual words in the description.

Example:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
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
      "tie_breaker": 0.15
    }
  }
}
```

Goals:

- Phrase matches in the name get priority scoring.
- Names containing relevant words out of order still have a chance to be found.
- Descriptions can provide supporting evidence.
- Secondary branches contribute only 15% when a document matches multiple branches.

### 11.1. Avoiding double-counting the same evidence

If both `match_phrase` and `match` on the same field match the exact same content, they are not two independent data sources. A small `tie_breaker` helps dampen secondary branch effects, though it does not solve every case of duplicate scoring by itself.

Try testing:

- Phrase query alone.
- Match query alone.
- Combining them via `dis_max` with factor `0`.
- Incrementally increasing the factor and comparing top-k.

If phrase matching is purely a boost signal, you can use a `bool` query with `match_phrase` as a dedicated boost signal rather than creating overlapping branches. Choose the clearest structure for your ranking goal.

## 12. Dis_max with synonyms and multiple analyzers

A product might be searched using its official name or synonyms:

- `"tai nghe"`.
- `"headphone"`.
- `"headset"`.

Sub-queries can be used for different representations:

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": {
              "query": "tai nghe bluetooth",
              "boost": 3
            }
          }
        },
        {
          "match": {
            "description": {
              "query": "headphones bluetooth",
              "boost": 1
            }
          }
        }
      ],
      "tie_breaker": 0.1
    }
  }
}
```

This illustrates multiple scoring sources. In production systems, consider synonym graphs/token filters and suitable analyzers before multiplying sub-queries. Synonyms can make queries more complex and alter how phrase matching behaves.

### 12.1. Multiple analyzers can produce incomparable scores

If two fields use different analyzers, the same query string can generate different token counts, positions, and term statistics. Scores across two sub-queries are not always intuitively comparable on equal footing.

For instance, a Vietnamese field with a custom analyzer and an English field using another analyzer. Sub-queries may match with different strengths due to tokenization, stopwords, stemming, and field length.

Before tuning `tie_breaker`, verify:

1. Actual analyzers using `_analyze`.
2. Terms indexed in each field.
3. Boosts on each sub-query.
4. Field lengths and term frequencies per field.
5. Sample queries with relevance judgments.

## 13. tie_breaker and content overlap between fields

This is one of the primary reasons for choosing an appropriate factor.

Suppose `name` is copied verbatim into `short_description` and `description`. When a user searches a phrase, all three fields match almost the exact same evidence. Summing full scores could reward a document three times merely because the same text appears in three places.

Conversely, if `description` adds genuinely distinct information beyond `name`, matching both may be a stronger relevance signal.

| Relationship between fields | Design guidance |
| --- | --- |
| Content nearly identical | Low `tie_breaker` or `0` |
| One primary field, others supporting | Small to moderate factor, measured on data |
| Multiple independent evidence sources | Higher factor may be appropriate |
| Fields are mandatory conditions | Use `bool.must`, not `dis_max` |
| Field is for filtering only | Put in `bool.filter` |

You cannot tell how independent two fields are just by reading the schema. Inspect actual data and how the ingestion pipeline populates the fields.

## 14. Score is a ranking signal, not a probability

`_score` is a relevance score computed by the query. It does not default to a 0-to-1 range and is not a probability that the document is correct.

With `dis_max`, scores are influenced by:

- Scores from each sub-query.
- Boosts inside each query.
- `tie_breaker`.
- Analyzers and tokenization.
- BM25 and term statistics.
- Field length, term frequency, and shard data.
- Other wrapper queries such as `function_score` or `constant_score`.

Therefore, avoid rules like "score > 10 means definitely relevant." If a business threshold is needed, calibrate it against an evaluation dataset and the actual data version.

### 14.1. Comparing scores across different queries

Scores from two different queries are not necessarily directly comparable. For example, query A targets one field while query B targets three fields with a tie-breaker. The score scale can differ depending on branch count and boosts.

If an application needs to merge results from independent queries or retrieval sources, a clearer ranking strategy is needed rather than arbitrarily adding scores.

## 15. Inspecting scores with the Explain API

To understand why a document received a specific score, use the Explain API:

```http
GET /products-dismax-lab/_explain/a
{
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

The Explain response shows:

- Which sub-queries the document matched.
- Scores of individual branches.
- Which branch had the highest score.
- The contribution from secondary branches.
- Scoring factors inside each sub-query.

Explain responses can be quite long. Focus on the score descriptions and subtree structure rather than only reading the final total.

### 15.1. explain in the Search API

You can enable `explain` for hits within a search request:

```http
POST /products-dismax-lab/_search
{
  "explain": true,
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

`explain` increases response size and processing cost. Enable it only when debugging a small result set, not by default on every production query.

## 16. Profile API and dis_max execution cost

`dis_max` does not eliminate the work of its sub-queries. If there are many sub-queries, each branch may need to analyze text, look up terms, compute scores, and combine results.

Use the Profile API in the lab:

```http
POST /products-dismax-lab/_search
{
  "profile": true,
  "query": {
    "dis_max": {
      "queries": [
        {
          "match": {
            "name": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "short_description": "tai nghe bluetooth"
          }
        },
        {
          "match": {
            "description": "tai nghe bluetooth"
          }
        }
      ],
      "tie_breaker": 0.2
    }
  }
}
```

Profile helps observe the query tree and shard execution time. It adds overhead and does not capture full end-to-end latency such as network, queuing, fetch, and serialization.

### 16.1. How does sub-query count affect performance?

If there are dozens of fields, each with multiple sub-queries such as match, phrase, fuzzy, or synonym expansions, the query tree can become large and CPU-intensive. Do not expand the field list just to "boost recall" without checking:

- Which fields actually contain useful data?
- Do multiple fields copy the same content?
- Are analyzers compatible?
- Can `multi_match` replace manually written queries?
- Can non-scoring conditions be moved to `filter`?

### 16.2. Monitoring search latency

Some observation APIs:

```http
GET /_nodes/stats/indices/search,thread_pool,jvm?pretty
GET /_cat/thread_pool/search?v
GET /_cat/nodes?v&h=name,cpu,heap.percent,ram.percent
```

Combine these with client-side p50/p95/p99 latency, Elasticsearch `took`, shard counts, GC, queues, and timeout rates. A query with low profile time can still be slow on the client due to network or system load.

## 17. Common mistakes when designing dis_max

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `tie_breaker = 1` by default | Fields with duplicate content may double-count scores | Start at 0 and increase based on evidence |
| Thinking `tie_breaker` decides how many branches must match | Confusing scoring with filtering conditions | Use `minimum_should_match` in `bool` when needed |
| Placing `dis_max` in `filter` expecting scores to change | Filter context ignores scoring | Put `dis_max` in query context |
| Using `dis_max` when all conditions are mandatory | Documents matching only one branch can still appear | Use `bool.must` |
| Using `bool.should` when only the highest score should count | Matching branches can sum all scores | Use `dis_max` |
| Increasing `tie_breaker` to compensate for poor field boosts | Ranking becomes hard to control | Tune boosts and sub-query quality |
| Multiplying too many similar fields | Scores inflate from duplicated content | Inspect ingest data and reduce branches |
| Comparing absolute scores across different queries | Wrong relevance conclusions | Use an evaluation set and compare rankings |
| Not checking analyzers | Branches match differently than expected | Use `_analyze` and inspect mappings |
| Enabling `explain`/`profile` on every request | Large responses and overhead | Enable only for diagnostics |
| Treating `tie_breaker` like a probability | Misinterpreting scores | Treat it as a score addition multiplier |
| Testing with only one query | Fails to detect ranking skew on other query groups | Build a representative evaluation query set |

## 18. Process for choosing tie_breaker

You can follow this process:

1. **Identify scoring sources:** list fields/sub-queries and the role of each source.
2. **Classify content:** which fields are primary, which are supporting, and which duplicate data.
3. **Establish a baseline:** run `dis_max` with `tie_breaker = 0`.
4. **Build an evaluation query set:** include queries matching name, description, multi-field, phrases, and non-matching cases.
5. **Define relevance judgments:** determine which documents are better matches according to business needs.
6. **Test small factors:** e.g., 0.1, 0.2, 0.3; these are experimental starting points, not universal recommendations.
7. **Compare top-k:** examine ordering, precision@k, recall@k, or nDCG if relevance labels exist.
8. **Inspect explain output:** verify which branches contribute to the score and why.
9. **Measure performance:** latency, CPU, heap, shards, and sub-query count.
10. **Deploy with observability:** track click-through/conversion rates or suitable evaluation signals, and roll back if ranking degrades.

### 18.1. Do not tune based on a single query

A factor that works well for product name queries may not work well for long descriptive queries. Queries with common words, rare words, multiple words, or synonyms generate different score profiles.

The evaluation set should cover real-world scenarios and diverse query groups. If the system is multilingual, include samples for each language/analyzer.

### 18.2. Score changes can alter ranking even when hits stay the same

`tie_breaker` usually does not change whether a document matches at least one sub-query. However, it can change the order of hits.

Therefore, verify two aspects separately:

- **Recall/document set:** which documents are returned?
- **Ranking:** which documents come first and why?

A ranking change may not change the hit count yet still strongly impact user experience.

## 19. Java and Spring Data Elasticsearch integration

In Java, compound queries can be built using the Elasticsearch Java API Client or Spring Data Elasticsearch. Builder syntax depends on the library version; the idea is to create a list of sub-queries and place them inside `dis_max` with `tie_breaker`.

Pseudocode:

```java
// Pseudocode: specific builder/API depends on the client version.
Query nameQuery = matchQuery("name", userText, 3.0);
Query shortDescriptionQuery =
    matchQuery("short_description", userText, 1.5);
Query descriptionQuery =
    matchQuery("description", userText, 1.0);

Query relevanceQuery = disMaxQuery(
    List.of(
        nameQuery,
        shortDescriptionQuery,
        descriptionQuery
    ),
    0.2
);

// Combine the scoring query with business filters.
Query finalQuery = boolQuery()
    .must(relevanceQuery)
    .filter(termQuery("category", "audio"));
```

This is pseudocode describing structure, not an out-of-the-box API to copy verbatim. When implementing:

- Use the exact query builders of your Elasticsearch Java API Client or Spring Data version.
- Verify field mappings and analyzers before constructing queries.
- Apply boosts on the proper fields/queries.
- Pass `tie_breaker` only on queries that support it.
- Never manually concatenate JSON/query strings from user input.
- Check response scores and shard errors.
- Measure latency and ranking on representative data.

### 19.1. Manage tie_breaker as controlled configuration

Do not let the frontend pass an arbitrary factor. Manage the factor in backend configuration per use case, for example:

- Product search: low factor if name and description may overlap.
- Document search: moderate factor if title and body are complementary evidence sources.
- Code/SKU lookup: typically uses exact/prefix matching rather than multiple text-scoring sources.

Concrete values must be evaluated on real query sets. When changing a factor, version the configuration so results can be compared and rolled back.

## 20. Comprehensive lab

This lab uses the `products-dismax-lab` index created in section 5.

### Exercise A — Baseline with tie_breaker equal to 0

```http
POST /products-dismax-lab/_search
{
  "query": {
    "dis_max": {
      "queries": [
        { "match": { "name": "tai nghe bluetooth" } },
        { "match": { "short_description": "tai nghe bluetooth" } },
        { "match": { "description": "tai nghe bluetooth" } }
      ],
      "tie_breaker": 0
    }
  }
}
```

Record top hits and scores. Identify which field was the best-matching source for each document.

### Exercise B — Test factors 0.2 and 0.5

Re-run the same query with `tie_breaker = 0.2` and `tie_breaker = 0.5`. Record:

- Did the document set change?
- How did the top 3 ranking change?
- Were documents matching multiple fields promoted?
- Was any document promoted solely due to duplicated content?

Do not fill in guessed scores; record actual responses from the cluster.

### Exercise C — Compare with bool.should

Write the same three sub-queries inside `bool.should` and set `minimum_should_match: 1`. Compare the ranking against `dis_max` at factors 0, 0.2, and 1.

Explain why `bool.should` has no `tie_breaker` parameter and why scores can differ.

### Exercise D — Vary field boosts

Set boost on `name` to 3, `short_description` to 1.5, and `description` to 1. Test factors 0.1 and 0.3. Document the individual effect of boosts compared to `tie_breaker`.

### Exercise E — Combine with filters

Put `dis_max` inside `bool.must`, adding a category `audio` filter and a price range filter. Verify that documents outside the category or over the price limit are excluded regardless of high text scores.

### Exercise F — Explain a document

Run `_explain` on a document matching multiple fields. Find each branch's score and verify the combination formula. Then test a document matching only one branch.

### Exercise G — Compare multi_match

Run `multi_match` with type `best_fields` (with `tie_breaker`) and type `most_fields` on the corresponding fields. Note differences in top hits, scores, and the semantics of each type.

### Exercise H — Record evaluation results

| Configuration | Top 1 | Top 2 | Top 3 | Hit set | Relevance notes |
| --- | --- | --- | --- | --- | --- |
| `dis_max`, tie = 0 | … | … | … | … | … |
| `dis_max`, tie = 0.2 | … | … | … | … | … |
| `dis_max`, tie = 0.5 | … | … | … | … | … |
| `dis_max`, tie = 1 | … | … | … | … | … |
| `bool.should` | … | … | … | … | … |
| `best_fields` | … | … | … | … | … |
| `most_fields` | … | … | … | … | … |

Record the Elasticsearch version, mapping, analyzer, document count, and query text so results are reproducible.

## 21. Self-check questions

1. Does `dis_max` require all sub-queries to match or only one sub-query?
2. What components make up the `dis_max` score formula?
3. What does `tie_breaker = 0` mean?
4. How does `tie_breaker = 1` differ from `tie_breaker = 0`?
5. Why does `tie_breaker` not change whether a document matches or not?
6. How does `dis_max` differ from `bool.should` in how scores are added?
7. What problem does `minimum_should_match` solve?
8. When should `dis_max` be used instead of `bool.should`?
9. Why can fields with duplicate content cause scores to be double-counted?
10. How do `boost` and `tie_breaker` differ?
11. Why shouldn't `dis_max` be placed in `filter` if scores need to affect ranking?
12. How is `multi_match` type `best_fields` related to `dis_max`?
13. What kind of data does `most_fields` suit?
14. How does `cross_fields` differ from `best_fields` in handling keywords across fields?
15. How does the Explain API help investigate scores?
16. Why shouldn't `_score` be treated as a probability?
17. What types of queries should be in an evaluation set for tuning `tie_breaker`?
18. How do you distinguish a change in hit set from a change in ranking?

**Key takeaways:** `dis_max` selects the best score among matching sub-queries and adds `tie_breaker` times the sum of scores from the remaining branches. A factor of 0 prioritizes only the best branch; a higher factor rewards supporting evidence. Use `dis_max` when multiple fields serve as alternative or supporting sources for the same search intent, use `bool.should` when you want independent signals summed, and use `filter` for mandatory conditions that need no scoring. Tune using an evaluation query set, inspect with the Explain API, and measure performance rather than guessing factors intuitively.
