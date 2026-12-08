# Rank Feature and Static Signals for Ranking

## Lesson Objectives

In the **Scoring and Ranking** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module, a query may find the right relevant documents, yet the display order still does not match product goals. Beyond textual matching, applications often need to factor in relatively stable signals attached to documents, such as popularity, editorial quality, source authority, or a precomputed freshness score.

Elasticsearch provides the **`rank_feature`** and **`rank_features`** field types, along with the **`rank_feature`** query, to store and leverage numeric signals specifically for relevance scoring.

After this lesson, you will be able to:

1. Explain the role of static ranking signals and distinguish them from mandatory filter conditions or dynamic personalization signals.
2. Distinguish `rank_feature` (a single numeric signal) and `rank_features` (multiple named signals in one field) mappings.
3. Declare positive signals and signals where lower values are preferred via `positive_score_impact`.
4. Use the `rank_feature` query with `saturation`, `log`, and `sigmoid` functions.
5. Place static signals inside `bool.should` to adjust rankings without excluding documents simply for lacking an optional signal.
6. Understand how boosts, BM25, and multiple signals combine into `_score`.
7. Inspect results using `_explain`, benchmark datasets, and ranking evaluation metrics.
8. Choose how to store, update, and operate signals in Java/Spring Data Elasticsearch applications.

This lesson uses the Elasticsearch REST API in Kibana Dev Tools. Query names, mappings, and parameters should be verified against your actual cluster version; the examples below use standard Elasticsearch components.

## 1. From Search Results to Appropriate Ranking

Suppose a user searches for `Elasticsearch`. An index has four relevant articles:

- Article A: foundational content, widely read and editorially verified.
- Article B: hands-on content, fewer reads yet high editorial quality.
- Article C: advanced content, moderate popularity.
- Article D: old content, unverified and rarely read.

A full-text query can find all four articles. BM25 and content-related factors help rank by term match degree. However, the product may want to prioritize verified articles or those with strong popularity signals, as long as those signals do not overwhelm query relevance.

A ranking model might combine:

```text
Content search score
        +
Popularity signal
        +
Editorial quality signal
        +
Source authority signal
        ↓
Final ranking
```

This is a conceptual model. Elasticsearch does not inherently understand the business meaning of numeric fields; the application must define signals, normalize values, and choose how to incorporate them into scoring.

### 1.1. What Is a Static Signal?

In this lesson, a **static signal** is a value attached to a document that remains relatively stable over a period of time, precomputed or updated periodically. Examples:

| Signal | Example Value | Interpretation |
|---|---:|---|
| `popularity` | 90 | Aggregated content popularity |
| `editorial_quality` | 8 | Quality score assigned by editorial review |
| `source_authority` | 6 | Trustworthiness of the source |
| `engagement_score` | 15 | Aggregated engagement signal |
| `freshness_score` | 4.2 | Precomputed freshness score from publication time |
| `url_length` | 18 | URL length; in some systems lower values are preferred |

Static signals are typically stored inside the document and do not depend directly on who is searching. They differ from dynamic signals such as user location, device, personal history, or session context.

### 1.2. A Ranking Signal Is Not an Eligibility Condition

You must distinguish two kinds of logic:

- **Eligibility / hard constraint:** whether a document is allowed to appear—for example, tenant, access permissions, `published` status, or hidden products. Use `filter` or an appropriate security mechanism.
- **Ranking signal:** among eligible documents, which should rank higher. Use scoring queries such as `rank_feature`.

For instance, a `draft` document must not appear to end users. Do not merely assign a low quality score hoping it falls to the bottom of the page; exclude it via filters or access policies. Conversely, low popularity is usually not a reason to exclude a document; it is merely a ranking signal.

## 2. Rank Feature and Rank Features

### 2.1. `rank_feature` — One Numeric Signal Per Field

If each signal has its own field, the mapping can be declared as:

```json
{
  "mappings": {
    "properties": {
      "popularity_rank": {
        "type": "rank_feature"
      },
      "editorial_rank": {
        "type": "rank_feature"
      },
      "url_length_rank": {
        "type": "rank_feature",
        "positive_score_impact": false
      }
    }
  }
}
```

Meaning:

- `popularity_rank`: higher values benefit the score under the default configuration.
- `editorial_rank`: an independent quality signal.
- `url_length_rank`: lower values are preferred because `positive_score_impact` is `false`.

A `rank_feature` field is optimized for ranking queries, not as a general-purpose numeric field for arbitrary operations. If the application also needs sorting, range queries, or aggregations on the raw value, store a regular numeric field alongside it.

### 2.2. `rank_features` — Multiple Named Signals in One Field

If each document carries many different features, you can use a `rank_features` object:

