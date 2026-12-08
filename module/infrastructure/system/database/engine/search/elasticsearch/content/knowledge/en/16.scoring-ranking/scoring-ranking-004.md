# Script Score and Controlling Scoring Cost

## 1. When Do You Need Script Score?

By default, Elasticsearch ranks full-text results using similarity, typically BM25. This approach considers term match degree, term rarity, and field length. For many applications, BM25 is a solid starting point. However, real-world rankings sometimes require additional business signals:

- Popular products may need a slight boost when two results have close textual relevance.
- Newer articles may need priority on a news page.
- Active documents may need higher scores than older ones.
- Results with precomputed quality, trust, or fit scores may need to be combined with lexical scores.
- Some vector search scenarios require computing similarity scores over a bounded candidate set.

**Script Score** lets you use a Painless script to recompute the score of each document matching an inner query. It is highly flexible, yet comes with a cost: Elasticsearch must execute the script on candidate documents, read the required values, and compute scores before selecting top hits.

This lesson belongs to the **Scoring and Ranking** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. Its content connects Query DSL, BM25, mappings/doc values, candidate filtering, vector search, shards, profiling, and Java/Spring Data Elasticsearch integration.

After this lesson, you will be able to:

1. Explain how Script Score modifies the score from an inner query.
2. Write Painless scripts safely using `_score`, doc values, and `params`.
3. Handle missing fields, negative values, future dates, and excessive scores.
4. Choose `function_score` or built-in formulas when custom scripting is unnecessary.
5. Reduce cost by narrowing the candidate set prior to scoring.
6. Measure impacts on latency, CPU, heap, and ranking quality.
7. Distinguish script scoring from approximate kNN and reranking.
8. Integrate versioned scripts into Java/Spring Data Elasticsearch.

**Key rule:** only use Script Score when a business formula cannot be expressed cleanly using query boosts or `function_score`. Flexibility is not free; limit the number of documents evaluated by scripts and keep formulas as simple as possible.

## 2. How Does Elasticsearch Score Searches?

### 2.1. Query Score and BM25

For full-text queries, Elasticsearch computes `_score` for each matching document. BM25 typically relies on:

- **Term frequency:** how many times a term appears in the field.
- **Inverse document frequency:** rare terms in the index carry more discriminative power than common terms.
- **Field length normalization:** long content can be adjusted down to avoid winning merely by containing more words.

Query example:

~~~json
{
  "query": {
    "match": {
      "title": "wireless headphones"
    }
  }
}
~~~

Elasticsearch analyzes the query, finds matching documents, and computes `_score` according to the field's similarity. Score is a value for **relative ranking within the result set**; do not interpret it directly as a probability percentage or absolute quality metric.

### 2.2. When Is BM25 Not Enough?

BM25 primarily measures textual match degree. It does not inherently understand:

- Whether best-selling products should outrank products with low interest.
- Whether newer articles should be prioritized by time.
- Whether a verified document is more trustworthy than a draft.
- How a bounded business signal with custom weights should be combined.

Signals can be introduced into queries via boosts, `function_score`, or `script_score`. Choose the simplest mechanism that satisfies the requirement.

### 2.3. Position of Script Score in the Query Flow

~~~mermaid
flowchart TD
    A["Search request"] --> B["Inner query"]
    B --> C["Match/filter to find candidates"]
    C --> D["Read required doc values"]
    D --> E["Run Painless script for candidates"]
    E --> F["New score per document"]
    F --> G["Sort and select top hits"]
    G --> H["Return results"]
~~~

The inner query determines which documents are considered. The script computes scores for those documents. If the inner query is overly broad like `match_all` across millions of documents, Script Score can become a bottleneck.

## 3. Structure of a Script Score Query

Basic structure:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "wireless headphones"
        }
      },
      "script": {
        "source": "_score * 1.2"
      }
    }
  }
}
~~~

Components:

| Component | Role |
|---|---|
| `query` | Inner query, determines candidate set and can generate initial `_score` |
| `script` | Painless script computing the new score |
| `_score` | Score from the inner query, readable inside the script |
| `doc` | Accesses field values via doc values |
| `params` | Dynamic parameters passed from the request |
| `min_score` | Hit score filtering threshold at the Search request level |

In Script Score, the script's return value becomes the new score. To preserve BM25 influence, `_score` is normally combined into the formula. If `_score` is ignored and only a business value is returned, rankings may no longer reflect textual match quality.

### 3.1. Keeping the Original Score and Adding a Small Boost

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "wireless headphones"
        }
      },
      "script": {
        "source": "_score + params.boost",
        "params": {
          "boost": 0.25
        }
      }
    }
  }
}
~~~

The formula above adds the same amount to every matching document. It can make total scores larger, yet **does not alter relative ordering** among documents if the boost is identical for all. To change ranking, the signal must vary by document or by query.

