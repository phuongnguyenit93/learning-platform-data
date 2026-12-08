# Re-Measuring Ranking Quality After Every Performance Change

Search optimization often starts with an easy-to-measure goal: reducing response time, increasing queries handled per second, or lowering resource consumption. However, a change that makes a query run faster can still make results less useful. For example, moving a clause from `must` to `filter`, changing shard routing, narrowing the candidate set, or altering query structure can affect both the matched document set and ranking order.

Therefore, every performance change should be evaluated along two independent axes:

- **Execution performance:** how much faster queries run, how well the system handles load, and how resource usage shifts.
- **Ranking quality:** whether relevant documents still appear in the top results and retain their expected positions.

The objective is confirming the change delivers performance gains without degrading search quality beyond an acceptable threshold. Elasticsearch provides the Ranking Evaluation API via the `_rank_eval` endpoint to measure ranking quality across a sample query set and pre-labeled relevance judgments.

## 1. Why Re-Measure After Performance Changes?

Search results emerge from many components: query analysis, Query DSL, filters, similarity, term statistics, index layout, shard routing, rescoring, and existing data. Changing any of these can alter final results.

Common examples:

| Change | Expected Performance Benefit | Risk to Search Quality |
|---|---|---|
| Moving exact-match clauses into filter context | Skips scoring clauses meant purely for filtering | If a clause intended to contribute to `_score` is moved mistakenly, result ordering can shift |
| Reducing queried shards via routing | Cuts fan-out and cluster work | May miss documents stored outside the selected shard; distributed scoring statistics may also differ |
| Lowering `size` or candidate window before rescoring | Fewer documents collected and processed | Good documents may be dropped before rescoring runs |
| Changing `minimum_should_match`, boosts, or `bool` structure | Reduces query branches or execution cost | Alters matched document set or relevance weights |
| Changing analyzers, mappings, or indexing layout | Can reduce search or storage cost | Tokens, term statistics, and query matching behavior can change |
| Changing shard counts or data distribution | Tunes parallelism and shard overhead | Per-shard term statistics can affect BM25 scores and result ordering |
| Disabling or shrinking a rescore step | Cuts late-stage scoring cost | Documents relying on rescore models or secondary signals can drop in rank |

Not every performance optimization alters ranking. For instance, trimming fields returned in `_source` usually only reduces payload size. Even then, regression checks remain valuable: they confirm the assumption that the change only touched data transfer cost holds for your query set.

Never use `_score` alone to conclude quality improved. Scores are internal numbers used to rank within a single query execution; score scales shift whenever queries, indices, or statistics change. What matters is which documents appear, their relative ordering, and how well they satisfy searcher intent.

## 2. Building a Fixed Evaluation Set

Evaluation reliability depends far more on the query set and relevance labels than on the number of metrics tracked. Before optimizing, build a test suite representing how real users search.

### 2.1. Selecting Representative Queries

Collect queries from search logs processed in accordance with your application's data policies, user feedback, critical business flows, and known difficult cases. Stratify queries so the test suite does not consist solely of head queries.

For an online store, a query set might include:

- **Product-name queries:** `tai nghe bluetooth X200`.
- **Attribute queries:** `sạc usb c 65w`.
- **Intent/use-case queries:** `tai nghe chống ồn khi đi máy bay`.
- **Broad queries:** `bàn phím cơ`.
- **Long-tail queries:** a product SKU or rarely searched brand name.
- **Queries with typos or variants:** Vietnamese diacritics, abbreviations, reordered words.
- **Filtered queries:** in-stock items, specific brand, price range, or category.

Stratify across search intent, frequency, difficulty, and product categories. Keep a separate **holdout** set for final validation; avoid tuning repeatedly against one fixed set and treating gains on that single set as complete proof of real-world improvement.

### 2.2. Labeling Relevance Judgments

Each query needs a list of documents judged against the exact intent expressed by that query. A document can be highly relevant for one query and irrelevant for another. Never assign one global relevance label to a document and reuse it across every query.

You can use a graded rating scale such as:

| Rating | Meaning | Example for Query `tai nghe chống ồn` |
|---:|---|---|
| 0 | Irrelevant | Phone charging cable |
| 1 | Partially relevant | Wired earphones without noise cancellation |
| 2 | Relevant | Bluetooth headphones with basic noise cancellation |
| 3 | Highly relevant | Active noise-canceling headphones matching the exact need |

Standardize the scale with labeling guidelines and concrete examples. When multiple raters label data, include disagreement resolution and consistency checks. When the goal is strictly binary relevant vs. irrelevant, `0` and `1` labels may suffice. When distinguishing top matches from partially helpful ones matters, use graded labels.

