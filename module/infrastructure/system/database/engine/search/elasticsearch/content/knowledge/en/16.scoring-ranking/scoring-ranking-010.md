# Ranking Evaluation API and Search Quality Tuning Workflow

## 1. Why Do We Need to Evaluate Search Rankings?

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch supports document indexing, full-text search, data analysis, Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. A query running successfully and returning many hits does not mean search quality is good. What users care about is whether helpful documents appear, where they rank, and whether results fit their real needs.

For example, a store has users searching `tai nghe chống ồn`. Two queries might both return 10 products, yet:

- Query A places the best noise-cancelling headphones in the top positions.
- Query B puts Bluetooth speakers, wired earphones, and accessories first; the needed products sit at the bottom of the page.

The result count is identical while ranking quality differs. To adjust analyzers, field boosts, synonyms, filters, or function scores on solid evidence, the development team needs a representative query set and labeled relevance judgments.

Elasticsearch's **Ranking Evaluation API** (`_rank_eval`) accepts a set of search requests together with relevance-rated documents, then computes metrics such as Precision@k, Recall@k, Mean Reciprocal Rank, Discounted Cumulative Gain, and Expected Reciprocal Rank.

After this lesson, learners will be able to:

1. Prepare a query set and relevance judgments representative of users.
2. Call `POST /{index}/_rank_eval` to evaluate rankings.
3. Choose metrics aligned with search objectives.
4. Interpret `metric_score`, `details`, `hits`, `unrated_docs`, and `failures`.
5. Compare a baseline against candidate queries using the exact same evaluation suite.
6. Tune relevance one controlled change at a time and avoid overfitting to a handful of queries.
7. Combine offline evaluation with online testing, monitoring latency and user feedback.

## 2. Three Components of an Evaluation Suite

Evaluating search quality requires three inputs:

1. **Corpus**: the document collection to search, typically one or more indices/data streams.
2. **Search requests**: representative queries that real users actually enter.
3. **Document ratings**: judgments of how relevant documents are to each query.

A set of ratings must be tied to **each query individually**. The same document can be highly relevant to query A yet completely irrelevant to query B.

### 2.1. The Query Set Must Represent Real Needs

Do not build queries solely from easy-to-match keywords. Sample from privacy-sanitized search logs and categorize by intent:

| Query Group | Example | What to Evaluate |
| --- | --- | --- |
| Exact product lookup | `tai nghe Sony WH-1000XM` | Do the model name and product code rank at the top? |
| Attribute search | `tai nghe chống ồn pin lâu` | Are synonyms and attributes understood correctly? |
| Broad search | `tai nghe bluetooth` | Are results diverse while staying on topic? |
| Brand search | `loa JBL chống nước` | Are brand, category, and content combined properly? |
| Unaccented / typo queries | `tai nghe chong on`, `tainghe` | Do analyzers, synonyms, or typo handling help? |
| Zero-result queries | A nonexistent SKU | Does the system avoid returning irrelevant results? |
| Long / multi-constraint queries | `tai nghe không dây chống ồn dưới 2 triệu` | Does the query preserve all constraints and ranking priorities? |

Stratify the test suite by language, intent type, popularity, query length, and difficulty. Sampling only popular queries can overlook long or rare yet critical queries.

### 2.2. Relevance Judgments Are Per-Query Labels

A simple evaluation uses binary labels:

| Rating | Meaning |
| ---: | --- |
| `0` | Not relevant |
| `1` | Relevant |

For product or content search, a multi-level scale describes quality better:

| Sample Rating | Business Meaning |
| ---: | --- |
| `0` | Does not satisfy the need |
| `1` | Partially relevant, missing important attributes |
| `2` | Suitable, can solve the need |
| `3` | Highly relevant, matches the search intent directly |

Elasticsearch does not enforce business meanings for rating levels. The scale is defined by the product team; the API accepts integer values and metrics apply them according to their own rules. When using graded metrics such as DCG or ERR, keep the scale consistent across queries and set an appropriate `maximum_relevance` when using ERR.

### 2.3. Building Reliable Labels