```json
{
  "mappings": {
    "properties": {
      "ranking_signals": {
        "type": "rank_features"
      }
    }
  }
}
```

Document:

```json
{
  "title": "Elasticsearch thực hành",
  "ranking_signals": {
    "popularity": 42,
    "editorial_quality": 8,
    "source_authority": 5
  }
}
```

Each key in the object represents a feature. You can query individual features by full path, e.g., `ranking_signals.popularity`.

### 2.3. When to Use Each Type?

| Criterion | `rank_feature` | `rank_features` |
|---|---|---|
| Signal count | One signal per field | Multiple named signals in one object |
| Mapping | Dedicated field | One object field holding a feature map |
| Query | `rank_feature` with field name | `rank_feature` with path to feature |
| Schema readability | Clear when signals are few and fixed | Compact when many signals belong to one group |
| Operations | Each signal has its own field | Signals grouped under one field |

Neither option fits every schema. If signals have different owners, update cadences, or policies, separate fields can be easier to govern. If signals form a standardized named set, `rank_features` keeps the mapping cleaner.

### 2.4. Values Must Be Positive

`rank_feature` and `rank_features` are designed for positive numeric values. Zero or negative values are not indexed as valid features for ranking queries.

Therefore:

- A popularity value of 0 can be represented by **omitting the feature**; ranking queries receive no contribution from that feature.
- Do not store negative values to express “negative impact”; use `positive_score_impact: false` on a positive quantity where lower values are preferred, or transform the data into a meaningful positive feature.
- If you need to distinguish “no data yet” from “score of 0,” store an additional regular status/business field.
- Validate ingestion pipelines to avoid accidentally sending 0, negative numbers, `null`, or invalid types.

Do not insert tiny dummy values just to force a feature to exist if doing so distorts semantics or introduces score noise.

## 3. Rank Feature Query

### 3.1. Basic Syntax

The `rank_feature` query targets a field with an appropriate mapping:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank"
    }
  }
}
```

This query finds documents with the feature indexed and computes scores using the feature value and the query's default ranking function.

To combine with full-text search, usually place this query inside `bool.should` so the feature adds score for documents that already match content.

### 3.2. Querying `rank_features` by Feature Name

With a `ranking_signals` mapping of type `rank_features`, query a specific feature:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "ranking_signals.popularity"
    }
  }
}
```

The field name must point to a feature inside the object. If a document lacks the `popularity` key or its value was not indexed, this query produces no hit when used standalone.

When placed inside an optional `should` clause of a `bool` query that has `must`/`filter`, a document missing the feature can still be returned via the mandatory clauses; it simply receives no score contribution from the missing feature.

### 3.3. The Query Must Run in Scoring Context

`rank_feature` is designed to influence relevance scores. If placed inside `filter` or another filter context, its score is ignored and the ranking goal is defeated.

Appropriate structure example:

```json
{
  "bool": {
    "must": [
      { "match": { "title": "Elasticsearch" } }
    ],
    "filter": [
      { "term": { "status": "published" } }
    ],
    "should": [
      { "rank_feature": { "field": "popularity_rank" } }
    ],
    "minimum_should_match": 0
  }
}
```

Documents must match `title` and `status`. Popularity only boosts scores; it does not become a mandatory requirement.

## 4. Scoring Functions for Rank Feature

Raw features often have skewed distributions: a few documents have huge values while most have small values. Using raw values directly as scores can allow a handful of documents to overwhelm relevance signals. The `rank_feature` query supports transformation functions to shape score growth.

### 4.1. Saturation

The `saturation` function increases the score as the feature grows, with diminishing returns. For a positive feature `S` and pivot `P`, the basic form is:

\[
f(S)=\frac{S}{S+P}
\]

When `S = P`, the function equals 0.5. As `S` grows much larger than `P`, the score approaches an upper bound rather than growing indefinitely.

Example:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "saturation": {
        "pivot": 10
      },
      "boost": 1.5
    }
  }
}
```

`pivot: 10` defines the scale at which the signal begins to saturate. `boost` adjusts the query's contribution weight. Choose `pivot` according to the actual feature distribution rather than picking an arbitrary number.

| Feature `S` | Pivot `P` | Approximate Saturation |
|---:|---:|---:|
| 1 | 10 | 0.091 |
| 5 | 10 | 0.333 |
| 10 | 10 | 0.500 |
| 30 | 10 | 0.750 |
| 90 | 10 | 0.900 |

The table illustrates function values, not the final `_score` of a `bool` query. Final scores depend on boosts, other queries, and combination rules.

### 4.2. Log

The `log` function grows logarithmically, reducing the marginal impact of very large feature values compared to raw values. Example:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "log": {
        "scaling_factor": 1
      }
    }
  }
}
```