### 3.2. Scores Must Be Valid

Script Score must return a finite, non-negative number. Avoid:

- Negative values.
- `NaN` from division by zero or invalid inputs.
- `Infinity` from arithmetic overflow.
- Huge values that make scores meaningless or destabilize ranking.
- Missing field data where the script still reads `.value`.

Enforce business constraints and clamp input values. Do not assume every document has all fields populated.

## 4. Accessing Fields via Doc Values

### 4.1. Use Doc Values Instead of Reading `_source` Per Score Calculation

Painless scoring scripts normally read fields via:

~~~text
doc['popularity'].value
doc['published_at'].value
doc['rating'].value
~~~

This accesses **doc values**, a columnar structure optimized by Elasticsearch/Lucene for queries and sorting. Numeric, date, and keyword fields typically have doc values enabled by default.

Do not fetch and parse full `_source` on every script execution if doc values can be read instead. Reading source, allocating objects, or iterating JSON structures on the hot path raises CPU and memory costs.

### 4.2. `text` Fields Typically Lack Doc Values

`text` fields do not normally support doc values. If you need to read a text value in a script, consider a `keyword` multi-field or a separate `keyword` field when business-appropriate:

~~~json
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text",
        "fields": {
          "raw": {
            "type": "keyword"
          }
        }
      },
      "popularity": {
        "type": "long"
      },
      "published_at": {
        "type": "date"
      }
    }
  }
}
~~~

Do not enable `fielddata` on `text` merely for scoring convenience without carefully evaluating memory; `fielddata` can consume significant heap.

### 4.3. Check for Missing Fields Before Reading `.value`

If a document lacks a field, accessing `.value` directly can throw an error. Use `size()`:

~~~painless
double popularity = 0.0;

if (doc['popularity'].size() != 0) {
    popularity = doc['popularity'].value;
}
~~~

For dates:

~~~painless
double recency = 0.0;

if (doc['published_at'].size() != 0) {
    long publishedMillis =
        doc['published_at'].value.toInstant().toEpochMilli();
}
~~~

Rule: **verify existence before reading**. For multi-valued fields, `.value` reads only one value according to doc values access behavior; if business logic needs min/max/sum or all values, define it clearly and check loop costs.

### 4.4. Use `params` for Dynamic Data

Do not concatenate user values into script `source`. Pass parameters through `params`:

~~~json
{
  "script": {
    "source": "_score * params.weight",
    "params": {
      "weight": 1.15
    }
  }
}
~~~

Benefits:

- Keeps script `source` stable, enabling compiled script caching.
- Avoids compiling a different `source` for each request value.
- Separates the formula from input data.
- Simplifies testing and parameter range validation.

If a query needs the current timestamp, pass `now_millis` from the application so pagination and tests are reproducible. Do not build a new `source` string just to swap a number.

## 5. Practical Example: Combining BM25, Popularity, and Freshness

Suppose a content site wants to rank by:

1. Title/body match degree computed by BM25.
2. Popularity, capped so an extremely popular document does not dominate every result.
3. Freshness, decaying over time with a configurable half-life.

### 5.1. Formula

Let:

- `S` be the original `_score` from the query.
- `P` be non-negative popularity.
- `A` be document age in days, non-negative.
- `H` be half-life in days.
- `Wp` be popularity weight.
- `Wr` be recency weight.

Normalize popularity:

~~~text
popularityBoost = min(log(1 + max(P, 0)), maxPopularityBoost)
~~~

Compute freshness:

~~~text
recency = exp(-ln(2) × A / H)
~~~

Final score:

~~~text
finalScore =
  S × (1 + Wp × popularityBoost)
  + Wr × recency
~~~

As document age increases by `H`, `recency` drops by half. Popularity is log-transformed and upper-bounded to dampen extreme values.

### 5.2. Painless Script

~~~painless
double popularity = 0.0;

if (doc['popularity'].size() != 0) {
    popularity = Math.max(0.0, doc['popularity'].value);
}

double popularityBoost = Math.min(
    Math.log1p(popularity),
    params.max_popularity_boost
);

double recency = 0.0;

if (doc['published_at'].size() != 0) {
    long publishedMillis =
        doc['published_at'].value.toInstant().toEpochMilli();

    double ageDays = Math.max(
        0.0,
        (params.now_millis - publishedMillis) / 86400000.0
    );

    recency = Math.exp(
        -Math.log(2.0) * ageDays / params.half_life_days
    );
}

return _score * (
    1.0 + params.popularity_weight * popularityBoost
) + params.recency_weight * recency;
~~~

Parameters must be validated:

| Param | Example | Constraint |
|---|---:|---|
| `now_millis` | Current time from application | Epoch milliseconds, fixed within one pagination session |
| `half_life_days` | 14.0 | Must be greater than 0 |
| `popularity_weight` | 0.15 | Non-negative if only boosting |
| `max_popularity_boost` | 5.0 | Caps popularity contribution |
| `recency_weight` | 0.20 | Non-negative if only boosting |

The script clamps document age to 0, so content with a future timestamp is treated as newest. If business rules forbid future articles from appearing, filter them in the query or use a separate policy.

### 5.3. Complete Query DSL

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "must": [
            {
              "match": {
                "title": "tai nghe bluetooth"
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
              "range": {
                "published_at": {
                  "lte": "now"
                }
              }
            }
          ]
        }
      },
      "script": {
        "source": "double popularity = 0.0; if (doc['popularity'].size() != 0) { popularity = Math.max(0.0, doc['popularity'].value); } double popularityBoost = Math.min(Math.log1p(popularity), params.max_popularity_boost); double recency = 0.0; if (doc['published_at'].size() != 0) { long publishedMillis = doc['published_at'].value.toInstant().toEpochMilli(); double ageDays = Math.max(0.0, (params.now_millis - publishedMillis) / 86400000.0); recency = Math.exp(-Math.log(2.0) * ageDays / params.half_life_days); } return _score * (1.0 + params.popularity_weight * popularityBoost) + params.recency_weight * recency;",
        "params": {
          "now_millis": 1795900000000,
          "half_life_days": 14.0,
          "popularity_weight": 0.15,
          "max_popularity_boost": 5.0,
          "recency_weight": 0.20
        }
      }
    }
  },
  "size": 20,
  "track_total_hits": false
}
~~~

The `now_millis` value in the example only illustrates passing epoch milliseconds. The application must supply the actual timestamp and reuse the same value across all pages of a single search session.

### 5.4. Why Filter Inside the Inner Query?

The script only runs on candidates returned by the inner query. In the example above:

- `match` on `title` narrows candidates by search intent.
- `status` `published` excludes unpublished content.
- `range` on `published_at` excludes content with future publication dates.
- Only then does the script compute popularity and recency for remaining documents.

Using `match_all` can force the script to run on nearly the entire index. That is usually an expensive design unnecessary for a search box.

## 6. Script Score vs. `function_score`

Not every scoring formula needs Painless. Elasticsearch provides built-in functions inside `function_score`.

### 6.1. Built-in Alternatives

| Mechanism | Use When | Advantage |
|---|---|---|
| `boost` in `match`/`multi_match` | Prioritizing a field or query branch | Simple, low overhead |
| `field_value_factor` | Incorporating one numeric field | No custom script needed |
| `weight` | Multiplying score by a constant | Clear, easy to control |
| `gauss`/`linear`/`exp` decay | Decreasing score by time/location distance | Built-in decay models |
| `random_score` | Deterministic seeded random order | No custom random logic needed |
| `script_score` | Custom multi-signal formula | Flexible, but incurs per-candidate cost |

### 6.2. Using `field_value_factor` Instead of a Simple Script

Example boosting by popularity:

~~~json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "tai nghe bluetooth"
        }
      },
      "field_value_factor": {
        "field": "popularity",
        "modifier": "log1p",
        "missing": 0
      },
      "boost_mode": "sum"
    }
  }
}
~~~

This mechanism suits cases where a single numeric field suffices. You do not need Painless just to read one value, log-transform it, and add it to the score.

### 6.3. Using Decay Functions for Freshness

Example decreasing score by time elapsed since publication date:

~~~json
{
  "query": {
    "function_score": {
      "query": {
        "match": {
          "title": "tai nghe bluetooth"
        }
      },
      "functions": [
        {
          "gauss": {
            "published_at": {
              "origin": "now",
              "scale": "14d",
              "offset": "1d",
              "decay": 0.5
            }
          }
        }
      ],
      "score_mode": "multiply",
      "boost_mode": "multiply"
    }
  }
}
~~~

Decay functions fit when you want scores to drop with distance from `origin` using a curve already supported by Elasticsearch. Verify `scale`, `offset`, and `decay` semantics on real data; do not replace built-in decay with a script if it already expresses the business rule accurately.

### 6.4. `score_mode` and `boost_mode`

When `function_score` has multiple functions:

- **`score_mode`** combines function scores, e.g., `multiply`, `sum`, `avg`, `max`, `min`, or `first`.
- **`boost_mode`** combines the query score with the function score, e.g., `multiply`, `sum`, `replace`, `avg`, `max`, or `min`.

Do not confuse these two combination levels. Choose modes with clear business meaning, then measure score distributions and rankings. A single very large function value can dominate scores if `sum`/`multiply` is left unbounded.

## 7. Controlling Script Score Cost

### 7.1. Cost Scales with the Candidate Set

An approximate mental model:

~~~text
scoring_work ≈ candidate_documents × script_cost_per_document
~~~

