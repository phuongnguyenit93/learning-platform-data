# Testing Ranking Scores with Labeled Data

The relevance score Elasticsearch returns in the `_score` field helps order results for a query. However, a high `_score` value does not automatically prove results satisfy the searcher's needs. To know whether changing a query, analyzer, boost, or ranking logic genuinely improves quality, you need a representative query set and labeled relevance judgments.

Elasticsearch provides the Ranking Evaluation API at the `/_rank_eval` endpoint. The API takes each query together with a list of judged documents, runs the queries against the current index, and computes metrics such as Precision at K, Recall at K, Mean Reciprocal Rank, Discounted Cumulative Gain, and Expected Reciprocal Rank.

This lesson belongs to the **Testing** chapter of the DATABASE_ENGINE_SEARCH_ELASTICSEARCH module. It guides you through building labeled data, choosing metrics aligned with search goals, calling `_rank_eval`, interpreting responses, and integrating ranking evaluation into a regression testing workflow.

## 1. Why is labeled data needed?

A query can return many documents, yet not every document is useful. For example, suppose a user searches for "giày chạy bộ nữ chống nước" (waterproof women's running shoes):

- A waterproof women's running shoe in the right size and still in stock is highly relevant.
- A non-waterproof women's running shoe is only partially relevant.
- A men's shoe or a pair of sandals does not meet the need.
- An article on how to clean shoes may share keywords but is not a product the user wants to buy.

Elasticsearch computes `_score` from the query, similarity model, and configured ranking factors. It has no direct knowledge of business labels like "highly relevant," "partially relevant," or "irrelevant." Those labels must come from human judgments or a validated relevance source.

Ranking tests answer these questions:

- Do relevant documents appear within the top K?
- Are the best results near the top of the list?
- Are highly relevant documents ranked above partially relevant ones?
- Does a query change improve multiple query groups or only a few queries?
- Does an improvement degrade search quality in another segment?

Do not evaluate ranking merely by checking that the query executes, returns non-empty hits, or yields higher `_score` values. The goal is to measure result-list ordering quality against a defined search intent.

## 2. Three components of a ranking evaluation suite

Evaluating quality requires three components:

| Component | Contents | Example |
|---|---|---|
| Document set | Index or data stream holding the searchable data | Product catalog |
| Representative query set | Queries real users actually enter | "giày chạy bộ nữ", "BK-100", "áo khoác chống nước" |
| Relevance judgments | Labels evaluating documents per query | Document A = 3, B = 2, C = 0 |

Judgments must be bound to a **query-document pair**, because the same document can be highly relevant for one query and irrelevant for another.

Example:

| Query | Document | Rating | Reason |
|---|---|---:|---|
| giày chạy bộ nữ | shoe-101 | 3 | Right product type and target audience |
| giày chạy bộ nữ | shoe-102 | 2 | Right type but missing an important attribute |
| giày chạy bộ nữ | shoe-103 | 0 | Not a running shoe |
| áo khoác chống nước | shoe-101 | 0 | Unrelated to jackets |

Elasticsearch `_rank_eval` accepts labels as `_index`, `_id`, and `rating`. For a data stream, `_index` in each rating must be the name of the backing index containing the document.

## 3. Building a representative query set

The evaluation query set should reflect diverse search intents, not only easy queries or queries with abundant hits.

An e-commerce catalog might group queries into categories:

| Query group | Example | What to evaluate |
|---|---|---|
| Exact identifier | `BK-100` | SKU or product code ranks first |
| Short keywords | `laptop` | Popular and diverse results |
| Multi-attribute | `laptop gaming 32gb ram` | Combining multiple conditions |
| Critical attribute | `giày chạy bộ nữ chống nước` | Prioritizing the exact intent |
| Synonyms | `điện thoại` / `smartphone` | Analyzers and synonyms |
| Typos | `samsng galaxy` | Fuzzy matching or spell correction |
| Long-tail | `áo khoác nam nhẹ đi mưa` | Handling infrequent queries |
| Zero relevant matches | `phụ tùng cho mẫu chưa bán` | Avoiding misleading results |
| Filtered queries | `laptop` + brand/category/price | Combining queries and filters |

Pull queries from search logs stripped of personally identifiable information, user research data, or business scenarios defined by the product team. Do not select all queries around the keywords that a new query tweak happens to optimize, as such a test set is easily biased.

### Stratification and sampling

Stratify queries by intent group, language, length, frequency, category, and difficulty. Then sample across each stratum so the test set is not dominated by a handful of head queries.

You can maintain two splits:

- **Development set:** used frequently to iterate on queries, analyzers, boosts, and rescoring.
- **Holdout test set:** kept separate for final pre-release validation; not used continuously for tuning.

If multiple queries are near-identical variants, place them in the same group during splitting to prevent near-duplicate queries from leaking across development and holdout sets.

## 4. Designing a relevance rating scale

Elasticsearch allows integer ratings on a team-defined scale. For binary metrics such as Precision, Recall, and MRR, 0/1 works. For DCG/NDCG and ERR, graded labels capture finer degrees of relevance.

An example rubric for product search:

| Rating | Label | Criteria |
|---:|---|---|
| 0 | Irrelevant | Wrong product type or fails to satisfy intent |
| 1 | Weakly relevant | Shares some keywords but misses core need |
| 2 | Relevant | Right type and satisfies most requirements |
| 3 | Highly relevant | Directly satisfies intent and critical attributes |

The rubric must be clearly written, include examples for each level, and be applied consistently. If a query asks for "laptop gaming 32GB RAM," a product with only 8GB RAM should not receive a 3 even if its title contains "laptop gaming."

### Do not confuse unlabeled with irrelevant

Distinguish three states:

- Rating `0`: an assessor reviewed the document and concluded it is irrelevant.
- Rating greater than `0`: the document was judged and assigned its relevance grade.
- Unrated: the document has not yet been judged.

An unrated document is not automatically irrelevant. Equating the two states can depress metrics or skew comparisons due to incomplete judgment coverage.

### Labeling workflow

1. Build a candidate pool from multiple query versions or retrieval systems.
2. Merge candidate documents and deduplicate by index and ID.
3. Shuffle document order before presenting to assessors.
4. Hide information about which system or query version retrieved each document.
5. Judge against the rubric based on query intent.
6. Route difficult or disputed cases to a second assessor.
7. Record the label, assessor, rubric version, and evaluation timestamp.

Labeling only the documents returned by the current query biases the qrels toward the existing system. Candidate pooling across baseline and candidate systems widens coverage, though unrated documents still need monitoring in subsequent runs.

## 5. Storing relevance judgments

Manage labels in an independent, versioned, and reproducible dataset. A simple qrels table might look like:

| `query_id` | `query_text` | `index_name` | `doc_id` | `rating` | `rubric_version` |
|---|---|---|---|---:|---|
| q-001 | giày chạy bộ nữ | products | shoe-101 | 3 | v1 |
| q-001 | giày chạy bộ nữ | products | shoe-102 | 2 | v1 |
| q-001 | giày chạy bộ nữ | products | shoe-103 | 0 | v1 |
| q-002 | laptop gaming 32gb ram | products | laptop-201 | 3 | v1 |
| q-002 | laptop gaming 32gb ram | products | laptop-202 | 1 | v1 |

Do not store only `doc_id` if multiple indices may share overlapping IDs. The index-and-ID pair uniquely identifies the judged document.

When documents are deleted, reindexed, or change IDs, update the qrels or maintain an old-to-new ID mapping mechanism. Labels pointing to nonexistent documents can break evaluations or misrepresent the live dataset.

Version qrels alongside:

- Query set and query intents.
- Rubric and rating definitions.
- Index snapshot or data version.
- Relevant analyzer, synonym, and mapping versions.
- Query template or query-building application version.
- Labeling date and quality-control metadata.


## 6. Choosing metrics aligned with goals

No single metric captures every search pattern. Choose metrics based on how users consume results:

| Metric | What it measures | Best suited when |
|---|---|---|
| Precision@K | Share of relevant results in top K | Users want a short list with few bad results |
| Recall@K | Share of all relevant documents found in top K | Need to retrieve enough relevant items or products |
| MRR | Rank position of the first relevant result | Users typically pick the first matching result |
| DCG/NDCG | Relevance accounting for position and graded ratings | Need highly relevant documents prioritized near the top |
| ERR | Models a user scanning sequentially and stopping once satisfied | Navigational or single-best-answer queries |

### Precision at K

Precision@K measures the fraction of relevant documents among the top K results:

`P@K = (relevant documents in top K) / K`

For example, if 3 of the top 5 documents meet the chosen relevance threshold, Precision@5 is 0.6. This metric is easy to explain, though it does not distinguish between a relevant document at rank 1 versus rank 5.

In Elasticsearch, `relevant_rating_threshold` sets the minimum rating required for a document to count as relevant (default is 1). For Precision, `ignore_unlabeled` controls unrated documents: `false` (default) treats them as irrelevant; `true` excludes them from both numerator and denominator.

For Precision, Recall, and MRR, `k` defaults to 10 and `relevant_rating_threshold` defaults to 1. Declare both explicitly in tests so results do not silently rely on defaults when readers or API versions change.

### Recall at K

Recall@K measures the portion of judged relevant documents captured in the top K relative to all relevant documents labeled for that query:

`Recall@K = (relevant documents in top K) / (total judged relevant documents)`

If qrels contain 8 relevant documents and the top 10 return 5 of them, Recall@10 is 0.625. Recall depends heavily on judgment completeness. If many relevant documents remain unrated, the denominator is incomplete and does not reflect the full corpus.

### Mean Reciprocal Rank

MRR measures the position of the first relevant result per query:

`RR = 1 / (rank of first relevant result)`

`MRR = average RR across all queries`

If the first relevant hit is at rank 1, reciprocal rank is 1; at rank 4, it is 0.25. If no relevant hit appears within K, the query contributes 0. MRR fits queries expecting a single answer or primary item that users want quickly.

### DCG and NDCG

DCG accounts for both rating grade and document position. High-rating documents near the top contribute more than equally rated documents deeper down. When `normalize: true` is enabled, Elasticsearch computes Normalized Discounted Cumulative Gain (NDCG), normalizing against the ideal ordering for easier comparison.

Use NDCG when ratings have multiple grades such as 0–3 and distinguishing "highly relevant," "relevant," and "weakly relevant" matters. It is often the best primary metric for product or content search with graded relevance.

### Expected Reciprocal Rank

ERR models a user scanning results from top to bottom and stopping upon finding a satisfying document. It uses graded relevance; the `maximum_relevance` parameter must equal the highest rating used in judgments.

ERR suits navigational queries or queries where users generally seek one best result. For exploratory queries needing multiple relevant documents, inspect NDCG, Recall, or Precision as well.

### Selecting primary and guardrail metrics

Example for a product catalog:

- Primary metric: NDCG@10 because highly relevant products must rank at the top.
- Guardrail metric: Recall@50 to avoid dropping potentially relevant products.
- Top-result metric: MRR@10 for SKU or exact product-name queries.
- Short-list quality metric: Precision@5 for result views showing only the first 5 items.

Do not pick a metric simply because it improves easily. Document why the metric reflects user goals and monitor secondary metrics to surface trade-offs.

## 7. Calling the Elasticsearch Ranking Evaluation API

The Ranking Evaluation API uses `POST /{index}/_rank_eval` or `POST /_rank_eval`. It requires index `read` privileges on the queried data.

Each element in `requests` contains:

- `id`: query identifier used to look up results in the response.
- `request`: a Search API request containing at least Query DSL.
- `ratings`: judgments for that query, each with `_index`, `_id`, and `rating`.

The `metric` section declares the metric to compute. The example below measures Precision@5 across two queries:

~~~http
POST /products/_rank_eval
{
  "requests": [
    {
      "id": "q-001-running-shoes",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "match": {
                  "name": "giày chạy bộ"
                }
              }
            ],
            "filter": [
              {
                "term": {
                  "gender": "women"
                }
              }
            ]
          }
        }
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "shoe-101",
          "rating": 3
        },
        {
          "_index": "products",
          "_id": "shoe-102",
          "rating": 2
        },
        {
          "_index": "products",
          "_id": "shoe-103",
          "rating": 0
        }
      ]
    },
    {
      "id": "q-002-laptop",
      "request": {
        "query": {
          "match": {
            "name": "laptop gaming"
          }
        }
      },
      "ratings": [
        {
          "_index": "products",
          "_id": "laptop-201",
          "rating": 3
        },
        {
          "_index": "products",
          "_id": "laptop-202",
          "rating": 1
        }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 5,
      "relevant_rating_threshold": 2,
      "ignore_unlabeled": false
    }
  }
}
~~~