`scaling_factor` adjusts the transformation scale. Pick `scaling_factor` based on feature distribution and ranking evaluation; do not assume the same value produces appropriate scores for every corpus.

### 4.3. Sigmoid

`sigmoid` creates an S-shaped growth curve with tunable transition point and slope:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "sigmoid": {
        "pivot": 10,
        "exponent": 0.6
      },
      "boost": 1.2
    }
  }
}
```

- `pivot` locates the feature region where the curve transitions.
- `exponent` adjusts the shape/steepness of the curve.
- `boost` scales the query's weight in the combined score.

Use `sigmoid` when you want more flexible shaping than basic `saturation`. Always verify your Elasticsearch version and query validation for supported parameters.

### 4.4. Choosing a Function by Signal Distribution

| Distribution / Need | Function to Try | Reason |
|---|---|---|
| Higher values help with diminishing returns | Saturation | Prevents one huge feature from dominating |
| Heavily skewed distribution, long tail | Log | Compresses gaps in the high-value range |
| Need control over transition region and slope | Sigmoid | Tunes scoring curve shape |
| Signal where lower values are preferred | Pair `positive_score_impact: false` with an appropriate function | Reverses the feature's direction of impact |

No function automatically produces good ranking. Functions only transform signals; quality depends on data, semantics, and tested weights.

## 5. Signals with Positive and Negative Impact

### 5.1. Default: Higher Values Help

With mapping:

```json
{
  "popularity_rank": {
    "type": "rank_feature"
  }
}
```

Elasticsearch treats higher values as having a positive impact on score. For example, popularity 90 tends to contribute more points than popularity 10 under the same scoring function.

### 5.2. Lower Values Preferred

Some features have an inverse meaning: smaller values are better. For example, longer URLs might be less convenient in a particular system. You can declare:

```json
{
  "url_length_rank": {
    "type": "rank_feature",
    "positive_score_impact": false
  }
}
```

Query:

```http
GET /articles/_search
{
  "query": {
    "rank_feature": {
      "field": "url_length_rank",
      "saturation": {
        "pivot": 20
      }
    }
  }
}
```

`positive_score_impact: false` indicates the feature has an inverse effect on score: lower values are favored. Values must still be positive; never insert negative numbers to represent negative impact.

This is an example signal. In many products, URL length is not meaningful enough to affect relevance; only use it with evidence from search evaluation.

### 5.3. Do Not Turn Mandatory Constraints into Negative Signals

Example of out-of-stock products:

- If out-of-stock products **must not appear**, use an `in_stock: true` filter.
- If out-of-stock products may still appear but rank lower, design a dedicated availability signal while protecting UX and business rules.
- If products are restricted from sale, do not merely lower their score; enforce the appropriate exclusion/authorization conditions.

A feature score is not an eligibility control mechanism.

## 6. Combining Rank Feature with BM25 via Bool Query

### 6.1. Match Content First, Boost with Signals

Example:

```http
GET /articles/_search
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
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            },
            "boost": 1.5
          }
        },
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            },
            "boost": 0.8
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Interpretation:

- `must` finds articles whose title relates to Elasticsearch; the full-text query contributes score.
- `filter` allows only `published` status.
- `should` adds score from popularity and editorial quality.
- `minimum_should_match: 0` makes explicit that both signals are optional; documents lacking a feature can still appear if they satisfy `must`/`filter`.

In this structure, `rank_feature` adjusts rankings within the eligible set. It is not used to replace content relevance.

### 6.2. Why Place `rank_feature` in `should`?

If you place a `rank_feature` query in `must`, documents lacking that feature may fail to match and be excluded. That is usually undesirable when the feature is only an optional signal.

Examples:
- Older documents without a `popularity` field yet.
- A new source without an editorial score yet.
- Certain document types where a specific feature does not apply.

Placing features in `should` with minimum 0 ensures missing features do not automatically drop documents. Documents with the feature get extra score; documents missing it can still match mandatory clauses.

### 6.3. Default `should` Rules

If a `bool` query has `must` or `filter` along with `should`, and `minimum_should_match` is omitted, it defaults to 0. When `bool` has only `should`, the default is 1.

Even knowing this rule, declare it explicitly:

- `minimum_should_match: 0` if only boosting scores.
- `minimum_should_match: 1` if at least one feature/branch must match.
- Higher values if business logic requires a minimum number of signals.

Do not let adding a future `filter` accidentally change the semantics of `should`.

### 6.4. Multiple Signals Contributing Together

When multiple `rank_feature` queries match inside `should`, their scoring contributions combine into the `bool` score alongside other scoring queries. Do not assume feature values are added directly to BM25 in raw form; each query has its own transformation function and boost.