- Write brief rating guidelines with examples for each level 0–3.
- Provide annotators with both the query and user intent, not just a bare keyword string.
- When possible, have two annotators independently label part of the dataset and adjudicate disagreements.
- Record corpus version, sampling timestamp, query version, and rating criteria.
- Hold out a separate split to test generalization after tuning.
- Do not treat clicks as flawless relevance labels: clicks are influenced by position, images, price, brand, UI, and visibility.

Ratings judge fit for a specific query's need. For example, a budget product may fit `tai nghe dưới 1 triệu` well, yet fit `tai nghe chống ồn tốt nhất` poorly.

## 3. Structure of the Ranking Evaluation API

The endpoint can be called at the index level:

```http
POST /products/_rank_eval
```

Or evaluated over a specified index/data stream/alias scope. The caller needs `read` privilege on the target indices. `_rank_eval` executes the search requests in the body and compares results against the supplied ratings.

A basic request has two sections:

- `requests`: list of queries, query IDs, and document ratings.
- `metric`: the metric to compute along with its parameters.

Structural example:

```json
{
  "requests": [
    {
      "id": "headphones_query",
      "request": {
        "query": {
          "match": {
            "title": "noise cancelling headphones"
          }
        }
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "p-101",
          "rating": 3
        },
        {
          "_index": "products",
          "_id": "p-102",
          "rating": 0
        }
      ]
    }
  ],
  "metric": {
    "mean_reciprocal_rank": {
      "k": 10,
      "relevant_rating_threshold": 2
    }
  }
}
```

Meaning:

| Component | Role |
| --- | --- |
| `id` | Unique identifier of the search request in the suite; used as key in `details`. |
| `request` | Search request body under evaluation, typically containing `query` and relevant search options. |
| `ratings` | List of documents assigned relevance ratings for this query. |
| `_index` | Index holding the rated document; for data streams specify the backing index. |
| `_id` | ID of the rated document. |
| `rating` | Integer representing relevance on the application-defined scale. |
| `metric` | Evaluation metric and parameters such as `k`, threshold, or `normalize`. |

Rating is not a fixed property of a document. It is an evaluation of a document for **a specific query**. Therefore, the same `_id` can have different ratings across different items in `requests`.

### 3.1. Metric `k` Replaces Normal `size`

Metrics support `k` to limit how many results enter the calculation. This parameter acts in place of the query's normal `size` parameter. For instance, `k: 10` means evaluating the top 10 results.

When comparing two queries, use the exact same `k`, request set, and ratings. If one run checks top 5 and another checks top 20, the metric no longer compares the same goal.

### 3.2. Keeping `search_type` Consistent

The API accepts the `search_type` query parameter:

| Value | How Term/Document Frequency Is Computed | Trade-Off |
| --- | --- | --- |
| `query_then_fetch` | Uses shard-local statistics | Usually faster, though scores may be less consistent when data skews across shards. |
| `dfs_query_then_fetch` | Uses global statistics across shards | Usually slower, though scoring is more consistent with index-wide statistics. |

When comparing a baseline and a candidate, keep `search_type` constant. Changing both the query and `search_type` simultaneously makes it impossible to tell which factor caused score differences.

### 3.3. Unlabeled Differs from Rating 0

This is a frequent source of bias:

- A document with `rating: 0` has been evaluated and confirmed not relevant.
- A document absent from `ratings` is **unlabeled**: no judgment has been made yet.

For Precision, `ignore_unlabeled` controls how unlabeled documents are treated:

- `false` (default): treats unlabeled documents as not relevant.
- `true`: ignores unlabeled documents when computing precision.

The response can list unrated documents under `unrated_docs`. This list is useful for collecting missing labels in the next annotation round. Do not treat all unlabeled documents as irrelevant by default when qrels coverage is incomplete.

## 4. Supported Metrics

Each metric captures a different aspect of ranking. Choose metrics matching the user behavior you aim to optimize; no single number captures total search quality.

### 4.1. Precision at K (P@k)

Precision@k measures the share of relevant documents in the top `k` results:

\[
P@k = \frac{\text{number of relevant documents in top k}}{k}
\]