If each document requires reading 3 fields, running `log`/`exp`, and executing branches, the cost across hundreds of thousands of candidates can be significant. If the inner query narrows down to 200 documents, the exact same script can be far cheaper.

For vector similarity, cost also scales with vector dimensionality:

~~~text
vector_scoring_work ≈ candidate_documents × vector_dimensions
~~~

This is an estimation model for reasoning, not an exact CPU prediction formula. Caches, shards, concurrency, segments, and hardware all affect actual runtime.

### 7.2. Narrow Candidates Before Scoring

Prioritize in order:

1. Use `match`/`multi_match` or an appropriate query to retrieve relevant candidates.
2. Use `bool.filter` for tenant, status, content type, time range, or price.
3. Pass only eligible documents into Script Score.
4. Keep scripts short and avoid large loops.
5. Return only the needed hit count and limit response fields.

Filter example:

~~~json
{
  "bool": {
    "must": [
      {
        "match": {
          "title": "wireless headphones"
        }
      }
    ],
    "filter": [
      { "term": { "tenant_id": "tenant-a" } },
      { "term": { "status": "active" } },
      {
        "range": {
          "price_minor": {
            "lte": 5000000
          }
        }
      }
    ]
  }
}
~~~

Place filter conditions in the query inside Script Score to shrink the number of documents requiring scoring. Filters do not contribute to `_score`, yet they can dramatically reduce the candidate set.

### 7.3. `size` Does Not Limit How Many Documents Run the Script

A common misconception:

~~~json
{
  "size": 10,
  "query": {
    "script_score": {
      "query": {
        "match_all": {}
      },
      "script": {
        "source": "doc['popularity'].value"
      }
    }
  }
}
~~~

`size=10` only limits how many hits are returned. It **does not mean the script runs on only 10 documents**. Elasticsearch still has to evaluate candidates to determine which documents have the highest scores.

Similarly, `track_total_hits=false` can cut the cost of exact total hit counting, yet does not eliminate scoring over the candidate set. Therefore, tuning `size` is no substitute for narrowing the inner query.

### 7.4. `min_score` Is Not a Pre-Filter

You can use `min_score` at the Search request level to discard documents scoring below a threshold. However, to know whether a document clears the threshold, Elasticsearch must compute the score first. Thus `min_score` helps with result semantics, yet **is not a way to reduce how many candidates execute the script**.

If you want to exclude a document category before scoring, use a filter on business fields rather than trying to turn a score threshold into a filter.

### 7.5. Use Doc Values and Avoid Heavy Processing

On the hot path:

- Read numeric/date/keyword fields using doc values.
- Check for missing fields before accessing `.value`.
- Avoid reading or parsing `_source` per score computation.
- Avoid allocating large strings, new maps/lists, or unnecessary complex objects.
- Avoid looping over all elements of multi-valued fields if a numeric value can be precomputed.
- Avoid complex regexes or expressions whose cost grows with input length.
- Limit the number of fields used in the formula.

If a value can be precomputed at ingest time, consider storing it as a normalized numeric field. Computing once at write time is usually better than recomputing on every search request, provided the value does not depend on the query.

### 7.6. Keep Script `source` Stable to Leverage the Compilation Cache

Elasticsearch caches compiled scripts. If every request builds a different `source` string by interpolating user values, cache effectiveness drops and compilation overhead spikes.

Do this:

~~~json
{
  "script": {
    "source": "_score * params.weight",
    "params": {
      "weight": 1.2
    }
  }
}
~~~

Do not generate a new script `source` just to change `weight`. Pass dynamic data via `params`. The compilation cache reduces compile overhead; **it does not eliminate per-candidate script execution cost**.

### 7.7. Stored Scripts

For shared formulas, you can store a script by ID:

~~~http
PUT /_scripts/content-ranking-v1
Content-Type: application/json

{
  "script": {
    "lang": "painless",
    "source": "return _score * params.weight;"
  }
}
~~~

Using a stored script:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "match": {
          "title": "search engine"
        }
      },
      "script": {
        "id": "content-ranking-v1",
        "params": {
          "weight": 1.1
        }
      }
    }
  }
}
~~~

Stored scripts centralize source management, versioning, and reduce client payload size. They do not make per-document computation cheaper. When changing a formula, publish a new version ID, run regressions, and keep a rollback path.

### 7.8. Restricting Expensive Queries

Script Score is a high-cost query type. If a cluster sets `search.allow_expensive_queries=false`, Script Score queries may be rejected. This is a cluster-level resource protection policy; do not ask administrators to re-enable it merely to cover an unbounded candidate query.

Before releasing, check the cluster setting and verify whether the query pattern is permitted in the target environment. If not, consider built-in `function_score`, query boosts, precomputed scores, or another permitted reranking pipeline.

## 8. Script Score for Vector Similarity: Use in the Right Place