You must balance score sources:

- BM25 varies by title length, term frequency, and corpus.
- Popularity may have a strongly skewed distribution.
- Editorial scores may sit on a small scale.
- Source authority may update infrequently.

Use `_explain` to inspect actual contributions and evaluate rankings across a representative query set.

## 7. Rank Feature vs. Other Score Adjustment Approaches

### 7.1. Comparing with `field_value_factor`

`field_value_factor` inside `function_score` can use ordinary numeric fields to transform values and influence scores. It fits when the application needs to reuse existing numeric fields with doc values or needs other modifiers.

`rank_feature` is built specifically for positive ranking features and uses storage/query structures optimized for this purpose. If a feature is primarily used to boost relevance, it is often worth considering.

### 7.2. Comparing with `script_score`

`script_score` can express more customized formulas combining multiple fields or complex logic. In return, script scoring can consume significant resources and needs tight control.

Choose the tool based on complexity:

| Need | Suitable Tool |
|---|---|
| One positive feature dedicated to ranking | `rank_feature` |
| Multiple named positive features in one object | `rank_features` + `rank_feature` query |
| Existing numeric field needing standard modifiers | `function_score` + `field_value_factor` |
| Custom formula with multiple computations | `script_score` after cost evaluation |
| Mandatory inclusion/exclusion constraints | `bool.filter` / `must_not`, not scoring functions |

Do not move every ranking problem to scripts just because writing a formula feels easy. Start with specialized mechanisms, increasing customization only when backed by measurable needs.

### 7.3. Rank Feature Does Not Replace Field Sorting

If the application needs sorting **strictly by raw value**, such as popularity descending, sorting on an ordinary numeric field may be more appropriate. `rank_feature` turns values into scores, combines them with other queries, and is not a raw-value sort.

If you need both:
- Store `popularity_rank` as `rank_feature` for scoring.
- Store `popularity_value` as `long` or an appropriate numeric type for sorting, range filters, and aggregations.

The trade-off is storing data twice; update pipelines must keep both fields synchronized.

## 8. Designing and Governing Static Signals

### 8.1. Define Semantics Before Picking a Scale

Do not create a `quality_score` field without a definition. Document clearly:

- What the signal measures.
- What high/low values mean.
- Valid value range.
- Data source and computation method.
- Update cadence.
- Which documents may lack the signal.
- Business owner.
- When the signal should be reset or retired.

For example, `popularity_rank` might be an aggregated score of 30-day reads adjusted by content type. That is a product-specific definition, not a built-in Elasticsearch metric.

### 8.2. Normalization and Outlier Control

If popularity ranges from 1 to 10,000,000 while editorial quality ranges from 1 to 10, do not apply the same function and pivot without checking distributions.

Typical steps required:

1. Analyze histograms/percentiles of each feature.
2. Identify outliers and clipping/normalization strategies.
3. Choose `pivot` or `scaling_factor` according to the feature's scale.
4. Inspect documents with extreme values.
5. Check score contributions via `_explain`.
6. Measure rankings with real queries and relevance labels.

Saturation reduces outlier impact, but does not replace understanding the data distribution.

### 8.3. Freshness Is a Time-Dependent Signal

Do not feed large epoch timestamps directly into `rank_feature` thinking “newer is larger.” Current timestamps can be vastly larger than `pivot`, causing the function to saturate nearly identically for all documents.

Instead, you can:
- Precompute a positive `freshness_score` from document age and refresh it periodically.
- Use a decay function if freshness must be computed relative to query time.
- Use `range`/filters if overly old documents are no longer eligible to appear.

If freshness must react in real time, precomputed signals can go stale. Choose a strategy matching the required freshness precision.

### 8.4. Missing Signals and Incomplete Data

When a document lacks a feature:
- A standalone `rank_feature` query produces no hit for that document.
- Inside an optional `bool.should`, the document can still be returned via `must`/`filter` while receiving no score contribution from that feature.
- If missing features indicate a data error, run a backfill or dedicated quality check.

Do not assume a missing feature equals 0 in every context. If business logic must distinguish “no data” from “genuinely low score,” store an explicit status field.

### 8.5. Updating Features

Static signals can be updated via the Index/Update API or ingest/batch pipelines. Example updating popularity:

```http
POST /articles/_update/a01
{
  "doc": {
    "popularity_rank": 42,
    "popularity_value": 42
  }
}
```

If using `rank_features`:

```http
POST /articles/_update/a01
{
  "doc": {
    "ranking_signals": {
      "popularity": 42,
      "editorial_quality": 8
    }
  }
}
```

With object features, verify the merge/replace semantics of update operations in your client and version; if you need to update one key while preserving others, inspect the document afterward to ensure you do not accidentally overwrite the whole object. You can use scripted updates or rebuild the full object per application policy.