For example, if 4 out of the top 5 documents are rated relevant, P@5 = 0.8.

API:

```json
{
  "precision": {
    "k": 5,
    "relevant_rating_threshold": 2,
    "ignore_unlabeled": false
  }
}
```

`relevant_rating_threshold: 2` means ratings of 2 or higher count as relevant. P@k is easy to explain and fits when the team needs to know how many first-page results are useful.

Limitation: P@k does not distinguish positions within the top `k`. A list with a relevant result at position 1 and a list with a relevant result at position `k` can share the exact same precision.

### 4.2. Recall at K (R@k)

Recall@k measures the fraction of known relevant documents retrieved in the top `k`:

\[
R@k = \frac{\text{number of relevant documents in top k}}{\text{total rated relevant documents}}
\]

For example, if 8 relevant documents exist in qrels and top 10 finds 4 of them, R@10 = 0.5.

API:

```json
{
  "recall": {
    "k": 10,
    "relevant_rating_threshold": 2
  }
}
```

Recall helps when users need to discover many matching results, such as document lookup or large catalogs. Recall quality depends on judgment completeness: if many relevant documents remain unjudged, the denominator does not reflect the full corpus.

Like precision, Recall@k does not consider specific ordering inside the top `k`.

### 4.3. Mean Reciprocal Rank (MRR)

MRR evaluates the position of the **first relevant result**. For a single query, reciprocal rank is the reciprocal of the first relevant document's rank:

\[
RR = \frac{1}{\text{rank of first relevant result}}
\]

MRR is the average RR across all queries:

\[
MRR = \frac{1}{N}\sum_{i=1}^{N} RR_i
\]

Example:

| Rank of First Relevant Result | Reciprocal Rank |
| ---: | ---: |
| 1 | 1.00 |
| 2 | 0.50 |
| 3 | 0.33 |
| 5 | 0.20 |
| Not in top k | 0 |

API:

```json
{
  "mean_reciprocal_rank": {
    "k": 10,
    "relevant_rating_threshold": 2
  }
}
```

MRR fits navigational queries or question lookups where users usually only need to locate one correct first result. It does not capture the quality of multiple relevant results beyond rank 1.

### 4.4. Discounted Cumulative Gain (DCG) and NDCG

DCG accounts for both relevance grade and rank position. A high-rating document near the top contributes more points than a similar document lower down.

A common DCG formula:

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Where `rel_i` is the rating of the document at position `i`. NDCG normalizes DCG against the ideal ordering:

\[
NDCG@k = \frac{DCG@k}{IDCG@k}
\]

The API uses `dcg` with `normalize: true` to compute Normalized DCG:

```json
{
  "dcg": {
    "k": 10,
    "normalize": true
  }
}
```

NDCG fits when relevance is graded (such as 0, 1, 2, 3) and ordering matters—for instance, highly relevant items must appear above partially relevant ones.

### 4.5. Expected Reciprocal Rank (ERR)

ERR models a user scanning results from top to bottom and stopping once a document satisfies their need. It uses graded relevance; a highly relevant result near the top lowers the probability that the user keeps inspecting subsequent results.

API:

```json
{
  "expected_reciprocal_rank": {
    "maximum_relevance": 3,
    "k": 10
  }
}
```

`maximum_relevance` is required and must equal the highest relevance grade in your judgments. ERR suits answer-seeking or navigational search where users stop after finding a satisfactory result. It fits exploratory search less well, where users want to review many relevant items.

### 4.6. Choosing Metrics by Goal

| Product Goal | Metric to Consider |
| --- | --- |
| Many results on the first page must be useful | Precision@k |
| Retrieve as many relevant documents as possible | Recall@k |
| One correct result must appear early | MRR |
| Multi-grade relevance ranking, best results at top | NDCG@k |
| Users typically stop upon finding one good-enough answer | ERR |

In practice, monitor multiple metrics together. For example, raising P@5 can drop R@20 if queries become overly strict. A sound relevance change balances goals rather than maximizing one metric at the expense of user experience.

## 5. Reading the `_rank_eval` Response

A successful response contains key sections:

| Component | Meaning |
| --- | --- |
| `metric_score` | Overall score of the selected metric across the request set. |
| `details` | Per-query results, keyed by request `id`. |
| `details.*.metric_score` | Metric score contributed by that query. |
| `details.*.took` | Search request execution time for that query, in milliseconds. |
| `details.*.hits` | Hit list along with supplied ratings. |
| `details.*.unrated_docs` | Documents returned that have no rating. |
| `details.*.metric_details` | Detailed metric breakdown, e.g., retrieved relevant doc count. |
| `failures` | Queries that encountered execution or evaluation errors, if any. |

Never inspect only the overall `metric_score`. Inspect `details` to find which queries regressed. A strong average can hide severe failures on an important query group.

If `unrated_docs` contains many items, your judgments may not cover enough returned results. Add ratings for those documents and re-run to reduce uncertainty.

`took` in `details` reflects search runtime during evaluation. Treat it as a rough latency indicator, not a substitute for real performance benchmarking under production concurrency, caching, and data distribution.

## 6. Search Quality Tuning Workflow

A repeatable tuning workflow:

```mermaid
flowchart TD
    A["Collect representative queries"] --> B["Create relevance judgments"]
    B --> C["Freeze test suite and corpus"]
    C --> D["Run baseline _rank_eval"]
    D --> E["Analyze errors by query/intent"]
    E --> F["Change one ranking factor"]
    F --> G["Run candidate on same test suite"]
    G --> H{"Metrics and group errors better?"}
    H -->|"No"| I["Rollback or test new hypothesis"]
    I --> F
    H -->|"Yes"| J["Check holdout and latency"]
    J --> K["Canary / A-B test"]
    K --> L["Monitor KPIs and feedback"]
    L --> E
```

### 6.1. Collecting Representative Queries

Sample queries from real logs, strip identifying personal data, and stratify by:

- Frequency: head, torso, and long-tail.
- Intent: exact lookup, discovery, attribute search, navigational.
- Language and orthography: accented, unaccented, typos, abbreviations.
- Current quality: zero results, low clicks, high reformulation, skipped results.
- Business importance: key products/categories, without letting revenue override relevance.

Do not populate the test set only with queries you already know how to handle. An evaluation suite needs hard cases to catch regressions.

### 6.2. Freezing the Baseline

Record:

- Index/mapping/analyzer versions and data.
- Active Query DSL or search template.
- Metric parameters and `k`.
- Query set and ratings.
- Overall results, per-query results, and latency.

If the corpus shifts substantially between two runs, metrics can shift even when the query has not changed. For fair comparisons, keep the corpus stable or record the exact data snapshot/version.

### 6.3. Diagnosing Before Modifying

For every low-scoring query:

1. Inspect top-k results and their ratings.
2. Determine whether relevant documents were missed completely or retrieved but ranked low.
3. Check analyzers/tokenization, queried fields, synonyms, and mappings.
4. Run `_explain` on a specific document to understand its score.
5. Check whether filters mistakenly excluded documents.
6. Classify the error as recall, precision, rank ordering, or source data.

Do not tweak boosts when the true issue is missing documents in the index or analyzers failing to emit the right terms.

### 6.4. Changing One Factor at a Time

Common tuning adjustments:

| Observed Issue | Hypothesis to Test |
| --- | --- |
| Exact title does not rank first | Increase `title` field boost or add a controlled exact-match signal. |
| Synonym search returns no hits | Check synonym set/analyzer and query expansion. |
| Query too broad | Adjust `operator`, `minimum_should_match`, field list, or filters. |
| Model name buried under long description | Add exact identifier/keyword signal or prioritize code fields. |
| Old results rank high | Inspect freshness signals and time-based `function_score`/decay. |
| Out-of-stock products appear first | Add business filters or inventory signals per product policy. |
| One document type overwhelms another | Review boosts, diversification, or intent-specific rules. |

Test one primary hypothesis per iteration. Changing analyzers, synonyms, field boosts, and `function_score` all at once makes it impossible to pinpoint what drove an improvement or regression.

### 6.5. Comparing Candidates on the Same Test Suite