In this example, ratings of 2 or higher count as relevant. Rating 0 is still an intentional judgment. Any document absent from `ratings` is unrated.

`k` sets the maximum number of results evaluated and overrides the normal `size` of a search request. Thus, you do not need to set `size` separately inside each query when `k` is specified.

When evaluating a data stream, `_index` in each rating must name the actual backing index holding the document. If documents migrate to a new backing index or are reindexed under new IDs, qrels must be updated accordingly.

### Using NDCG@10

To evaluate ordering with graded labels, use `dcg` with `normalize` enabled:

~~~http
POST /products/_rank_eval
{
  "requests": [
    {
      "id": "q-001-running-shoes",
      "request": {
        "query": {
          "match": {
            "name": "giày chạy bộ nữ"
          }
        }
      },
      "ratings": [
        { "_index": "products", "_id": "shoe-101", "rating": 3 },
        { "_index": "products", "_id": "shoe-102", "rating": 2 },
        { "_index": "products", "_id": "shoe-103", "rating": 0 }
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
~~~

In `_rank_eval`, `dcg.normalize: true` is how you request NDCG. Ensure the rating scale is used consistently across queries with the same business meaning.

### Using MRR or ERR

MRR uses a rating threshold to decide which documents count as relevant:

~~~json
{
  "metric": {
    "mean_reciprocal_rank": {
      "k": 10,
      "relevant_rating_threshold": 2
    }
  }
}
~~~

ERR requires specifying the maximum rating:

~~~json
{
  "metric": {
    "expected_reciprocal_rank": {
      "k": 10,
      "maximum_relevance": 3
    }
  }
}
~~~

Across these requests, keep `requests` and `ratings` identical and swap the `metric` block to compute each measure. Saving results by metric name lets you compare runs without mixing configurations.

## 8. Using query templates for large test sets

When many queries share the same structure, you can declare templates and pass parameters per request. This avoids repeating Query DSL and ensures the test suite mirrors the application's actual query template.

~~~http
POST /products/_rank_eval
{
  "templates": [
    {
      "id": "product-name-match",
      "template": {
        "inline": {
          "query": {
            "match": {
              "name": {
                "query": "{{search_text}}"
              }
            }
          }
        }
      }
    }
  ],
  "requests": [
    {
      "id": "q-running",
      "template_id": "product-name-match",
      "params": {
        "search_text": "giày chạy bộ nữ"
      },
      "ratings": [
        { "_index": "products", "_id": "shoe-101", "rating": 3 },
        { "_index": "products", "_id": "shoe-102", "rating": 2 }
      ]
    },
    {
      "id": "q-laptop",
      "template_id": "product-name-match",
      "params": {
        "search_text": "laptop gaming"
      },
      "ratings": [
        { "_index": "products", "_id": "laptop-201", "rating": 3 },
        { "_index": "products", "_id": "laptop-202", "rating": 1 }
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
~~~

Templates can be declared inline or reference stored search templates. Test templates the exact way the application builds queries; if production uses filters, `function_score`, `rescore`, or synonyms, the evaluation suite must reflect those components.

## 9. Reading the `_rank_eval` response

The response includes the overall metric score, per-query details, and failure information if any occurred. Key fields:

| Field | Meaning |
|---|---|
| `metric_score` | Overall evaluation metric score or per-query contribution |
| `details` | Per-query results keyed by request ID |
| `took` | Search request execution time for the query, in milliseconds |
| `hits` | Returned results along with ratings if judgments exist |
| `unrated_docs` | Documents appearing in results without a rating |
| `metric_details` | Additional metric-specific numbers, such as relevant docs retrieved |
| `failures` | Errors encountered while executing one or more queries |

Abbreviated example response:

~~~json
{
  "metric_score": 0.72,
  "details": {
    "q-001-running-shoes": {
      "metric_score": 0.8,
      "took": 12,
      "hits": [
        {
          "hit": {
            "_index": "products",
            "_id": "shoe-101",
            "_score": 8.12
          },
          "rating": 3
        },
        {
          "hit": {
            "_index": "products",
            "_id": "shoe-103",
            "_score": 6.35
          },
          "rating": 0
        }
      ],
      "unrated_docs": [
        {
          "_index": "products",
          "_id": "shoe-109"
        }
      ],
      "metric_details": {
        "precision": {
          "relevant_docs_retrieved": 1,
          "docs_retrieved": 3
        }
      }
    }
  },
  "failures": {}
}
~~~

Numbers in the example only illustrate the response structure. When reviewing real results:

1. Check the overall `metric_score` for the general trend.
2. Inspect `details` to find which queries gained or dropped sharply.
3. Inspect `hits` to see which documents occupy the top positions.
4. Review `unrated_docs` to fill in missing judgments.
5. Check `failures` to separate broken queries from poorly ranked queries.
6. Treat `took` as search execution timing during that evaluation, not as a substitute for high-load performance benchmarks.

`_score` on each hit is the query's internal relevance score. `metric_score` is the ranking evaluation score derived from judgments. The two values mean different things and cannot be compared directly.


## 10. Comparing baseline and candidate

To determine whether a ranking change helps, run the exact same query set and qrels against two query versions:

- **Baseline:** the query currently in use.
- **Candidate:** the new query with modified analyzers, boosts, `function_score`, `rescore`, or filters.

Every comparison must keep the same index snapshot, query set, ratings, metric, and K. If index data changes between runs, metrics can shift due to catalog changes rather than the query.

Workflow:

1. Record the baseline Query DSL.
2. Record the candidate Query DSL.
3. Send the same `requests` and `ratings` to `_rank_eval` with the chosen metric.
4. Store overall and per-query metrics.
5. Compute the delta (`candidate - baseline`).
6. Examine which queries improved, which degraded, and which intent groups were affected.
7. Accept the change only when the primary metric improves and guardrail metrics do not drop past defined limits.

Run two separate `_rank_eval` requests—one for baseline and one for candidate. If the application uses stored search templates, each run must reference its corresponding template version.

### Example comparison table

| Query group | Baseline NDCG@10 | Candidate NDCG@10 | Delta |
|---|---:|---:|---:|
| Exact identifier | 0.98 | 0.99 | +0.01 |
| Short keywords | 0.72 | 0.76 | +0.04 |
| Multi-attribute | 0.68 | 0.73 | +0.05 |
| Long-tail | 0.61 | 0.57 | -0.04 |
| Zero relevant matches | 0.90 | 0.90 | 0.00 |

The candidate improves several groups but drops on long-tail queries. Do not ship based solely on the overall score; investigate why multi-attribute queries improved while long-tail dropped. Perhaps the candidate over-boosted common tokens or synonyms introduced false positives.

### Per-query and cohort analysis

`details` in the response provides per-query scores. Export this data and group by intent, category, language, or frequency for offline analysis outside Elasticsearch.

Track:

- Mean score per cohort.
- Count of improved vs. degraded queries.
- Largest per-query regressions.
- Share of queries with zero relevant results in top K.
- Share of queries with many unrated documents.
- Query execution times when latency budgets apply.

Never let a few high-volume query groups mask regressions in rare but business-critical query cohorts.

## 11. Controlling judgment coverage and label quality

A metric is only as trustworthy as its judgments. Control both document coverage and inter-assessor consistency.

### Monitoring `unrated_docs`

`unrated_docs` identifies documents returned in search results that have no rating. This feeds the backlog for adding missing judgments to the test set.

With Precision, `ignore_unlabeled: false` treats unrated documents as irrelevant. This works when the candidate pool has been thoroughly labeled. If coverage is low, the metric can unfairly penalize good documents that simply have not been reviewed yet.

Setting `ignore_unlabeled: true` drops unrated documents from the Precision calculation. This reduces the penalty from missing labels, but it can artificially inflate Precision if only a small slice of results is rated. Never use this option to mask incomplete qrels.

### Coverage metrics to track

Track internal dataset-quality indicators:

- Judgment coverage: share of top-K results that have labels.
- Query coverage: share of queries with sufficient judgments.
- Relevant pool size: count of documents rated relevant per query.
- Zero-relevant queries: queries lacking any relevant document in qrels.
- Assessor disagreement: rate of judgment pairs with disagreement.
- Stale judgment count: judgments pointing to modified or deleted documents.

These ratios are team-managed dataset quality controls; not all of them are emitted natively as standard `_rank_eval` metrics.

### Measuring inter-annotator agreement

For critical queries, have two assessors independently judge the same set of documents. When disagreement is high, clarify the rubric, add examples, or escalate edge cases to a senior assessor.

For categorical labels, Cohen's kappa can be used; for ordinal relevance scales, weighted kappa accounts for distance between rating levels. Never treat a single agreement score as proof that labels are right; review actual disagreement cases.

## 12. Building a ranking regression gate

You can integrate `_rank_eval` into the test pipeline whenever query templates or relevance settings change.

A typical regression gate:

~~~mermaid
flowchart TD
    A["Change query / analyzer / boost"] --> B["Select fixed index snapshot"]
    B --> C["Load query set and qrels"]
    C --> D["Run _rank_eval for baseline"]
    C --> E["Run _rank_eval for candidate"]
    D --> F["Compare overall metrics"]
    E --> F
    F --> G{"Primary metric meets threshold?"}
    G -->|"No"| H["Fail pipeline and inspect degraded queries"]
    G -->|"Yes"| I{"Guardrail metrics free of regression?"}
    I -->|"No"| H
    I -->|"Yes"| J["Save report and allow next stage"]
~~~

Example release policy:

- Overall NDCG@10 must not decrease relative to baseline.
- Recall@50 must not drop beyond the agreed threshold.
- No critical cohort drops past its warning threshold.
- Zero-relevant-result query rate does not increase.
- No query errors in `failures`.
- Judgment coverage meets the minimum threshold.

Exact thresholds depend on the product and query-set variance. For example, you might require NDCG@10 not to drop by more than 0.01, though that number is illustrative; calibrate thresholds using historical runs and user-noticeable effect sizes.

### Using paired comparisons

Baseline and candidate must be evaluated over the exact same query IDs. Compute per-query deltas and use paired bootstrapping across queries to estimate confidence intervals for improvements.

Do not bootstrap individual document pairs as if they were independent when multiple documents belong to the same query. The sampling unit should be the query or independent query group per your study design. If the query set contains near-duplicate query variants, consider cluster/group sampling so certainty is not overstated.

## 13. Combining offline evaluation and online measurement

Offline ranking evaluation is fast, repeatable, and zero-risk to users. However, it measures quality only on the collected query set and judgments.

Online measurement observes real user behavior such as:

- Click-through rate (CTR).
- Add-to-cart or conversion rate.
- Reformulation rate: how often users rephrase queries.
- Search abandonment: users leaving the search page without interacting.
- Time to successful result: how long until a user finds a satisfactory match.

Clicks are not pure relevance labels. Display position, product images, pricing, promotions, and UI layout all influence clicks. Therefore, combine offline judgments with A/B tests or interleaving whenever possible, rather than replacing one evaluation method with the other.

Never feed raw click logs directly into qrels without accounting for position bias and exposure bias. An unclicked document may simply never have been seen by the user rather than being irrelevant.

## 14. Limitations to keep in mind when reading scores

- **Incomplete qrels:** unrated documents might actually be relevant; monitor `unrated_docs` and coverage.
- **Unrepresentative query set:** strong scores on head queries do not guarantee quality on long-tail or other-language queries.
- **Subjective labels:** vague rubrics reduce repeatability across assessors.
- **Changing index:** edits to documents, prices, stock status, or mappings break direct comparisons across runs.
- **Metrics miss part of the experience:** high NDCG does not guarantee acceptable latency, business value, or user satisfaction.
- **Overfitting:** tuning repeatedly against the same holdout set turns the test set into a training set.
- **Overall metrics hide cohorts:** an aggregate gain can still conceal a regression in an important query group.
- **Scores are not probabilities:** a higher `_score` does not mean a proportionally higher probability of relevance.

`_rank_eval` evaluates result ordering quality against judgments; it does not train ranking models, generate labels, or prove causality for product changes on its own.

## 15. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| `failures` contains query errors | Broken Query DSL, missing index, or nonexistent field | Inspect error by request ID and run the query alone with the Search API |
| Zero hits despite rated qrels | Overly strict query filter or data not in target index | Check index, alias, filters, and document IDs |
| Many `unrated_docs` | Candidate pool lacks sufficient labels | Add judgments and pool candidates from multiple query variants |
| Low Precision despite decent NDCG | Many weakly relevant hits or high relevance threshold | Review rubric, threshold, and metric choice |
| Low Recall | Query misses relevant docs or qrels hold many relevant docs beyond top K | Inspect retrieval, increase K for diagnosis, and review query expansion |
| Low MRR | First relevant doc ranks deep or is missing | Check top-hit ranking, boosts, and exact matching |
| NDCG drops after change | High-rating documents pushed downward | Compare hits per query and cohort |
| Metrics fluctuate across runs | Index or qrels changed | Pin snapshot and dataset versions |
| Wrong results with data stream | Ratings reference stream name instead of backing index | Capture the actual backing index `_index` of each document |
| High overall metric but users complain | Query set or rubric fails to reflect real needs | Enrich from query logs, review intents, and measure online |

## 16. End-to-end implementation workflow

1. Define user goals and critical query groups.
2. Collect representative queries, scrub PII, and split development/holdout sets.
3. Build a candidate pool across baseline and alternative retrieval methods.
4. Write a 0–3 rating rubric (or suitable scale) and train assessors.
5. Label query-document pairs and adjudicate disagreements.
6. Store qrels with query ID, index, document ID, and data version.
7. Select primary metrics, secondary metrics, and relevance thresholds.
8. Call `_rank_eval` for baseline and candidate against the same index snapshot.
9. Inspect `metric_score`, `details`, `hits`, `unrated_docs`, and `failures`.
10. Analyze by query/cohort, checking coverage and query regressions.
11. Run the regression gate in CI.
12. Post-release, use A/B testing and search analytics to validate user outcomes.

## 17. Ranking evaluation checklist

- [ ] Query set represents real intents, languages, and query lengths.
- [ ] Separate development and holdout sets exist.
- [ ] Every judgment maps to the right query ID, index, and document ID.
- [ ] Relevance rubric clearly defines each rating level.
- [ ] Rating `0` is distinguished from unrated documents.
- [ ] Candidate pool draws from multiple retrieval approaches to reduce bias.
- [ ] Inter-assessor disagreement is checked for important queries.
- [ ] Qrels are versioned alongside index snapshots and query templates.
- [ ] Precision, Recall, MRR, NDCG, or ERR are selected according to goals.
- [ ] `relevant_rating_threshold` is applied consistently.
- [ ] Impact of `ignore_unlabeled` on Precision is understood.
- [ ] `unrated_docs` and `failures` are inspected after every run.
- [ ] Baseline and candidate are compared on the exact same query set and data.
- [ ] Per-query and cohort scores are reviewed, not just overall metrics.
- [ ] Guardrail metrics and regression thresholds are defined.
- [ ] Holdout set is not tuned against repeatedly.
- [ ] Offline evaluation is paired with online measurement.
- [ ] `_score` is never treated as a ranking-quality metric or relevance probability.

## References

- [Elastic: Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic API: Evaluate ranked search results](https://www.elastic.co/docs/api/elasticsearch/operation/operation-rank-eval)
- [Elastic API: Evaluate ranked search results for Elasticsearch 8.x](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-rank-eval)
- [Elastic: Search templates](https://www.elastic.co/docs/solutions/search/search-templates)
- [Elastic: Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search)