Bulk updates must consider the Bulk API, refresh cadence, and visibility delay in search. Document changes remain subject to near-real-time visibility.

## 9. Hands-On Lab: Comparing BM25 Baseline and Rank Feature

This lab uses Kibana Dev Tools Console. The dedicated index is `es-lab-rank-feature-005`. Before creating it:

```http
HEAD /es-lab-rank-feature-005
```

If the index already exists, pick a new name and update it consistently across all requests. Do not delete or overwrite indices holding other data.

### 9.1. Create the Mapping

```http
PUT /es-lab-rank-feature-005
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "popularity_rank": {
        "type": "rank_feature"
      },
      "editorial_rank": {
        "type": "rank_feature"
      },
      "url_length_rank": {
        "type": "rank_feature",
        "positive_score_impact": false
      },
      "ranking_signals": {
        "type": "rank_features"
      },
      "popularity_value": {
        "type": "long"
      }
    }
  }
}
```

The mapping includes:

- Two positive `rank_feature` fields: popularity and editorial.
- One inverse `rank_feature` field: URL length.
- One `rank_features` object holding multiple features.
- One ordinary numeric field `popularity_value` to illustrate sorting/aggregations if needed.

Check the mapping:

```http
GET /es-lab-rank-feature-005/_mapping
```

### 9.2. Ingest Six Benchmark Documents

```http
POST /es-lab-rank-feature-005/_bulk
{"index":{"_id":"d01"}}
{"title":"Elasticsearch căn bản","category":"search","status":"published","popularity_rank":90,"editorial_rank":8,"url_length_rank":12,"ranking_signals":{"popularity":90,"editorial_quality":8,"source_authority":5},"popularity_value":90}
{"index":{"_id":"d02"}}
{"title":"Elasticsearch thực hành","category":"search","status":"published","popularity_rank":25,"editorial_rank":9,"url_length_rank":18,"ranking_signals":{"popularity":25,"editorial_quality":9,"source_authority":7},"popularity_value":25}
{"index":{"_id":"d03"}}
{"title":"Elasticsearch nâng cao","category":"search","status":"published","popularity_rank":60,"editorial_rank":4,"url_length_rank":10,"ranking_signals":{"popularity":60,"editorial_quality":4,"source_authority":6},"popularity_value":60}
{"index":{"_id":"d04"}}
{"title":"Elasticsearch tài liệu lưu trữ","category":"search","status":"archived","popularity_rank":200,"editorial_rank":10,"url_length_rank":8,"ranking_signals":{"popularity":200,"editorial_quality":10,"source_authority":10},"popularity_value":200}
{"index":{"_id":"d05"}}
{"title":"Java và Spring Data","category":"application","status":"published","popularity_rank":100,"editorial_rank":7,"url_length_rank":14,"ranking_signals":{"popularity":100,"editorial_quality":7,"source_authority":5},"popularity_value":100}
{"index":{"_id":"d06"}}
{"title":"Elasticsearch Vector Search","category":"search","status":"published","popularity_rank":5,"editorial_rank":10,"url_length_rank":22,"ranking_signals":{"popularity":5,"editorial_quality":10,"source_authority":8},"popularity_value":5}
```

Dataset design:

- `d01`: high popularity, decent editorial score.
- `d02`: moderate popularity, high editorial score.
- `d03`: decent popularity, lower editorial score.
- `d04`: very high popularity but `archived`; must be excluded by filter.
- `d05`: high popularity but unrelated to the title query.
- `d06`: low popularity but high editorial score.

All features in the example are positive. `d04` is included to prove ranking signals do not override status constraints.

Verify the Bulk response has `errors: false` and six succeeded items. Then refresh:

```http
POST /es-lab-rank-feature-005/_refresh
GET /es-lab-rank-feature-005/_count
```

Expect `count: 6`.