### 8.1. Cosine Similarity Example

For `dense_vector`, Painless provides vector functions such as `cosineSimilarity`. Example:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            { "term": { "status": "published" } },
            { "term": { "language": "vi" } }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.12, -0.04, 0.31, 0.22]
        }
      }
    }
  },
  "size": 10
}
~~~

The vector in the example has 4 dimensions to illustrate syntax; in real applications, dimensionality must match the mapping and embedding model. The `+ 1.0` offset keeps cosine scores in a non-negative range suitable for scoring. Verify your field's similarity metric and score range before choosing a transformation.

### 8.2. Why Are Brute-Force Vector Scripts Expensive?

Script Score computes similarity across every document in the inner query's set. If the filter leaves millions of documents and vectors have hundreds or thousands of dimensions, the computation volume can be huge.

Therefore:

- Filter by tenant, status, category, or time range first.
- Keep the candidate set moderate.
- Verify vector dimensions and model version.
- Never send a query vector of the wrong size.
- Measure latency and memory on a representative corpus.

### 8.3. Script Score Does Not Replace Approximate kNN

Distinguish:

| Mechanism | Approach | When Appropriate |
|---|---|---|
| Script Score + vector similarity | Exact computation across all candidates from inner query | Candidate set is already small or reranking a bounded set |
| kNN/ANN | Approximate nearest-neighbor search via vector index structures | Semantic search over large datasets |
| Hybrid search | Combines lexical and vector retrieval/ranking | Need to leverage both keyword matching and semantics |

For large datasets, use kNN to retrieve candidates and then apply supported reranking strategies rather than brute-force scripting across the whole index. Hybrid architectures can combine lexical queries, kNN, and rank fusion methods such as reciprocal rank fusion depending on version and features.

## 9. REST API Lab: Comparing BM25 with Script Score

This lab uses a dedicated index and dummy data. You need an HTTPS Elasticsearch endpoint and an API key with permissions to create indices, write documents, and search.

### 9.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_script_score_004"
~~~

These values are placeholders. Do not commit credentials or put secrets into URLs/logs. If an index with the same name exists, pick another name; do not delete data of unclear ownership.

### 9.2. Create an Index with Scoring Fields

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "title": {
          "type": "text",
          "fields": {
            "raw": { "type": "keyword" }
          }
        },
        "status": { "type": "keyword" },
        "category": { "type": "keyword" },
        "tenant_id": { "type": "keyword" },
        "popularity": { "type": "long" },
        "published_at": { "type": "date" },
        "quality": { "type": "float" }
      }
    }
  }'
~~~

Numeric/date/keyword fields have doc values by default in typical cases; scripts can read them via doc values.

### 9.3. Index Test Data

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a1?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth chống ồn",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 1200,
    "published_at": "2026-11-28T10:00:00Z",
    "quality": 0.92
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a2?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth không dây",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 80,
    "published_at": "2026-11-20T10:00:00Z",
    "quality": 0.88
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a3?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe có dây giá rẻ",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 450,
    "published_at": "2026-10-15T10:00:00Z",
    "quality": 0.75
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a4?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth chống ồn bản nháp",
    "status": "draft",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 5000,
    "published_at": "2026-11-29T12:00:00Z",
    "quality": 0.99
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a5?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth chống ồn",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-b",
    "popularity": 9000,
    "published_at": "2026-11-29T11:00:00Z",
    "quality": 0.97
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a6?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Loa Bluetooth mini",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "popularity": 2200,
    "published_at": "2026-11-27T10:00:00Z",
    "quality": 0.90
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

If all operations succeed, `_count` should be 6. Documents `a4` and `a5` have high popularity yet different status/tenant values to verify candidate filtering.

### 9.4. Run BM25 Baseline

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "bool": {
        "must": [
          { "match": { "title": "tai nghe bluetooth" } }
        ],
        "filter": [
          { "term": { "status": "published" } },
          { "term": { "tenant_id": "tenant-a" } }
        ]
      }
    },
    "_source": ["title", "popularity", "published_at"],
    "size": 10
  }'
~~~

Expected candidates are **a1, a2, and a3**. Document `a4` is excluded because its status is `draft`; `a5` is excluded due to a different tenant. Order and `_score` depend on the index's BM25 statistics; do not hardcode absolute scores.

### 9.5. Run Script Score