### 2.3. Avoiding Incomplete Relevance Pooling

A common mistake is labeling only results returned by the current baseline. When a candidate version retrieves a great document the baseline never surfaced, that document lacks a rating. Depending on metric configuration, the evaluator may treat the new result as irrelevant or ignore it.

To reduce bias:

1. Pool candidate documents from multiple query versions or search configurations.
2. Merge candidate lists per query.
3. Rate documents in the pooled list using consistent relevance guidelines.
4. Add ratings for newly surfaced documents reported in `_rank_eval`'s `unrated_docs` field.
5. Version and store judgments alongside dataset versions, queries, and labeling rules for reproducibility.

For Recall@k, pay special attention because the denominator depends on the total known relevant documents in the judgment set. Missing many relevant documents turns computed recall into an estimate over an incomplete label set and can mislead conclusions.

## 3. Choosing Metrics Matching Search Goals

No single metric captures every search experience. Pick a primary metric aligned with desired application behavior, then add secondary metrics to catch trade-offs.

| Metric | Question Answered | When to Use | Caveats to Remember |
|---|---|---|---|
| Precision@k | How many of the top k results are relevant? | Users mainly inspect a short results page and noise must stay low | Ignores relative ordering inside the top k |
| Recall@k | Out of known relevant docs, how many appear in the top k? | Applications needing comprehensive retrieval, e.g., lookup or discovery | Strongly depends on completeness of relevance labels |
| MRR@k | How early does the first relevant result appear? | Navigational queries or questions with one main right answer | Evaluates only the position of the first relevant hit |
| nDCG@k | How well are docs of varying relevance ordered? | Multi-level relevance search prioritizing top matches first | Requires a consistent graded rating scale |
| ERR@k | How likely is a user to find a satisfying doc early under a stopping model? | Sequential browsing where users stop once satisfied | Stopping-behavior model assumptions should fit the product |

### 3.1. Precision@k

Precision@k measures the fraction of relevant results within the top k positions. If 4 out of the top 5 results are relevant, Precision@5 is `4/5 = 0.8`.

This metric is intuitive and suits interfaces where users view only the first few results. However, it does not distinguish a relevant document at rank 1 from one at rank 5. When top positioning matters heavily, pair it with MRR or nDCG.

In Elasticsearch, `relevant_rating_threshold` sets the minimum rating considered relevant. On the 0–3 scale above, setting threshold `2` means only ratings 2 and 3 count as relevant.

### 3.2. Recall@k

Recall@k measures the fraction of known relevant documents retrieved within the top k positions. If 8 relevant documents exist in the judgment set and 4 appear in the top 10, Recall@10 is `4/8 = 0.5`.

Precision and Recall commonly trade off against each other. Tighter filters can boost precision in the top k while dropping useful documents. Therefore, when changing filters or routing, monitor both if the application balances accuracy and coverage.

### 3.3. Mean Reciprocal Rank (MRR)

MRR takes the reciprocal rank of the first relevant result per query and averages across all queries. If the first relevant result is at rank 1, the query scores `1`; at rank 2, `1/2`; at rank 4, `1/4`. Queries with no relevant results within k contribute `0`.

MRR shines when users want a single right result at the top—such as finding a login page, exact product SKU, or short-question answer.

### 3.4. nDCG@k

Discounted Cumulative Gain (DCG) accounts for both document relevance grade and rank position. Higher-rated documents contribute more, while contributions decay as items fall deeper down the list. Normalizing DCG by the ideal ordering gives nDCG, typically ranging from `0` to `1`, where higher values lie closer to the ideal ranking.

nDCG suits graded `0–3` label sets because it rewards placing a highly relevant document at rank 1 above placing a partially relevant document there. In Elasticsearch, use the `dcg` metric with `normalize: true` to request normalized DCG.

### 3.5. Expected Reciprocal Rank (ERR)

ERR models the probability that a user continues scanning down the list after each result. A highly relevant hit near the top raises the chance the user stops, discounting downstream positions. This suits Q&A or navigational searches where users stop once answered.

Elasticsearch requires `maximum_relevance` when computing ERR. This value must match the highest rating in your labeling guidelines—for example, `3` on a `0–3` scale.

## 4. Using the Ranking Evaluation API (`_rank_eval`)

`_rank_eval` executes a set of sample queries against the target index, compares results against supplied ratings, and computes the chosen metric. The caller needs read permission on the index.

A request has two main sections:

- `requests`: queries to evaluate. Each entry includes `id`, `request` holding Query DSL, and `ratings` holding document relevance judgments for that query.
- `metric`: the metric to compute along with parameters such as `k`, relevance threshold, or maximum relevance.

The example below evaluates two product queries using nDCG@5. Document IDs are illustrative; in real environments, replace them with actual `_id` and `_index` values from your index.

```http
POST /catalog/_rank_eval
Content-Type: application/json

{
  "requests": [
    {
      "id": "headphone_noise_canceling",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "multi_match": {
                  "query": "tai nghe chống ồn",
                  "fields": ["name^4", "category^2", "description"]
                }
              }
            ],
            "filter": [
              { "term": { "active": true } }
            ]
          }
        }
      },
      "ratings": [
        { "_index": "catalog", "_id": "product-101", "rating": 3 },
        { "_index": "catalog", "_id": "product-205", "rating": 2 },
        { "_index": "catalog", "_id": "product-303", "rating": 1 },
        { "_index": "catalog", "_id": "product-404", "rating": 0 }
      ]
    },
    {
      "id": "usb_c_charger_65w",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "multi_match": {
                  "query": "sạc usb c 65w",
                  "fields": ["name^4", "category^2", "description"]
                }
              }
            ],
            "filter": [
              { "term": { "active": true } }
            ]
          }
        }
      },
      "ratings": [
        { "_index": "catalog", "_id": "charger-011", "rating": 3 },
        { "_index": "catalog", "_id": "charger-018", "rating": 2 },
        { "_index": "catalog", "_id": "charger-026", "rating": 0 }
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

`k` determines how many top results are evaluated and overrides standard query `size` during evaluation. When running queries directly for visual inspection, use the same top-k window so comparisons match.

### 4.1. Running Other Metrics

`metric` selects the measurement for a single call. You can re-run the same `requests` payload with different metrics to inspect distinct aspects.

Precision@5, counting ratings of 2 or higher as relevant:

```json
{
  "metric": {
    "precision": {
      "k": 5,
      "relevant_rating_threshold": 2,
      "ignore_unlabeled": false
    }
  }
}
```

Recall@5:

```json
{
  "metric": {
    "recall": {
      "k": 5,
      "relevant_rating_threshold": 2
    }
  }
}
```

MRR@5:

```json
{
  "metric": {
    "mean_reciprocal_rank": {
      "k": 5,
      "relevant_rating_threshold": 2
    }
  }
}
```

ERR@5 on a 0–3 relevance scale:

```json
{
  "metric": {
    "expected_reciprocal_rank": {
      "maximum_relevance": 3,
      "k": 5
    }
  }
}
```

The JSON snippets above show the `metric` section only; when calling the API, place them alongside `requests` in the request body.

### 4.2. Reading the Response

The `_rank_eval` response returns an overall score and per-query breakdowns:

| Field | Meaning | How to Use |
|---|---|---|
| `metric_score` | Overall metric score across the query set | Compare baseline vs. candidate using identical queries and labels |
| `details` | Results keyed by each query `id` | Find query groups experiencing drops or unusual gains |
| `details.<id>.metric_score` | Metric score for that specific query | Spot localized regressions masked by the overall average |
| `details.<id>.took` | Search execution time in milliseconds | Reference individual query runtime during evaluation |
| `details.<id>.hits` | Retrieved hits alongside matching ratings if present | Inspect document ordering and relevance ratings |
| `details.<id>.unrated_docs` | Documents appearing in results without a rating | Add judgments to improve label coverage |
| `details.<id>.metric_details` | Metric-specific extra details | Understand components behind the score |
| `failures` | Errors for individual queries, if any | Never draw conclusions from the overall score when some queries failed |

`took` helps spot slow queries during evaluation, but does not replace load benchmarking. It provides no p50/p95/p99 latency distribution and does not simulate production concurrency.

### 4.3. Handling Unrated Documents

If a retrieved hit has no rating, it appears in `unrated_docs`. For Precision, `ignore_unlabeled` controls how unrated hits are treated:

- `false` (default): treats unrated documents as irrelevant.
- `true`: skips unrated documents when computing the metric.

Do not set `ignore_unlabeled: true` simply to make scores look nicer. Use it only with clear justification regarding label coverage, while tracking the unrated share. In regression suites, the better practice is labeling documents that frequently surface in top results.

## 5. Before-and-After Optimization Comparison Workflow

An evaluation cycle can be organized into the repeatable workflow below. Change one major factor group per iteration so changes can be attributed clearly.

### Step 1: Lock the Baseline

Record query versions, index settings, analyzers, similarity, shards, and dataset used. Save the query set, relevance judgments, metric, `k` value, and baseline scores. When testing index or mapping changes, build both baseline and candidate from the same source dataset so you never compare mismatched data.

### Step 2: Measure Baseline Performance

Run a benchmark under representative load and capture at least:

- Client or benchmark-tool p50, p95, and p99 latency.
- Throughput, typically in requests/second.
- Error and timeout rates.
- CPU, heap, garbage collection, disk I/O, and related resource usage.
- Breakdown of fast vs. slow query groups to see which classes are affected.

Keep test conditions steady: identical data version, hardware, node count, concurrency settings, warm-up duration, and cache state. If evaluating both cold and warm caches, run them as separate scenarios. Never mix measurements from both states into one conclusion.

### Step 3: Apply One Change With a Clear Hypothesis

State where the change should cut cost and how it might affect relevance. For example: "Route queries to tenant shards to cut fan-out; verify tenant documents still retrieve completely and ranking on popular queries remains stable."

Hold all other factors steady wherever possible. If you simultaneously alter analyzers, query boosts, shard count, and candidate window sizes, one measurement cannot tell which factor caused an improvement or regression.

### Step 4: Re-Run Relevance Evaluation

Run the exact same queries, ratings, metric, and `k` against the candidate. For index changes, make sure `_index` in `ratings` points to the candidate index and `_id` matches the corresponding documents. If document IDs changed during reindexing, map old IDs to new IDs before evaluating.

Compare both overall scores and per-query scores. Inspect `failures`, `unrated_docs`, and `hits`; an improved average score is insufficient if a critical business query group regressed sharply.

### Step 5: Re-Run Performance Benchmarks

Use the identical scenario measured for the baseline. Execute enough iterations to smooth out noise and compare latency percentiles rather than picking the single fastest run. Under variable shared loads, use an isolated test environment or controlled load windows.

### Step 6: Evaluate Trade-Offs and Decide

Define acceptance criteria before viewing results. For example:

- p95 must drop by at least 15%.
- Overall nDCG@10 must not drop by more than 0.01.
- No critical business query group may drop in nDCG@10 by more than 0.03.
- Error and timeout rates must not increase.

These numbers are examples only. Each application must set thresholds based on business goals, relevance sensitivity, and measurement noise. If quality drops beyond threshold, investigate affected queries before shipping.

```mermaid
flowchart TD
    A[Lock dataset, queries, and labels] --> B[Measure baseline: relevance and performance]
    B --> C[Apply one optimization change]
    C --> D[Re-run _rank_eval]
    D --> E[Run load benchmark]
    E --> F{Meets quality and performance thresholds?}
    F -->|Yes| G[Save results and continue testing]
    F -->|No| H[Analyze regressed queries]
    H --> I[Adjust or revert change]
    I --> C