### 9.3. T01 — Baseline Using Only BM25 and Status Filter

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "status", "popularity_value"],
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
            "status": "published"
          }
        }
      ]
    }
  }
}
```

Expected IDs: **`d01`, `d02`, `d03`, `d06`**. `d04` is excluded as archived; `d05` does not match `title`.

Do not hardcode the baseline order in the lesson because BM25 depends on term statistics and actual content. Record your cluster's actual order as the baseline for before/after comparison.

### 9.4. T02 — Rank Feature as Secondary Signals in `should`

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "status", "popularity_value"],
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
            "status": "published"
          }
        }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            },
            "boost": 1.5
          }
        },
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            },
            "boost": 0.8
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

Expected set remains **`d01`, `d02`, `d03`, `d06`**. `rank_feature` changes scores without changing eligibility because it sits inside an optional `should`.

Observe `_score` and compare with T01. The final order combines BM25 and features; do not assume the highest-popularity document always ranks first if text relevance and editorial signals differ.

### 9.5. T03 — Isolating Popularity to Observe Feature-Driven Order

To see one signal's effect clearly, run a query using only `rank_feature` for scoring and a `published` filter:

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "popularity_value"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs by descending score: **`d01`, `d03`, `d02`, `d06`**. Since only the popularity feature determines scores in this group and saturation increases monotonically for positive values, the order reflects popularity values 90, 60, 25, 5.

This is an isolation test to understand the feature; production queries normally combine text relevance, filters, and other signals.

### 9.6. T04 — Prioritizing Editorial Quality

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "editorial_rank"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs by descending score: **`d06`, `d02`, `d01`, `d03`** because editorial values are 10, 9, 8, 4 respectively. The query illustrates how swapping features changes priority without altering the eligible document set.

### 9.7. T05 — Negative-Impact Feature: Lower Values Preferred

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "url_length_rank"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "url_length_rank",
            "saturation": {
              "pivot": 20
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs by descending score: **`d03`, `d01`, `d02`, `d06`**, because URL lengths are 10, 12, 18, 22 and the mapping specifies `positive_score_impact: false`.

This shows feature values remain positive while scoring impact is inverted according to the declared semantics.

### 9.8. T06 — Querying a Feature Inside `rank_features`

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "ranking_signals"],
  "query": {
    "bool": {
      "must": [
        {
          "rank_feature": {
            "field": "ranking_signals.popularity",
            "saturation": {
              "pivot": 10
            }
          }
        }
      ],
      "filter": [
        {
          "term": {
            "status": "published"
          }
        },
        {
          "term": {
            "category": "search"
          }
        }
      ]
    }
  },
  "sort": [
    { "_score": "desc" },
    { "_id": "asc" }
  ]
}
```

Expected IDs: **`d01`, `d03`, `d02`, `d06`**. This is the same popularity signal stored under `ranking_signals.popularity` instead of a dedicated field.

### 9.9. T07 — Missing Feature Does Not Exclude Documents When Placed in `should`

To demonstrate optional features, index a new document lacking `editorial_rank` while still `published` with a matching title. In the lab environment, create document `d07`:

```http
PUT /es-lab-rank-feature-005/_doc/d07
{
  "title": "Elasticsearch ghi chú bổ sung",
  "category": "search",
  "status": "published",
  "popularity_rank": 12,
  "url_length_rank": 16,
  "ranking_signals": {
    "popularity": 12
  },
  "popularity_value": 12
}
```

After refreshing, run the query:

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "editorial_rank"],
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "editorial_rank",
            "saturation": {
              "pivot": 5
            }
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

`d07` can still appear because it satisfies `must`/`filter`; it simply receives no score contribution from `editorial_rank`. Moving that `rank_feature` into `must` would prevent documents lacking the feature from satisfying the sub-query.

### 9.10. T08 — Comparing Raw Value Sort with Feature Scoring

If you need to sort strictly by raw popularity, use a regular numeric field:

```http
POST /es-lab-rank-feature-005/_search
{
  "size": 10,
  "_source": ["title", "popularity_value"],
  "query": {
    "term": {
      "status": "published"
    }
  },
  "sort": [
    { "popularity_value": "desc" },
    { "_id": "asc" }
  ]
}
```

This sorts by `popularity_value`, not `rank_feature` scoring. It does not add popularity to BM25; sorting strictly orders by raw values as specified.

If the goal is combining text relevance and popularity, use `rank_feature` in scoring. If the goal is absolute ordering by popularity values, use numeric sorting. The two behaviors have different semantics.

## 10. Comparing Results and Evaluating Ranking

### 10.1. Expected IDs and Order

| Test | Query | Expected Set/Order |
|---|---|---|
| T01 | BM25 baseline + status published | `d01, d02, d03, d06`; record order from cluster |
| T02 | BM25 + popularity + editorial in `should` | Same set `d01, d02, d03, d06`; order by actual score |
| T03 | Popularity `rank_feature` only | `d01, d03, d02, d06` |
| T04 | Editorial `rank_feature` only | `d06, d02, d01, d03` |
| T05 | Negative impact of URL length | `d03, d01, d02, d06` |
| T06 | `rank_features.popularity` | `d01, d03, d02, d06` |
| T07 | Missing editorial feature in optional `should` | `d07` still allowed to appear |
| T08 | Raw `popularity_value` sort | Ordered by raw number, not score |

T01/T02 do not have a hardcoded order listed because combined scores depend on BM25 and weights. In a test environment, record the actual baseline order and then compare rankings after adding signals. Do not invent an expected order arbitrarily without relevance labels.