Use a simple popularity + recency formula:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "must": [
              { "match": { "title": "tai nghe bluetooth" } }
            ],
            "filter": [
              { "term": { "status": "published" } },
              { "term": { "tenant_id": "tenant-a" } }
            ]
          }
        },
        "script": {
          "source": "double p = doc['\''popularity'\''].size() == 0 ? 0.0 : Math.max(0.0, doc['\''popularity'\''].value); double r = 0.0; if (doc['\''published_at'\''].size() != 0) { long t = doc['\''published_at'\''].value.toInstant().toEpochMilli(); double age = Math.max(0.0, (params.now_millis - t) / 86400000.0); r = Math.exp(-Math.log(2.0) * age / params.half_life_days); } return _score * (1.0 + 0.1 * Math.min(Math.log1p(p), 5.0)) + 0.2 * r;",
          "params": {
            "now_millis": 1795900000000,
            "half_life_days": 14.0
          }
        }
      }
    },
    "_source": ["title", "popularity", "published_at"],
    "size": 10,
    "track_total_hits": false
  }'
~~~

In Bash, JSON is enclosed in a single-quoted string. Single quotes inside Painless are escaped so the shell passes the exact content. If using PowerShell or Kibana Dev Tools, adapt the quoting syntax accordingly; do not copy Bash escaping verbatim across every terminal.

Results still contain only **a1, a2, a3** because of the filter. Ordering may shift as popularity and recency add signals. Try changing weights in `params` and observe rankings; do not alter script `source` across experiments.

### 9.6. Test Missing Fields

Add a document without `popularity`:

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/a7?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "title": "Tai nghe Bluetooth thể thao",
    "status": "published",
    "category": "audio",
    "tenant_id": "tenant-a",
    "published_at": "2026-11-29T09:00:00Z"
  }'
~~~

Re-run Script Score. Document `a7` must not fail the query because the script uses `size()` to default `popularity` to 0. Removing the guard and reading `.value` directly can cause errors when encountering documents missing the field.

### 9.7. Inspect Score Explanations

Use the Explain API for a specific document:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_explain/a1" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "script_score": {
        "query": {
          "match": {
            "title": "tai nghe bluetooth"
          }
        },
        "script": {
          "source": "_score * params.weight",
          "params": {
            "weight": 1.2
          }
        }
      }
    }
  }'
~~~

Explain helps understand how a specific document matched and scored. It does not replace benchmarking over the entire query set; do not enable explain on every production request due to large responses and diagnostic overhead.

### 9.8. Use the Profile API When Diagnosing

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "profile": true,
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "must": [
              { "match": { "title": "tai nghe bluetooth" } }
            ],
            "filter": [
              { "term": { "status": "published" } },
              { "term": { "tenant_id": "tenant-a" } }
            ]
          }
        },
        "script": {
          "source": "_score * (1.0 + params.boost)",
          "params": {
            "boost": 0.1
          }
        }
      }
    },
    "size": 10
  }'
~~~

The Profile API shows timing of query parts per shard, though profiling itself adds overhead and does not fully reflect normal end-to-end latency. Use it only for targeted diagnostics, then re-measure under normal load.

### 9.9. Clean Up Lab Index

Run only after confirming you created the index and no longer need it:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

This command deletes the entire index. Do not run it against business indices.

## 10. Benchmarking and Evaluating Ranking Quality

### 10.1. Benchmarks Must Vary One Factor at a Time

A benchmark plan you can try:

| Run | Candidate Query | Scoring | Goal |
|---|---|---|---|
| A | Match + filter | BM25 | Baseline |
| B | Match + filter | Field value factor | Test built-in boost |
| C | Match + filter | Script popularity | Minimal script cost |
| D | Match + filter | Popularity + recency | Multi-signal formula |
| E | Match + narrow filter | Full script | Measure prefilter benefit |
| F | Broad match | Full script | Measure large-candidate risk |

Keep corpus, mapping, shards, refresh, and concurrency fixed. Run warm-ups, repeat multiple iterations, and record median/p95/p99. Never compare single runs.

### 10.2. Metrics to Record

| Metric | Meaning |
|---|---|
| Search latency p50/p95/p99 | Actual time users wait |
| Query CPU / profile time | Per-shard query/script execution cost |
| Candidate count | Number of documents entering scoring |
| Script compilation count/time | Detects source churn or poor caching |
| Heap/GC | Memory pressure and pauses |
| Shard-level latency | Detects slow shards or skew |
| Throughput queries/s | Load capacity |
| Precision@k, Recall@k | Accuracy and coverage |
| NDCG@k, MRR | Ranking quality |
| Score distribution | Detects oversized boosts or skewed scores |

Do not optimize latency alone. A fast script that scrambles result ordering is still a bad change. Conversely, a tiny relevance gain may not justify a sharp p99 spike on heavy workloads.

### 10.3. Candidate Set Size Is the Most Important Variable

Compare inner queries:

~~~text
A. match_all
B. match title
C. match title + tenant/status filters
D. match title + filters + date/price range
~~~

With the exact same script, shrinking candidate count from hundreds of thousands to a few hundred can dramatically alter latency. Record candidate counts or use appropriate diagnostic/profile queries to understand the impact.

### 10.4. Enforce Quality Thresholds and Latency Budgets