Run baseline and candidate with:

- The same index/corpus or data snapshot.
- The same query IDs and ratings.
- The same metric, threshold, `k`, and unlabeled policy.
- The same pagination settings and ranking-relevant search options.

Vary only the query under test. Record overall and per-query metric deltas. If overall metrics rise while an important query group drops sharply, do not declare the candidate better yet.

### 6.6. Holdout and Online Testing

Offline evaluation sets can overfit if teams tune many boosts on the same queries. Keep a holdout set unused during tuning to validate the final candidate.

After offline evaluation:

- Run a controlled canary or A/B test.
- Track click-through rate, query reformulation, zero-result rate, conversions, or task success depending on goals.
- Track p50/p95/p99 latency, errors, and resource costs.
- Slice by intent/locale instead of looking only at averages.
- Maintain a rollback plan if quality or performance degrades.

Offline judgments and online behavior complement each other. Offline metrics safeguard relevance on labeled queries; online tests reveal real user behavior within the UI and usage context.

## 7. Ways to Tune Relevance in Query DSL

`_rank_eval` does not optimize queries automatically. It measures the quality of the search requests your application sends. Developers must modify queries or data and re-run evaluation.

### 7.1. Boosting Important Fields

Example prioritizing `title` over `description`:

```json
{
  "query": {
    "multi_match": {
      "query": "tai nghe chống ồn",
      "fields": [
        "title^3",
        "description"
      ],
      "type": "best_fields"
    }
  }
}
```

Boosts alter relative scores; `title^3` does not mean results are literally three times as relevant. Validate on a labeled query set.

### 7.2. Separating Mandatory Conditions from Priority Signals

Example keeping only active products while prioritizing `title` matches:

```json
{
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      ],
      "filter": [
        {
          "term": {
            "active": true
          }
        }
      ],
      "should": [
        {
          "term": {
            "brand": {
              "value": "sony",
              "boost": 1.5
            }
          }
        }
      ]
    }
  }
}
```

Here the status filter contributes no score. The `should` clause boosts Sony brand matches; because `must` is present, `should` acts as a ranking signal by default rather than forcing every result to be Sony.

### 7.3. Business Signals and `function_score`

When combining text relevance with business signals like popularity or freshness, use `function_score`. The example below illustrates time decay:

```json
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
              "scale": "30d",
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

Freshness does not always equal relevance. For queries seeking a specific model, an older product matching the exact model is better than a newer mismatched one. Add decay only when intent and data indicate recency truly matters, and evaluate all impacted query cohorts.

### 7.4. Using the Explain API to Understand a Specific Result

```http
GET /products/_explain/p-101
{
  "query": {
    "multi_match": {
      "query": "tai nghe chống ồn",
      "fields": [
        "title^3",
        "description"
      ]
    }
  }
}
```

The Explain API shows why a document matched and which components contributed to its score. Use it to diagnose specific documents; never invoke it on every hit in production traffic due to large payloads and overhead.

## 8. Template-Based Ranking Evaluation

If multiple queries share a search template structure differing only in parameters, `_rank_eval` supports declaring `templates`, after which each request references `template_id` and supplies `params`.

Example:

```json
{
  "templates": [
    {
      "id": "product_text_search",
      "template": {
        "inline": {
          "query": {
            "multi_match": {
              "query": "{{query_string}}",
              "fields": [
                "title^3",
                "description"
              ]
            }
          }
        }
      }
    }
  ],
  "requests": [
    {
      "id": "headphones_query",
      "template_id": "product_text_search",
      "params": {
        "query_string": "tai nghe chống ồn"
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "p-101",
          "rating": 3
        }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 10,
      "normalize": true
    }
  }
}
```

Template-based evaluation avoids repeating identical query structures across the test suite. You can reference stored search templates saved on the cluster by template ID instead of inline definitions. Whenever a template changes, record its version so you know which logic each evaluation run tested.

## 9. REST API Lab: Evaluating Product Search

This lab uses a dedicated index `lab_search_rank_010`. Run the `HEAD` request separately first. Run `PUT` only if the index does not exist yet; if someone else is already using the name, pick another name and update all requests consistently. Create/delete operations are strictly for learning environments.

### Step 1 — Check and Create the Index

```http
HEAD /lab_search_rank_010
```

If the index does not exist:

```http
PUT /lab_search_rank_010
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "dynamic": "strict",
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text",
        "analyzer": "standard"
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "category": {
        "type": "keyword"
      },
      "active": {
        "type": "boolean"
      },
      "price": {
        "type": "long"
      }
    }
  }
}
```

The lab uses one shard and zero replicas to run on a single-node environment. Production must size shards/replicas for load and availability requirements.

### Step 2 — Index Five Sample Products

```http
PUT /lab_search_rank_010/_doc/p-101?refresh=wait_for
{
  "product_id": "p-101",
  "title": "Tai nghe Bluetooth chống ồn chủ động",
  "description": "Tai nghe ANC có micro khử tiếng ồn và pin 30 giờ",
  "category": "audio",
  "active": true,
  "price": 2500000
}