### 10.2. Offline Evaluation

An evaluation query set should include:

- Queries representing search intents.
- Candidate document sets.
- Relevance labels judged by business/editorial teams.
- Baseline rankings prior to adding features.
- Rankings after adding each feature and after combining them.
- Edge cases with missing features, extreme highs/lows, and old data.

Metrics you can use:

| Metric | Meaning |
|---|---|
| Precision@K | Fraction of relevant results in the top K |
| Recall@K | How many relevant documents are found in the top K |
| MRR | Position of the first correct result |
| nDCG@K | Ranking quality accounting for relevance grades |
| Zero-result rate | Share of queries returning zero results |
| Latency p95/p99 | Tail latency of the distribution |

A popularity signal might improve CTR yet reduce nDCG if it pushes popular but less relevant content upward. Therefore, do not optimize a single behavioral metric in isolation.

### 10.3. Search Explain

Use `explain` to inspect `rank_feature` contributions:

```http
POST /es-lab-rank-feature-005/_search
{
  "explain": true,
  "query": {
    "bool": {
      "must": [
        { "match": { "title": "Elasticsearch" } }
      ],
      "filter": [
        { "term": { "status": "published" } }
      ],
      "should": [
        {
          "rank_feature": {
            "field": "popularity_rank",
            "saturation": {
              "pivot": 10
            },
            "boost": 1.5
          }
        }
      ],
      "minimum_should_match": 0
    }
  }
}
```

In the explanation, inspect contributions from the full-text query and `rank_feature`. Internal explanation strings can change across versions; use them for diagnosis, not as a hard-parsed application contract.

### 10.4. Profile API and Optimization

The `rank_feature` query is designed for efficient ranking. Elasticsearch can optimize away hits that are no longer competitive for the top results when sorting by score, under suitable conditions such as not requiring an exact total hit count. When `track_total_hits: true` is enabled, some non-competitive hit skipping optimizations may no longer apply.

You can inspect:

```http
POST /es-lab-rank-feature-005/_search
{
  "profile": true,
  "track_total_hits": false,
  "query": {
    "rank_feature": {
      "field": "popularity_rank",
      "saturation": {
        "pivot": 10
      }
    }
  }
}
```

Profile adds overhead and should only be used during investigation. Do not extrapolate production latency from a six-document lab index.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `rank_feature` for mandatory conditions | Documents lacking the feature may be dropped or misranked | Use filters for eligibility |
| Putting `rank_feature` inside `filter` | Score contribution is ignored | Place in `must`/`should` per intent |
| Using 0 or negative values | Values are not indexed as valid features | Normalize to positive numbers or omit intentionally |
| Picking `pivot` without distribution analysis | Signal too weak or saturates too early | Inspect percentiles/histograms and benchmark |
| Popularity overwhelms relevance | Popular yet irrelevant content ranks high | Lower boost, change function, check nDCG/Precision@K |
| Mixing multiple unscaled features | One feature dominates the rest | Normalize, clip, and tune boosts |
| Using raw timestamps for freshness | Huge values saturate the function | Compute a freshness score or use decay functions |
| Need sorting yet only store `rank_feature` | No numeric field suitable for raw sort/aggregation | Store an ordinary numeric field too |
| Out-of-sync feature data | Scores diverge across related fields | Update via a controlled pipeline |
| Stale features with no refresh cadence | Rankings reflect outdated behavior | Backfill/recompute and monitor data age |
| Using features instead of access control | Unauthorized documents can still appear | Enforce mandatory server-side security/filters |
| No baseline | Cannot tell whether ranking improved | Save baselines and benchmark query sets |

## 12. Static Signal Implementation Workflow

A practical workflow can follow these steps:

```mermaid
flowchart TD
    A["Define ranking goals"] --> B["Define signals and data sources"]
    B --> C["Analyze distributions, normalize positive values"]
    C --> D["Design rank_feature/rank_features mapping"]
    D --> E["Index or backfill features"]
    E --> F["Create baseline query and golden queries"]
    F --> G["Test saturation/log/sigmoid and boosts"]
    G --> H["Inspect _explain, expected IDs, nDCG@K"]
    H --> I{"Quality and latency met?"}
    I -->|No| J["Adjust features, pivot, boosts, or drop signal"]
    J --> G
    I -->|Yes| K["Deploy versioned config and monitor"]
    K --> L["Periodically refresh, evaluate, and roll back if needed"]
```

Before releasing, verify:

1. Does the signal actually improve results according to relevance labels?
2. How are documents missing the feature handled?
3. Are outliers controlled?
4. Does the signal push popular yet irrelevant documents upward?
5. Is ranking reproducible from feature versions and query configurations?
6. Is there a fast way to roll back boosts or disable the feature?