Set product thresholds, such as:

- Precision@10 does not drop beyond an agreed threshold.
- NDCG@10 improves enough to justify the cost.
- p95/p99 stay within the search SLO.
- Error rate and script failures equal 0.
- CPU/heap retain headroom for peak traffic.
- No tenant or shard is disproportionately affected.

There is no universal score threshold across indices. If using `min_score`, calibrate it on a labeled query set and dataset rather than picking a number just because it looks plausible.

## 11. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Script fails when a document lacks a field | Reading `.value` without checking size | Guard with `doc[field].size()` |
| Script returns negative score | Formula subtracts signals or field is negative | Clamp/normalize and ensure non-negative scores |
| Score becomes NaN/Infinity | Division by zero, invalid log input, overflow | Validate input domain and bound operations |
| Query slow on large indices | Inner query too broad | Narrow candidates with match/filter |
| Heap grows | Reading `_source`, `fielddata`, or large buffers | Use doc values, avoid `text` `fielddata` |
| Compilations keep rising | Interpolating parameters into script `source` | Keep `source` stable, pass `params` |
| Popularity overwhelms BM25 | Huge field values or uncapped boost | Use `log1p`, caps, smaller weights, and benchmark |
| Future content gets max recency | Age clamped to 0 | Filter future timestamps or change policy |
| Fuzzy/vector/script queries rejected | Expensive queries disabled | Use alternative queries or narrow candidates; do not flip setting blindly |
| Rankings shift across pages | `now_millis` changes across requests | Fix `now` per search session, use PIT where appropriate |
| Score threshold drops valid results | Uncalibrated `min_score` | Evaluate against relevance labels |
| Profile shows very slow results | Profiling overhead | Use for diagnosis, re-benchmark without `profile` |

### 11.1. Diagnostic Sequence

1. Confirm mappings and field doc values.
2. Run the inner query without Script Score to inspect candidates and BM25 baseline.
3. Check candidate count after filters.
4. Test a minimal script like `_score` to isolate overhead.
5. Add one signal at a time and check missing values.
6. Use Explain on a few documents and Profile on a representative query.
7. Compare p95/p99 and relevance metrics on the same dataset.
8. If the script is no longer necessary, switch to `function_score` or precomputed fields.

## 12. Pagination and Score Stability

If scores depend on the current time, each page request may compute slightly different scores as time advances. This can cause documents to swap positions between page 1 and page 2.

For stable pagination:

- Have the application compute `now_millis` once at the start of a search session.
- Reuse that exact value for every request in the same session.
- If a stable snapshot is needed over a mutating index, consider Point in Time (PIT).
- Use deterministic sorting, adding a unique tie-breaker if needed.
- With `search_after`, pass back `sort` values from the response while keeping scoring parameters constant.

Do not pass a fresh `now` value on each page when browsing a consistent result set.

## 13. Java and Spring Data Elasticsearch

### 13.1. Managing Scripts in the Application

Applications should separate:

- Versioned, reviewed script source.
- Per-request parameters.
- Validation for weights, half-life, timestamps, and thresholds.
- Query builders constructing filtered inner queries.
- Metrics recording candidate size, latency, failures, and fallbacks.

Never accept arbitrary Painless source from external clients. Application APIs should accept validated business parameters, not script code.

### 13.2. Passing `now_millis` from Java

~~~java
import java.time.Clock;

public final class RankingParameters {
    private final Clock clock;

    public RankingParameters(Clock clock) {
        this.clock = clock;
    }

    public long nowMillis() {
        return clock.millis();
    }
}
~~~

Using `Clock` allows tests to freeze time. Within a single pagination session, capture `nowMillis` once and reuse it rather than calling `clock` on every request.

### 13.3. Query DSL on the Java/Spring Side

The logical JSON your client needs to generate corresponds to:

~~~json
{
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "must": [
            { "match": { "title": "tai nghe bluetooth" } }
          ],
          "filter": [
            { "term": { "tenant_id": "tenant-a" } },
            { "term": { "status": "published" } }
          ]
        }
      },
      "script": {
        "id": "content-ranking-v1",
        "params": {
          "weight": 1.15
        }
      }
    }
  },
  "size": 20,
  "track_total_hits": false
}
~~~

Specific builder APIs vary across versions of the Elasticsearch Java API Client and Spring Data Elasticsearch. Inspect the actual JSON sent, verify version compatibility, and check response deserialization. Do not rely on old method names from a different library version.

### 13.4. Integration Tests You Should Have

- Documents missing `popularity` or `published_at` do not fail the script.
- Negative popularity is handled per policy.
- Half-life of 0 is rejected at the application layer.
- Fixed `now_millis` produces deterministic ordering.
- Tenant/status filters are always enforced.
- New script versions do not break baseline queries.
- Queries when `search.allow_expensive_queries=false` are handled intentionally.
- Rankings are asserted with expected hit IDs and relevance labels, not just absolute scores.