PUT /lab_search_rank_010/_doc/p-102?refresh=wait_for
{
  "product_id": "p-102",
  "title": "Tai nghe chụp tai không dây",
  "description": "Chống ồn chủ động ANC, kết nối Bluetooth và pin 40 giờ",
  "category": "audio",
  "active": true,
  "price": 1800000
}

PUT /lab_search_rank_010/_doc/p-103?refresh=wait_for
{
  "product_id": "p-103",
  "title": "Loa Bluetooth chống nước",
  "description": "Loa di động chống nước, âm bass mạnh và pin lâu",
  "category": "audio",
  "active": true,
  "price": 1200000
}

PUT /lab_search_rank_010/_doc/p-104?refresh=wait_for
{
  "product_id": "p-104",
  "title": "Tai nghe có dây stereo",
  "description": "Tai nghe dây có micro, đệm tai mềm",
  "category": "audio",
  "active": true,
  "price": 350000
}

PUT /lab_search_rank_010/_doc/p-105?refresh=wait_for
{
  "product_id": "p-105",
  "title": "Bàn phím cơ không dây",
  "description": "Bàn phím Bluetooth dành cho góc làm việc",
  "category": "accessories",
  "active": true,
  "price": 950000
}
```

Fixed IDs let you rerun write requests without creating duplicates. `refresh=wait_for` makes data immediately available for lab searches; do not force per-document refreshes in production ingest workloads.

### Step 3 — Inspect Baseline Search

```http
GET /lab_search_rank_010/_search
{
  "query": {
    "multi_match": {
      "query": "tai nghe chống ồn",
      "fields": [
        "title^3",
        "description"
      ]
    }
  }
}
```

Observe `_id`, `_score`, `title`, and `description`. Record this baseline before changing boosts or query logic.

### Step 4 — Prepare the Query Set and Ratings

The test suite has three representative queries. Lab rating scale:

- `3`: highly relevant.
- `2`: relevant.
- `1`: partially relevant.
- `0`: not relevant.

The ratings below are simulated judgments for API practice; in real projects, labels must be evaluated against user needs.

| Query ID | Query | `p-101` | `p-102` | `p-103` | `p-104` | `p-105` |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `noise_cancel` | `tai nghe chống ồn` | 3 | 2 | 0 | 1 | 0 |
| `waterproof_speaker` | `loa bluetooth chống nước` | 0 | 0 | 3 | 0 | 0 |
| `long_battery_headset` | `tai nghe chụp tai pin lâu` | 1 | 3 | 0 | 0 | 0 |

Each query has its own ratings set, even when the same documents appear across multiple queries.

### Step 5 — Run NDCG@5 with `_rank_eval`

```http
POST /lab_search_rank_010/_rank_eval
{
  "requests": [
    {
      "id": "noise_cancel",
      "request": {
        "query": {
          "multi_match": {
            "query": "tai nghe chống ồn",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      },
      "ratings": [
        { "_index": "lab_search_rank_010", "_id": "p-101", "rating": 3 },
        { "_index": "lab_search_rank_010", "_id": "p-102", "rating": 2 },
        { "_index": "lab_search_rank_010", "_id": "p-103", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-104", "rating": 1 },
        { "_index": "lab_search_rank_010", "_id": "p-105", "rating": 0 }
      ]
    },
    {
      "id": "waterproof_speaker",
      "request": {
        "query": {
          "multi_match": {
            "query": "loa bluetooth chống nước",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      },
      "ratings": [
        { "_index": "lab_search_rank_010", "_id": "p-101", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-102", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-103", "rating": 3 },
        { "_index": "lab_search_rank_010", "_id": "p-104", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-105", "rating": 0 }
      ]
    },
    {
      "id": "long_battery_headset",
      "request": {
        "query": {
          "multi_match": {
            "query": "tai nghe chụp tai pin lâu",
            "fields": [
              "title^3",
              "description"
            ]
          }
        }
      },
      "ratings": [
        { "_index": "lab_search_rank_010", "_id": "p-101", "rating": 1 },
        { "_index": "lab_search_rank_010", "_id": "p-102", "rating": 3 },
        { "_index": "lab_search_rank_010", "_id": "p-103", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-104", "rating": 0 },
        { "_index": "lab_search_rank_010", "_id": "p-105", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 5,
      "normalize": true
    }
  }
}
```

The `dcg` metric with `normalize: true` returns NDCG@5. Output includes an overall metric and `details` per query ID. Do not assume an expected score beforehand because results depend on actual hit order, analyzers, Elasticsearch version, and index configuration.

### Step 6 — Run Precision@3

Use the same query set and ratings from Step 5, changing `metric` to:

```json
{
  "precision": {
    "k": 3,
    "relevant_rating_threshold": 2,
    "ignore_unlabeled": false
  }
}
```

With threshold 2, documents rated 2 or 3 count as relevant. `ignore_unlabeled: false` treats returned yet unrated documents as irrelevant; in this lab, all five documents are rated for each query.

### Step 7 — Compare a Boost Candidate

Suppose the hypothesis under test is that `title` should carry more weight. Build a candidate query by changing:

```json
{
  "multi_match": {
    "query": "tai nghe chống ồn",
    "fields": [
      "title^5",
      "description"
    ]
  }
}
```

Re-run **all** three queries with identical ratings and the same NDCG@5 metric. Only the `title` boost changed from `3` to `5`. Compare:

- Overall `metric_score`.
- `details.noise_cancel.metric_score`.
- `details.waterproof_speaker.metric_score`.
- `details.long_battery_headset.metric_score`.
- `hits` and `unrated_docs` lists.

If NDCG rises on the noise-cancelling query yet drops on the speaker query, the change may be prioritizing `title` in a way that hurts another intent. Never draw conclusions solely from the query that inspired the hypothesis.

### Step 8 — Inspect Details and Add Missing Labels

In the response, examine:

- `metric_score`: overall metric quality.
- `details`: per-query contribution.
- `hits`: result ordering along with assigned ratings.
- `unrated_docs`: documents returned without a rating.
- `failures`: which requests failed to execute and why.

If `unrated_docs` exist, add judgments and rerun. If `failures` appear, fix the request or mapping before comparing candidates.

### Step 9 — Clean Up the Lab Index

Check document count and mapping:

```http
GET /lab_search_rank_010/_count
GET /lab_search_rank_010/_mapping
```

Delete only after confirming the index holds your own practice data and is no longer needed for reference:

```http
DELETE /lab_search_rank_010
```

This deletes the entire lab index and sample documents. Never use wildcards, and never delete application indices or data directories/Docker volumes to clean up a lesson.

## 10. Common Evaluation Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Metric increases yet users are unhappy | Unrepresentative test queries or ratings misaligned with needs | Add real queries, stratify intents, and review annotation guidelines. |
| High P@k yet right results sit at the end of top k | Precision ignores rank order inside top k | Track MRR or NDCG. |
| Low Recall | Query too strict, missing synonyms, wrong filter exclusion, or incomplete qrels | Check per-query recall and judgment coverage. |
| Low NDCG despite many relevant results | Highly relevant documents sit at lower positions | Inspect boosts, field matches, analyzers, and scoring. |
| Many `unrated_docs` | Returned documents lack ratings | Add ratings or set a clear unlabeled policy. |
| Queries in `failures` | Invalid query body/template or missing index | Inspect each query's specific error before comparing metrics. |
| Baseline and candidate hard to compare | Differing corpus, metric, `k`, or ratings | Freeze all inputs except the factor under test. |
| One query improves while another cohort drops | Over-tuning to a single query | Slice by intent/locale and use a holdout set. |
| Good offline, poor online | UI, latency, price, stock, or real behavior differs from judgments | Pair with A/B tests and online KPIs. |
| `_rank_eval` runs slowly | Large query set, complex queries, or large corpus | Batch reasonably, time individual queries, and optimize queries first. |

### 10.1. Do Not Use `_score` as a Probability

`_score` indicates relative fit for a given query and scoring configuration. It is not the probability that a document is correct. Do not compare `_score` directly across two different queries as though they shared the same scale.

Evaluate rankings using hit ordering and relevance judgments, not raw score numbers. Use `_explain` to understand one document, then `_rank_eval` to evaluate the full query set.

### 10.2. Do Not Optimize on a Single Query

If a title boost improves one query while degrading many others, the system may be overfitting. Always inspect per-query scores, intent groups, and the holdout set before accepting a change.

### 10.3. Distinguish Ranking Bugs from Data Bugs

If a document is absent from the index, an analyzer stripped an important term, or a mapping has the wrong type, adjusting boosts will never fix the root cause. Verify ingestion, mappings, analyzers, and source data before tuning scores.

## 11. Pre-Production Ranking Change Checklist

1. Does the query set represent real traffic, intents, languages, and long-tail queries?
2. Are ratings assigned against each query's specific user need?
3. Does the relevance scale have clear guidelines applied consistently?
4. Do baseline and candidate share the same corpus, query set, ratings, metric, and `k`?
5. Have you inspected both aggregate metrics and per-query/per-group metrics?
6. Have you checked `unrated_docs` and `failures`?
7. Does the change improve the holdout set?
8. Are p95/p99 latency, errors, and resource costs within bounds?
9. Have you run a canary/A-B test and defined online KPIs?
10. Can you roll back the query/template or configuration if quality drops?
11. Have you recorded query, mapping, analyzer, and judgment versions for reproducibility?

## 12. Reinforcement Exercises

1. **Create qrels:** select 10 product search queries and assign 0–3 ratings to at least 5 documents per query. Explain each query's user need.
2. **Compare metrics:** run Precision@5, Recall@5, MRR@10, and NDCG@10 on the same test suite. Why can a reordering improve NDCG while leaving precision unchanged?
3. **Unlabeled:** remove the rating for one document appearing in top k. Compare Precision with `ignore_unlabeled: false` vs. `true`.
4. **Boost tuning:** compare `title^1`, `title^3`, and `title^5`. Record overall metrics, per-query metrics, and regressions.
5. **Synonyms:** add synonyms for a query cohort. Identify which queries gained recall and which gained false positives.
6. **Templates:** convert queries sharing the same structure to template-based evaluation passing the query string via `params`.
7. **Holdout:** split judgments into a tuning set and a holdout set. Explain why boosts should not be chosen solely on the tuning set.
8. **Online experiment:** propose an A/B test with guardrails for latency, zero-result rate, and conversion/task success.

**Completion Criteria:** Learners can construct a query set and relevance judgments, invoke `_rank_eval` properly, explain P@k/R@k/MRR/NDCG/ERR, analyze responses, run fair baseline/candidate comparisons, and describe a tuning workflow incorporating holdout sets and online validation.

## 13. Official References

- [Elastic — Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic — Evaluate ranked search results API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval)
- [Elastic — Multi-match query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-multi-match-query)
- [Elastic — Function score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-function-score-query)
- [Elastic — Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain)

Metric parameters, response structures, and API behaviors should be verified against your **running Elasticsearch version**. Judgment sets are controlled approximations of user needs; pair offline evaluation with production experimentation and monitoring before rolling out ranking changes.