```

## 6. Diagnosing Drops in Ranking Score

When a metric drops, start with the queries suffering the largest drop rather than rewriting the entire query immediately. Use `details` to fetch query IDs, then inspect `hits` ordering and corresponding ratings.

Common regression patterns and diagnostic steps:

| Symptom | Possible Cause | Where to Inspect |
|---|---|---|
| Precision drops, Recall roughly steady | Noisy results pushed into top k | Check boosts, filters, `minimum_should_match`, and `should` clauses |
| Recall drops noticeably | Candidate set narrowed or routing missed docs | Check routing, filters, candidate limits, `terminate_after`, and index data |
| MRR drops while Precision@k barely shifts | First relevant result pushed lower | Check boost weights, tie-breaking, rescoring, and field priority |
| nDCG drops | High-rated docs fall below lower-rated docs | Compare per-query positions, similarity, field boosts, and ranking signals |
| Only one query group drops | Change disproportionately impacts one intent or field | Segment by query class, category, language, or filter |
| Quality rises while p95 worsens | Relevance improvements added scoring/rescore cost | Check candidate counts, shards, rescoring, and profile query in test env |

For an individual query, perform these additional steps:

1. Run baseline and candidate queries against the same data and top-k size.
2. Compare `_id`, rank, and rating of each hit; focus on rating-3 docs that vanished or dropped.
3. Check which condition filtered a document out of the candidate set.
4. Use `explain` on a specific document when needed to see why it matched and how its score was calculated.
5. Change one factor at a time, then re-run evaluation to confirm the cause.

Do not compare raw `_score` values directly across different queries or query versions to infer quality. Compare rank orderings against relevance labels instead.

## 7. Integrating Relevance Checks Into Development Workflows

Once the evaluation suite stabilizes, integrate it into CI or release pipelines to catch regressions early.

A practical workflow has these layers:

1. **Fast pull-request check:** run a small query subset representing core search flows. Block changes if primary metrics regress beyond agreed thresholds.
2. **Full pre-release check:** run the entire evaluation suite, segment by query group, and store baseline/candidate reports.
3. **Separate load benchmark:** run a load generator with production-like concurrency and data to measure latency, throughput, and resources. Never treat `_rank_eval` as a load benchmarking tool.
4. **Post-release monitoring:** watch latency, errors, zero-result rates, click behavior, or product-appropriate feedback signals. Production telemetry catches gaps not covered by offline judgments.
5. **Controlled suite updates:** add new queries and ratings as products or user behavior evolve; version the suite so score changes across runs remain explainable.

When using query templates, `_rank_eval` lets you define templates and reference them via `template_id` and `params` in each request. This is helpful when many queries share one Query DSL structure and vary only in input parameters, keeping the evaluation suite aligned with real query patterns without repeating full JSON bodies everywhere.

A minimal report for each optimization should capture:

| Section | Contents |
|---|---|
| Identification | Change ID, commit, timestamp, Elasticsearch version, and index configuration |
| Scope | Index or data stream, dataset, query count, and relevance judgments version |
| Evaluation config | Metric, `k`, relevance threshold, and unrated-document handling rule |
| Quality | Overall score, per-group scores, top regressed queries, `unrated_docs`, and `failures` |
| Performance | p50/p95/p99, throughput, error rate, resources, and benchmark conditions |
| Decision | Accept, adjust, or revert; rationale and owner |

## 8. Mistakes to Avoid

- **Looking only at the overall score:** sharp gains on some queries can hide severe regressions on critical flows. Always inspect per-query and per-group scores.
- **Changing the judgment set between runs:** if queries, data, or ratings change, baseline and candidate scores are no longer directly comparable. Lock the evaluation suite version for each comparison.
- **Labeling only baseline results:** a candidate may discover great documents that were never rated. Pool candidates across configurations and monitor `unrated_docs`.
- **Using one metric for every intent:** MRR fits queries needing one top answer; Recall fits comprehensive retrieval; nDCG fits graded relevance levels.
- **Ignoring cache and load state:** one fast run with warm caches does not prove real-world load improvement. Standardize benchmark conditions.
- **Bundling multiple changes:** changing queries, analyzers, shards, and rescorers together makes it nearly impossible to trace what shifted scores.
- **Using `ignore_unlabeled` to mask missing labels:** scores can artificially rise or fall when labels are sparse. Track unrated counts and expand judgments.
- **Equating `took` with production latency:** `took` inside evaluation measures single-query execution time; load testing is still required for latency percentiles and concurrency.
- **Overfitting to a single test set:** repeatedly tuning on one fixed query set risks overfitting without generalizing. Keep a holdout set and monitor production signals.

## 9. Practice Exercise

Suppose a catalog application has a 100-query evaluation suite, relevance ratings from 0 to 3, and nDCG@10 as its primary metric. The engineering team changes tenant shard routing to cut search latency.

Complete these tasks:

1. Select 10 representative queries spanning multiple tenants, categories, and long-tail queries. Explain why these 10 queries are not simply the 10 highest-frequency queries.
2. Run `_rank_eval` on the baseline and record `metric_score`, `details`, `unrated_docs`, and `failures`.
3. Build a candidate from the exact same source data, apply the new routing, and re-run the same evaluation suite.
4. Compare overall nDCG@10 and per-tenant group scores. Inspect any rating-3 documents missing from the top 10.
5. Run a load benchmark with identical concurrency, warm-up, and cache state; record p50/p95/p99, throughput, and error rates.
6. Propose a release decision based on pre-agreed quality and performance thresholds.

**Self-Check Questions**

1. Why can't you conclude ranking quality improved solely because the top result's `_score` increased?
2. When should Recall@k be prioritized over Precision@k?
3. What does `unrated_docs` indicate, and how should it be handled before trusting evaluation results?
4. Why is `took` inside `_rank_eval` insufficient to conclude system p95 dropped?
5. If overall nDCG rises while product-name queries drop sharply, what data should you inspect before releasing?

## 10. References

- [Elasticsearch Reference: Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval) — preparing queries, relevance judgments, metrics, and reading `_rank_eval` responses.
- [Elasticsearch API: Evaluate ranked search results](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval) — request syntax, metric parameters, and API response structure.