## 14. Security and Operations

- Never accept script source directly from users.
- Only use Painless and cluster-allowed APIs/contexts.
- Constrain `params` to valid domains, avoiding negative or overly large numbers.
- Never use scripts to bypass tenant filters or authorization.
- Avoid logging full `params` if they contain sensitive data.
- Use versioned stored script IDs with controlled update permissions.
- Monitor script compilations, failures, query latency, and expensive query rejections.
- Watch per-shard and per-tenant impact; skewed queries can create hot shards.
- If scores depend on precomputable data, consider updating a field at ingest time instead of computing on every search.
- Maintain a rollback path to BM25/`function_score` queries if a script causes regressions.

## 15. Pre-Production Checklist for Script Score

- [ ] Confirmed BM25/boost/`function_score` cannot meet requirements.
- [ ] Inner query narrows candidates with appropriate matches and filters.
- [ ] Script reads only needed fields via doc values.
- [ ] Every potentially missing field is guarded before reading `.value`.
- [ ] `text` fields are not accessed via nonexistent doc values.
- [ ] Script avoids reading/parsing `_source` on the hot path where alternatives exist.
- [ ] Formula clamps negative values, NaN/Infinity, and oversized signals.
- [ ] Returned score is finite and non-negative.
- [ ] Dynamic parameters are passed via `params`; script `source` stays stable.
- [ ] Script compilation cache is utilized; `source` does not churn per request.
- [ ] Built-in `function_score` and decay functions have been evaluated.
- [ ] Candidate count, p95/p99, CPU, heap, and shard latency are measured.
- [ ] `size` and `track_total_hits` are not mistaken for candidate scoring limits.
- [ ] `min_score` is not used as a replacement for pre-filtering.
- [ ] `search.allow_expensive_queries` and cluster policy are verified.
- [ ] If using vector similarity, candidate set and vector dimensions are controlled.
- [ ] `now_millis` is fixed within a pagination session if scoring is time-dependent.
- [ ] Golden queries, relevance labels, and a rollback plan exist.
- [ ] Script/version/params are managed in the release workflow.

## 16. Self-Check Exercises

1. How does Script Score differ from BM25? What does `_score` inside the script represent?
2. Why can Script Score be slow when the inner query is `match_all`?
3. Explain why `size=10` does not mean only 10 documents run the script.
4. Why is `min_score` not a way to pre-filter candidates?
5. Write a Painless script reading `popularity` with a missing-field guard.
6. Why are doc values better suited for scoring than reading `_source`?
7. When is `field_value_factor` sufficient to replace Script Score?
8. Distinguish `score_mode` from `boost_mode` in `function_score`.
9. With a 14-day half-life, how does `recency` change when a document ages another 14 days?
10. Why must popularity be clamped and negative values checked?
11. What can happen if a scoring script returns `NaN` or `Infinity`?
12. Why is passing parameters via `params` better than interpolating them into `source`?
13. When should you use a stored script? Does a stored script eliminate per-document execution cost?
14. Why can scripting `cosineSimilarity` over millions of candidates be more expensive than kNN?
15. Design a benchmark comparing BM25, `field_value_factor`, and `script_score` on the same corpus.
16. How do you keep pagination stable when scores depend on `now`?
17. If `search.allow_expensive_queries=false`, what alternatives should be evaluated?
18. Propose three business signals for a catalog and explain how to control weights so they do not overwhelm textual matching.

## 17. Official References

- [Elasticsearch — Script score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-score): `script_score` structure, `_score`, doc values, vector functions, and cost limits.
- [Elasticsearch — Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score): `field_value_factor`, `weight`, decay, `score_mode`, and `boost_mode`.
- [Elasticsearch — Painless contexts](https://www.elastic.co/docs/reference/scripting-languages/painless/painless-contexts): variables and APIs permitted in each context.
- [Elasticsearch — Script caching](https://www.elastic.co/docs/explore-analyze/scripting/modules-scripting-use-parameters): using `params` and caching compiled scripts.
- [Elasticsearch — Doc values](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/doc-values): columnar field access for queries, sorting, and aggregations.
- [Elasticsearch — Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile): diagnosing query costs per shard.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): `min_score`, `track_total_hits`, `size`, `search_after`, and search options.
- [Elasticsearch — kNN search](https://www.elastic.co/docs/solutions/search/vector/knn): approximate vector search and pre-filtering.

**Key Takeaway:** Script Score is powerful because it can combine `_score` with business signals, yet every candidate may have to execute the script. Prioritize queries/filters that select the right candidates, read doc values, pass `params` instead of creating new sources, bound your formulas, and measure both relevance and cost. When built-in `function_score` or boosts suffice, prefer them to keep the search path simple and easy to operate.