## 13. Notes on Java / Spring Data Elasticsearch Integration

In Java applications, Query DSL can be built with the Elasticsearch Java API Client, Spring Data Elasticsearch, or native queries. Whichever abstraction you choose, semantics still come from the index mappings and queries executed on the cluster.

Principles:

- Declare `rank_feature`/`rank_features` mappings via index templates or versioned index creation workflows.
- Compute signals in controlled domain/service/ETL or ingest pipelines; never trust clients to send ranking scores.
- Keep ordinary numeric fields if the application needs raw sorting, range queries, or aggregations.
- Use `bool` `filter` for eligibility conditions and `bool` `should` for optional ranking features.
- Set `minimum_should_match` explicitly.
- Write integration tests against a compatible cluster to verify mappings, queries, and rankings.
- When updating multiple features, verify `rank_features` object merge/replace behavior matches design and inspect documents post-update.
- Log ranking configuration/feature pipeline versions to reproduce changes.

If a high-level API abstraction cannot express `rank_feature` queries completely, use native Query DSL as supported by your Spring Data version. Do not copy builder names from other versions without checking your active dependencies.

## 14. Self-Check Questions

1. What is a static ranking signal? How does it differ from mandatory filter conditions?
2. How do `rank_feature` and `rank_features` differ?
3. Why must `rank_feature` values be positive?
4. When popularity is 0, how should it be handled instead of sending 0?
5. What does `positive_score_impact: false` mean?
6. What is the basic form of the `saturation` function and what does `pivot` control?
7. When might you consider `log` instead of `saturation`?
8. What do `pivot` and `exponent` adjust in `sigmoid`?
9. Why should optional `rank_feature` clauses be placed in `bool.should`?
10. If `bool` has `must`/`filter` and `should` without declaring a minimum, is `should` required by default?
11. If `rank_feature` is placed in filter context, is its score contribution used?
12. Why does `rank_feature` not replace regular numeric fields when sorting/aggregating?
13. When is `rank_features` more useful than multiple separate `rank_feature` fields?
14. Why should raw epoch timestamps not be used as a freshness feature?
15. What questions does `_explain` help answer when combining BM25 and `rank_feature`?
16. Which offline metrics help evaluate ranking quality?
17. Why does high popularity not automatically imply high relevance?
18. How do you handle a document lacking a feature that is still eligible to appear?
19. When should you use `function_score` or `script_score` instead of `rank_feature`?
20. In Java/Spring Data Elasticsearch, what should you check when updating a `rank_features` object?

**Guided Answers:**

1. A relatively stable document-attached value used to adjust rankings; filters decide whether a document is allowed to appear.
2. A single feature field versus an object holding multiple named features.
3. `rank_feature` fields index only positive values; 0/negative values do not produce valid features.
4. Omit the feature value, or use a separate status field if distinguishing missing from zero is required.
5. Lower values have a better effect on the score.
6. `S/(S + pivot)`; `pivot` is the region where the function reaches half its saturation level.
7. When the distribution is heavily skewed and large values need compression.
8. `pivot` positions the transition region; `exponent` adjusts curve shape/slope.
9. So the feature only adds score and does not exclude documents missing the feature.
10. No; the default minimum is 0 when `must` or `filter` is present.
11. No; filter context ignores scores.
12. `rank_feature` is optimized for scoring, not raw numeric operations.
13. When many named signals belong to the same group and suit the schema.
14. Large timestamps cause saturation for nearly every document; compute a freshness score or use decay functions instead.
15. Score contributions from each query clause and why a hit received its score.
16. Precision@K, Recall@K, MRR, nDCG@K, zero-result rate.
17. Popularity reflects behavior/popularity, not guaranteed query match.
18. Place the feature in `should` with minimum 0 while `must`/`filter` govern eligibility.
19. When modifiers on existing numeric fields or custom formulas are required.
20. Merge/replace semantics, preservation of other keys, mappings, and post-update document state.

## 15. Key Takeaway

**Rank Feature brings document-attached numeric signals into relevance scoring.** `rank_feature` suits a single signal; `rank_features` groups multiple named signals. The `saturation`, `log`, and `sigmoid` functions transform raw values; `positive_score_impact` expresses cases where lower values are preferred.

In real queries, match content with BM25, enforce eligibility with filters, and add optional static signals in `bool.should`. Define score scales, handle missing features, tune `pivot`/boosts, and evaluate against golden queries before release. If raw-value sorting or aggregations are needed, store an accompanying numeric field. This design lets popularity, quality, and authority signals improve rankings while keeping relevant content and business rules as the foundation of search results.
