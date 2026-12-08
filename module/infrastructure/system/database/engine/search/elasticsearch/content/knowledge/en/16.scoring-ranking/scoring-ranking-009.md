# Evaluating Precision, Recall, MRR, and NDCG on a Labeled Query Set

**Chapter:** Scoring and Ranking  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Building a labeled relevance query set (query set and qrels), measuring result ordering quality using Precision@k, Recall@k, Mean Reciprocal Rank (MRR), and Normalized Discounted Cumulative Gain (NDCG); using the Elasticsearch Rank Evaluation API to compare Query DSL, analyzer, BM25, and ranking signal options. This lesson covers labeling workflows, hand-worked calculation examples, offline evaluation, bias control, and Java/Spring integration.

## 1. Why Can Search Not Be Evaluated by Hit Count or `_score` Alone?

A technical documentation search system receives queries:

- spring data elasticsearch
- lucene relevance scoring
- how to optimize queries
- vector search

Each query returns a ranked list of documents. One query might return 1,000 hits and another 20 hits; hit counts say nothing about whether results are helpful. Likewise, Elasticsearch's `_score` is an internal value used for ranking within a single search. A score of 12.4 does not prove a result is better than an 8.7 from a different query, index, or analyzer version.

To answer “are the results good?”, you need to know **which documents are truly relevant to each query** and evaluate the returned ordering against those judgments.

Example for the query `"spring data elasticsearch"`:

| Rank | Document | Relevance Judgment |
|---:|---|---|
| 1 | Spring Data Elasticsearch Integration Guide | Highly relevant |
| 2 | Elasticsearch Java API Client Overview | Relevant |
| 3 | Setting Up Spring Boot REST Guide | Slightly relevant |
| 4 | Optimizing BM25 for Lucene | Not relevant |

A good ranking places helpful documents near the top. A system might retrieve many relevant documents yet bury them at the bottom of the list; conversely, it might place one strong document at rank 1 while missing many important documents. Multiple metrics are therefore needed to examine different facets.

### Learning Objectives

After this lesson, learners will be able to:

- Build a query set representative of real search needs.
- Create qrels (query relevance judgments) with clear relevance grades.
- Calculate Precision@k, Recall@k, MRR@k, and NDCG@k.
- Explain when each metric fits and its limitations.
- Distinguish macro-averaging, micro-aggregation, and per-query metric aggregation.
- Use Elasticsearch `_rank_eval` to measure ranking against labeled judgments.
- Compare baselines against query, boost, analyzer, or scoring variants.
- Design controlled evaluations avoiding data leakage and label bias.
- Integrate evaluation workflows into Java/Spring and CI.

## 2. Query Set and Qrels: The Foundation of Ranking Evaluation

### 2.1. What Is a Query Set?

A **query set** is a collection of queries representing the user needs a system must serve. Each query should have a stable ID, query text, intent type, and metadata needed for sliced analysis.

Example:

| Query ID | Text | Intent | Group |
|---|---|---|---|
| q-001 | spring data elasticsearch | Find integration guide | Technical / Java |
| q-002 | lucene relevance scoring | Learn about ranking | Technical / Search |
| q-003 | vector search | Learn semantic search | Technical / Vector |
| q-004 | keyword mapping error | Troubleshoot issue | Troubleshooting |
| q-005 | co so du lieu | Unaccented Vietnamese search | Vietnamese |

A query set must not contain only the most frequent queries. It needs coverage across:

- Head, torso, and tail queries (frequent and rare).
- Short keywords, long phrases, clauses, and identifiers.
- Multiple languages, accented/unaccented text, and common typos.
- Informational, navigational, comparison, and troubleshooting intents.
- Queries with zero results or very few relevant documents.
- Different user segments, tenants, and data scopes where applicable.

### 2.2. What Are Qrels?

**Qrels** (query relevance judgments) are judgments specifying which documents are relevant to which queries and to what degree.

A qrels record can be modeled as:

| `query_id` | `document_id` | `relevance` |
|---|---|---:|
| q-001 | article-101 | 3 |
| q-001 | article-102 | 2 |
| q-001 | article-103 | 1 |
| q-001 | article-104 | 0 |
| q-002 | article-201 | 3 |
| q-002 | article-202 | 1 |

This lesson uses an illustrative grading scale:

| Label | Meaning |
|---:|---|
| 0 | Not relevant |
| 1 | Slightly relevant / helpful in only a small part |
| 2 | Relevant / satisfies most of the need |
| 3 | Highly relevant / directly satisfies the need |

This is a **project rubric**, not a mandatory Elasticsearch scale. Product teams must define criteria per domain. Binary labels 0/1 can be used when only relevant/not-relevant distinctions are required, though graded relevance is valuable for NDCG.

### 2.3. Each Query Needs Multiple Judgments

For Recall or NDCG to be meaningful, you need sufficient coverage of relevant documents within the evaluated corpus. If you label only the top three hits of a single ranking, you will not know whether relevant documents sit at rank 50.

A workflow for building qrels:

1. Collect real queries, anonymized and stripped of sensitive data.
2. Select representative queries by intent, frequency, language, and segment.
3. Build a candidate pool from multiple retrieval methods: baseline, new queries, lexical, semantic, hybrid, or editorial picks.
4. Merge document IDs and deduplicate the pool.
5. Have annotators label according to the rubric, blinded to which ranking produced each document where possible.
6. Resolve disagreements using a second annotator or adjudication.
7. Version the query set, qrels, corpus, and rubric.

~~~mermaid
flowchart TD
    A["Anonymized user queries"] --> B["Select representative query set"]
    B --> C["Run multiple retrieval / ranking methods"]
    C --> D["Merge candidate pool"]
    D --> E["Label relevance per rubric"]
    E --> F["Versioned qrels"]
    F --> G["Evaluate rankings on shared labels"]
    G --> H["Analyze metrics and errors"]
~~~

### 2.4. Unjudged Does Not Mean Non-Relevant

A document absent from qrels may be:

- Evaluated and confirmed non-relevant (label 0).
- Never inspected by an annotator.
- Outside the candidate pool when judgments were created.

The first and third cases are not equivalent. Treating all unlabeled documents as non-relevant by default can penalize a new system that discovers useful documents missed by the older system used to build the pool.

To reduce this issue:

- Expand the candidate pool whenever introducing a new ranking method.
- Label newly surfaced unlabeled hits.
- Store “unjudged” separately from explicit label 0.
- Apply the same unjudged handling policy across all compared systems.
- Set `unknown_doc_rating` explicitly when using the DCG metric in the Rank Evaluation API.

### 2.5. Rubrics and Label Quality

A solid rubric uses concrete examples:

| Criterion | Label 0 | Label 1 | Label 2 | Label 3 |
|---|---|---|---|---|
| Satisfies need | Does not solve | Indirectly related | Solves most of need | Directly and completely solves |
| Accuracy | Off-topic | Partially accurate | Mostly accurate | Accurate, well-grounded |
| Usefulness | Unusable | Requires much further searching | Actionable | Immediately usable |

For technical documentation, you might add version compatibility, currency, and depth. For product search, you may need availability, mandatory attributes, or intent fit.

Do not equate relevance labels with popularity, recency, or a document's current rank. An older document can still be highly relevant to an evergreen query; a new document is not automatically a good answer.

## 3. Precision@k — How Many Top-k Results Are Relevant?

**Precision@k** measures the fraction of relevant documents in the top `k` positions.

With binary labels:

\[
P@k = \frac{\text{number of relevant documents in top }k}{k}
\]

Example with 3 relevant documents in the top 5:

\[
P@5 = \frac{3}{5} = 0.6
\]

### Interpretation

- High precision: few irrelevant results appear near the top.
- Low precision: users must skip over noisy results.
- This metric fits when UI displays only a small top list or when reading noisy results is costly.

### Details to Specify

- Which threshold counts as relevant? For example, relevance ≥ 1 or only ≥ 2.
- Is `k` 5, 10, or 20 matching the real UI?
- If search returns fewer than `k` hits, how are empty slots counted? Under standard Precision@k, the denominator remains `k`; missing slots are not considered relevant.
- How are duplicate IDs or duplicate content handled? Address them at the corpus/query protocol layer.

Precision@k does not measure whether all relevant documents were retrieved. A system returning one great document at rank 1 while missing 100 relevant documents can still achieve Precision@1 = 1.

## 4. Recall@k — How Many Total Relevant Documents Were Found?

**Recall@k** measures the proportion of relevant documents found in the top `k` out of all labeled relevant documents for that query.

\[
R@k = \frac{\text{number of relevant documents in top }k}
{\text{total relevant documents in the query's qrels}}
\]

Example where a query has 10 relevant documents in qrels and top 5 retrieves 4:

\[
R@5 = \frac{4}{10} = 0.4
\]

### Interpretation

- High recall: the system retrieves most relevant documents in the evaluated corpus.
- Low recall: many relevant documents are missed.
- Fits when users need comprehensive discovery, such as legal lookup, research papers, or catalogs.

### Recall Depends on Qrels Quality

If qrels fail to cover enough relevant documents, the denominator is incomplete and Recall estimates become skewed. This is why candidate pooling and expanding judgments as rankings evolve are essential.

If a query has zero labeled relevant documents, Recall has no valid denominator. Define a policy: exclude the query from recall computation, report the no-answer cohort separately, or follow your evaluation tool's convention; never divide by zero.

## 5. MRR — At What Rank Does the First Relevant Result Appear?

**Reciprocal Rank (RR)** for a query is the reciprocal of the first relevant document's rank:

\[
RR@k =
\begin{cases}
\frac{1}{r}, & \text{if the first relevant document is at rank }r \leq k \\
0, & \text{if no relevant document appears in top }k
\end{cases}
\]

**Mean Reciprocal Rank (MRR)** is the average RR across multiple queries:

\[
MRR@k = \frac{1}{|Q|}\sum_{q \in Q} RR_q@k
\]

Example:

| Query | Rank of First Relevant Document | RR |
|---|---:|---:|
| q-001 | 1 | 1.0 |
| q-002 | 2 | 0.5 |
| q-003 | 4 | 0.25 |
| q-004 | None in top 5 | 0 |

\[
MRR@5 = \frac{1 + 0.5 + 0.25 + 0}{4} = 0.4375
\]

### When Is MRR Useful?

MRR suits queries with one primary answer or navigational target where users want to find it quickly:

- Finding a specific documentation page.
- Looking up a product by code/name.
- Finding an article with a direct answer.
- Locating a specific API endpoint or doc.

MRR cares only about **the first relevant document**. It ignores relevant results at later positions. If a query has 10 helpful documents, MRR cannot measure the richness of those 10 results.

Consequently, MRR is usually paired with Precision/Recall or NDCG rather than used alone across an entire search system.

## 6. NDCG — Ordering Quality with Multi-Level Relevance

Precision, Recall, and MRR collapse relevance into two states (relevant/not relevant) via a threshold. In practice, two documents can both be relevant while one is substantially more helpful than the other.

**Normalized Discounted Cumulative Gain (NDCG)** uses graded relevance labels and rewards placing more relevant results higher in the list.

### 6.1. Gain

A common gain formula:

\[
gain(rel_i) = 2^{rel_i} - 1
\]

On a 0–3 label scale:

| Relevance | Gain |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | 3 |
| 3 | 7 |

A document labeled 3 yields higher gain than one labeled 1; placing it at the top of the ranking carries much greater value.

### 6.2. Discounted Cumulative Gain (DCG)

Lower positions have their contributions discounted:

\[
DCG@k = \sum_{i=1}^{k}
\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

Where:

- `rel_i` is the relevance of the document at position `i`.
- Position 1 (`i = 1`) has discount `log2(2) = 1`.
- Lower positions are divided by larger factors.

Several DCG variants exist with different gain/discount formulas. When comparing with a specific tool, stick to the exact same definition and configuration.

### 6.3. Ideal DCG (IDCG)

IDCG is the maximum DCG achievable by sorting labeled documents in descending order of relevance:

\[
IDCG@k = DCG@k \text{ of the ideal ordering}
\]

### 6.4. NDCG

\[
NDCG@k = \frac{DCG@k}{IDCG@k}
\]

If IDCG equals 0 (no relevant documents in judgments), NDCG has no valid denominator. Agree on a policy to exclude or separately report such queries.

NDCG typically falls between 0 and 1 for non-negative relevance data. Values near 1 indicate a ranking close to the ideal order per judgments.

### 6.5. Hand-Worked Calculation Example

Suppose a query's qrels contain three relevant documents:

| Document | Relevance | Gain |
|---|---:|---:|
| A | 3 | 7 |
| B | 2 | 3 |
| C | 1 | 1 |
| X | 0 | 0 |

System ranking returned:

| Rank | Document | Relevance |
|---:|---|---:|
| 1 | A | 3 |
| 2 | X | 0 |
| 3 | B | 2 |
| 4 | C | 1 |

With `k = 3`:

\[
DCG@3 = 7 + \frac{0}{\log_2 3}
 + \frac{3}{\log_2 4}
= 7 + 0 + 1.5 = 8.5
\]

The ideal order is A, B, C:

\[
IDCG@3 = 7 + \frac{3}{\log_2 3}
 + \frac{1}{\log_2 4}
\approx 9.3928
\]

Therefore:

\[
NDCG@3 = \frac{8.5}{9.3928} \approx 0.905
\]

On the same ranking:

- `P@3 = 2/3 ≈ 0.667` if the relevance threshold is 1.
- `R@3 = 2/3 ≈ 0.667`, because 2 out of 3 relevant documents were retrieved.
- `MRR@3 = 1`, because the first relevant document is at rank 1.
- `NDCG@3 ≈ 0.905`, because a relevance-2 document was placed behind an irrelevant one.

Metrics view the same ranking from different angles. An `MRR@3` of 1 does not mean the ranking is flawless; it only says the first relevant document sits at rank 1.

## 7. Selecting Metrics by Product Goal

| Metric | Primary Question | Suitable When | Blind Spot |
|---|---|---|---|
| Precision@k | Is the top k clean? | Top results must have low noise | Ignores total missed relevant docs |
| Recall@k | How many relevant docs were found? | Comprehensive coverage matters | Ignores exact order inside top k |
| MRR@k | Does the first relevant result appear early? | Single primary answer/target | Ignores relevant hits after the first |
| NDCG@k | Does the order prioritize more useful docs? | Multi-level relevance, long lists | Sensitive to rubric and judgment completeness |

Product examples:

- Technical support search: NDCG@10 and Recall@20 fit because multiple relevant articles exist with differing helpfulness.
- Navigational search for a specific doc: MRR@5 is critical.
- Catalog search showing 10 products: Precision@10 and NDCG@10 reflect first-page quality.
- Legal/research search: Recall@50 matters to minimize omissions.

Do not pick a metric simply because its current score looks highest. Align metrics with user behavior and error cost.

## 8. Aggregating Metrics Across Multiple Queries

### 8.1. Macro Average

Compute the metric per query and average them:

\[
MacroMetric = \frac{1}{|Q|}\sum_{q \in Q} Metric(q)
\]

Every query receives equal weight. A rare yet important query contributes equally with a popular query.

Example:

| Query | NDCG@10 |
|---|---:|
| q-001 | 0.90 |
| q-002 | 0.60 |
| q-003 | 0.30 |

Macro NDCG@10:

\[
(0.90 + 0.60 + 0.30)/3 = 0.60
\]

### 8.2. Micro Aggregation

Micro aggregation sums counts first and computes the ratio afterward. For precision/recall, queries with more hits or more judgments carry larger weight. This answers a different question from macro-averaging.

Example:

- Query A: 2 relevant in top 5.
- Query B: 8 relevant in top 10.

Macro Precision@k per query: `(0.4 + 0.8)/2 = 0.6`. Summing relevant hits and total positions: `(2+8)/(5+10) = 0.667`. The two numbers differ because weighting differs.

MRR and NDCG are normally reported as per-query averages. Never pool raw `_score` or raw DCG across queries with varying corpora or difficulty and call it overall NDCG.

### 8.3. Reporting by Segment

A system may show strong overall averages while failing a specific user segment. Slice by:

- Head / torso / tail queries.
- Accented Vietnamese / unaccented Vietnamese / English.
- Intent: navigational, informational, troubleshooting, transactional.
- New users / power users.
- Tenant, document type, category.
- Zero-result queries or queries with few relevant docs.

Never report only a single aggregate average.

## 9. Building a Reliable Evaluation Suite

### 9.1. Separating Development Set and Test Set

Continuously tuning boosts, analyzers, synonyms, and queries on the exact same qrels can overfit the evaluation set.

Split into:

- **Development set:** used for query/ranking iteration and error analysis.
- **Validation set:** used to select parameters or compare variants.
- **Test set:** held out, used only for final pre-release evaluation.

If the query set contains similar queries from the same topic or user, split by appropriate groups so near-duplicate queries do not appear in both train/dev and test sets.

### 9.2. Blind Evaluation and Annotator Disagreement

Annotators should judge documents against the query and rubric without seeing a document's rank or which system returned it, whenever workflow permits. This reduces position bias.

For important queries:

- Have at least two independent annotators label a subset or the full set.
- Record reasons for disagreements and run an adjudication process.
- Track inter-annotator agreement using an appropriate statistic (e.g., Cohen's kappa for two raters on categorical labels; weighted kappa for ordinal labels).
- Update the rubric when differing interpretations emerge.

Do not rely on an agreement coefficient as a substitute for reading the actual disagreement cases.

### 9.3. Candidate Pooling

Qrels are commonly built by pooling top-N results from multiple systems. Example:

- Baseline BM25 top 20.
- BM25 with field boosts top 20.
- New analyzer top 20.
- Semantic/vector retrieval top 20.
- Hybrid retrieval top 20.

Merge and deduplicate, then annotate. Pooling improves coverage yet can still miss documents that none of the current systems retrieve. Supplement with editorial picks or random sampling to reduce bias.

### 9.4. Versioning and Reproducibility

Each evaluation run should record:

- Elasticsearch and Lucene versions.
- Index snapshot or corpus version.
- Mappings, analyzers, synonyms, and index settings.
- Query DSL, boosts, rescore, and ranking configurations.
- Query set/qrels version and rubric.
- Metric, `k`, relevance threshold, and unjudged handling policy.
- Run timestamp, resources, timeouts, and errors.

If the index or qrels change, do not compare numbers as if they came from the same test.

## 10. Elasticsearch Rank Evaluation API (`_rank_eval`)

Elasticsearch provides the Rank Evaluation API to execute multiple search requests and evaluate result orderings against application-supplied judgments.

The API does not generate relevance labels on its own. You must send:

- A list of search requests.
- Query IDs.
- Rated documents with ratings.
- The metric and cutoff to compute.

### 10.1. General Structure

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "match": {
            "title": "spring data elasticsearch"
          }
        },
        "size": 10
      },
      "ratings": [
        {
          "_index": "articles",
          "_id": "article-101",
          "rating": 3
        },
        {
          "_index": "articles",
          "_id": "article-102",
          "rating": 2
        },
        {
          "_index": "articles",
          "_id": "article-103",
          "rating": 1
        },
        {
          "_index": "articles",
          "_id": "article-104",
          "rating": 0
        }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 10,
      "relevant_rating_threshold": 1
    }
  }
}
~~~

Where:

- `requests[].id`: query ID in the evaluation set.
- `requests[].request`: Search API request body for that query.
- `requests[].ratings`: judgments binding index, document ID, and relevance grade.
- `metric`: metric to compute; specific parameters depend on the metric type.

The example uses precision with relevance threshold 1: ratings of 1 or higher count as relevant for the binary calculation. A document with rating 0 was evaluated and judged not relevant.

### 10.2. Precision@k

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "spring data elasticsearch",
            "fields": ["title^3", "body"]
          }
        },
        "size": 5
      },
      "ratings": [
        { "_index": "articles", "_id": "article-101", "rating": 3 },
        { "_index": "articles", "_id": "article-102", "rating": 2 },
        { "_index": "articles", "_id": "article-103", "rating": 1 },
        { "_index": "articles", "_id": "article-104", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 5,
      "relevant_rating_threshold": 1
    }
  }
}
~~~

### 10.3. Recall@k

Keep the same query requests and ratings, and swap `metric`:

~~~json
{
  "recall": {
    "k": 5,
    "relevant_rating_threshold": 1
  }
}
~~~

Recall relies on the count of documents marked relevant in the query's qrels. Therefore, judgments need enough coverage across the corpus scope you intend to evaluate.

### 10.4. MRR@k

~~~json
{
  "mean_reciprocal_rank": {
    "k": 5,
    "relevant_rating_threshold": 1
  }
}
~~~

MRR uses a threshold to determine relevant documents. It cares only about the position of the first relevant document in the top `k`.

### 10.5. NDCG@k

The Rank Evaluation API provides the `dcg` metric; set `normalize: true` to compute normalized DCG (NDCG):

~~~json
{
  "dcg": {
    "k": 5,
    "normalize": true,
    "unknown_doc_rating": 0
  }
}
~~~

`unknown_doc_rating` sets the rating assigned to returned documents lacking a matching judgment. A value of 0 treats unlabeled documents as gain 0 in this calculation. That is an evaluation choice, not proof the document is actually irrelevant. If qrels are incomplete, expand judgments rather than leaning heavily on a default.

The metric objects above are drop-in replacements for the `metric` field in the same request. You can run separate evaluation calls for Precision, Recall, MRR, and NDCG to store and compare results cleanly.

### 10.6. Reading the Response

The Rank Evaluation response typically provides:

- `metric_score`: overall metric score across evaluated requests.
- `details`: results broken down by query ID.
- `details[query_id].metric_score`: score for that specific query.
- `details[query_id].hits`: list of hits, ranks, scores, and ratings if judged.
- `failures`: any request-level or metric-level failures.

Exact field names and structures can vary across versions; inspect actual responses and API docs for your running cluster.

Never save only the aggregate `metric_score`. Save per-query `details` as well so you can spot which query groups regressed.

## 11. Lab: Creating a Query Set, Qrels, and Evaluating with `_rank_eval`

**Environment:** Elasticsearch development/staging cluster with permissions to create indices and call the Rank Evaluation API. The data below consists of mock documents for learning evaluation. The index name `articles-rank-lab` is for lab use only.

### Step 1 — Create the Index

~~~http
PUT /articles-rank-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "title": { "type": "text" },
      "body": { "type": "text" },
      "category": { "type": "keyword" },
      "status": { "type": "keyword" },
      "published_at": { "type": "date" }
    }
  }
}
~~~

### Step 2 — Ingest Sample Articles

~~~http
POST /articles-rank-lab/_bulk
{"index":{"_id":"a1"}}
{"title":"Spring Data Elasticsearch","body":"Integrate Spring Boot applications with Elasticsearch repositories and Java configuration.","category":"java","status":"published","published_at":"2026-10-10T00:00:00Z"}
{"index":{"_id":"a2"}}
{"title":"Elasticsearch Java API Client","body":"Use the Java client to index documents, execute searches and handle responses.","category":"java","status":"published","published_at":"2026-10-11T00:00:00Z"}
{"index":{"_id":"a3"}}
{"title":"Lucene Scoring and Relevance","body":"Understand BM25, term statistics, field boosts and ranking evaluation.","category":"search","status":"published","published_at":"2026-10-12T00:00:00Z"}
{"index":{"_id":"a4"}}
{"title":"Spring Boot REST APIs","body":"Build REST controllers and services with Spring Boot.","category":"java","status":"published","published_at":"2026-10-13T00:00:00Z"}
{"index":{"_id":"a5"}}
{"title":"Vector Search with Elasticsearch","body":"Explore dense vectors, semantic retrieval and hybrid search.","category":"search","status":"published","published_at":"2026-10-14T00:00:00Z"}
~~~

Check the Bulk response and refresh:

~~~http
POST /articles-rank-lab/_refresh
GET /articles-rank-lab/_count
~~~

Expect 5 documents if all Bulk items succeeded.

### Step 3 — Define the Query Set and Judgments

Query `q-001`:

~~~json
{
  "id": "q-001",
  "text": "spring data elasticsearch",
  "ratings": {
    "a1": 3,
    "a2": 2,
    "a4": 1,
    "a3": 0,
    "a5": 0
  }
}
~~~

Query `q-002`:

~~~json
{
  "id": "q-002",
  "text": "lucene relevance scoring",
  "ratings": {
    "a3": 3,
    "a2": 1,
    "a5": 1,
    "a1": 0,
    "a4": 0
  }
}
~~~

These ratings are pre-assumed lab judgments, not automated evaluations by Elasticsearch. In real projects, they must come from a rubric and human annotators.

### Step 4 — Call the Rank Evaluation API to Measure Precision@3

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "spring data elasticsearch",
            "fields": ["title^3", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 2 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 0 }
      ]
    },
    {
      "id": "q-002",
      "request": {
        "query": {
          "multi_match": {
            "query": "lucene relevance scoring",
            "fields": ["title^3", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "precision": {
      "k": 3,
      "relevant_rating_threshold": 1
    }
  }
}
~~~

Inspect overall `metric_score` and per-query `details`. Do not expect a predetermined fixed numerical score because hit order depends on analyzers, mappings, similarity, data, and Elasticsearch version.

### Step 5 — Measure Recall@3

Resend the same requests and ratings, changing `metric`:

~~~json
{
  "recall": {
    "k": 3,
    "relevant_rating_threshold": 1
  }
}
~~~

Compare Recall with Precision. A query can have high Precision yet low Recall if the top 3 capture only a small fraction of all relevant documents.

### Step 6 — Measure MRR@3

~~~json
{
  "mean_reciprocal_rank": {
    "k": 3,
    "relevant_rating_threshold": 1
  }
}
~~~

Inspect the position of the first relevant document per query. If the first relevant document is at rank 2, RR is 0.5; if none appear in top 3, RR is 0.

### Step 7 — Measure NDCG@3

~~~json
{
  "dcg": {
    "k": 3,
    "normalize": true,
    "unknown_doc_rating": 0
  }
}
~~~

NDCG uses the full 0–3 relevance grades, distinguishing putting a “highly relevant” document at the top versus putting a “slightly relevant” document at the top.

### Step 8 — Create a Ranking Variant for Comparison

Keep the query set and qrels constant; vary only query configuration, e.g., `title` boost:

~~~http
POST /_rank_eval
{
  "requests": [
    {
      "id": "q-001",
      "request": {
        "query": {
          "multi_match": {
            "query": "spring data elasticsearch",
            "fields": ["title^5", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 2 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 0 }
      ]
    },
    {
      "id": "q-002",
      "request": {
        "query": {
          "multi_match": {
            "query": "lucene relevance scoring",
            "fields": ["title^5", "body"]
          }
        },
        "size": 3
      },
      "ratings": [
        { "_index": "articles-rank-lab", "_id": "a3", "rating": 3 },
        { "_index": "articles-rank-lab", "_id": "a2", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a5", "rating": 1 },
        { "_index": "articles-rank-lab", "_id": "a1", "rating": 0 },
        { "_index": "articles-rank-lab", "_id": "a4", "rating": 0 }
      ]
    }
  ],
  "metric": {
    "dcg": {
      "k": 3,
      "normalize": true,
      "unknown_doc_rating": 0
    }
  }
}
~~~

Save results under variant names, e.g., `baseline_title_3` and `title_boost_5`. Change only one factor at a time if the goal is identifying what caused an improvement or regression.

### Step 9 — Clean Up the Lab Index

~~~http
DELETE /articles-rank-lab
~~~

Delete only test indices you created in a development environment after confirming no needed data remains.

## 12. Controlled Ranking Comparisons

### 12.1. Hold Everything Constant Except the Variable Under Test

When comparing a BM25 baseline against a new query:

- Use the same query set and qrels version.
- Use the same corpus snapshot or explicitly document corpus differences.
- Keep cutoff `k` and threshold consistent.
- Keep shard/replica config and Elasticsearch version identical if possible.
- Record mapping/analyzer, similarity, synonyms, and query JSON.
- Never change analyzer, field boosts, query structure, and corpus simultaneously and attribute results to a single change.

### 12.2. Example Variants

| Variant | Change | Question to Answer |
|---|---|---|
| baseline | `multi_match` `title`/`body` | What is the current quality? |
| title boost | Raise `title^3` to `title^5` | Should document titles carry stronger weight? |
| phrase boost | Add `match_phrase` in `should` | Do exact phrases improve top results? |
| synonym | Add search-time synonyms | Do synonyms raise recall or add noise? |
| analyzer | Change tokenizer/filters | Does new tokenization improve Vietnamese queries? |
| semantic | Add vector retrieval | Does semantic querying find additional useful docs? |
| hybrid | Combine lexical and semantic | Does it raise NDCG/Recall without hurting precision excessively? |

For hybrid ranking, also evaluate rank/score fusion methods (such as reciprocal rank fusion or your chosen combiner) on the same qrels. Never compare raw BM25 scores directly against vector similarity scores as if they shared the same scale.

### 12.3. Inspecting Per-Query Deltas

Suppose the results are:

| Query group | Baseline NDCG@10 | Variant NDCG@10 | Change |
|---|---:|---:|---:|
| Java/Spring | 0.72 | 0.81 | +0.09 |
| Vietnamese no-diacritics | 0.68 | 0.61 | -0.07 |
| Troubleshooting | 0.75 | 0.76 | +0.01 |
| Long-tail | 0.55 | 0.58 | +0.03 |

The numbers above are illustrative data. An overall increase does not mean every group improved. If unaccented Vietnamese queries are an important requirement, investigate that regression before releasing.

### 12.4. Using Paired Comparison

Since two rankings are evaluated on the same query set, you can compute per-query metric deltas:

\[
\Delta_q = Metric_{variant}(q) - Metric_{baseline}(q)
\]

Analyzing the delta distribution helps identify:

- How many queries the variant improved.
- How many queries the variant degraded.
- Which segments saw concentrated gains.
- Whether a few outliers pulled the average up or down.

If statistical confidence estimates are needed, you can apply paired bootstrapping over query IDs or another method fitting your experimental design. Do not treat a 0.002 difference across a few queries as conclusive evidence of improvement.

## 13. Offline Evaluation vs. Online Evaluation

### Offline

Advantages:

- Reproducible on fixed query sets/qrels.
- Fast comparison across multiple query/ranking variants.
- Zero direct impact on live users.
- Easy to pinpoint per-query regressions.

Limitations:

- Qrels may be incomplete or outdated.
- Query sets may not cover every real-world need.
- Annotators cannot simulate every usage context.
- Metrics do not fully reflect clicks, conversions, or user satisfaction.

### Online

You can run A/B tests or interleaving when conditions allow:

- Click-through rate (CTR).
- Long clicks / dwell time per measurement policy.
- Search reformulation rate.
- Zero-result rate.
- Task completion or conversion.
- Search abandonment rate.

Clicks are not flawless relevance labels: top-ranked results receive more clicks due to position bias; snippets, UI, and brand also influence behavior. Design proper experiments, randomization, guardrails, and privacy policies.

Offline and online complement each other:

~~~mermaid
flowchart LR
    A["Query set + qrels"] --> B["Offline metrics"]
    B --> C{"Pass guardrails?"}
    C -- No --> D["Analyze errors and fix"]
    D --> A
    C -- Yes --> E["Canary / A-B test"]
    E --> F["Online behavior + SLO"]
    F --> G["Rollout decision"]
~~~

## 14. Java and Spring Data Elasticsearch Integration

### 14.1. Storing Query Sets and Qrels Independently of the Index

A Java model might represent:

~~~java
// Illustrative data model defined by the application.
record SearchEvaluationQuery(
    String id,
    String text,
    String intent,
    List<RelevanceJudgment> judgments
) {}

record RelevanceJudgment(
    String index,
    String documentId,
    int rating
) {}
~~~

Do not store judgments as fields inside production documents merely for evaluation convenience. Qrels are evaluation-pipeline artifacts with their own versioning, access controls, and edit history.

### 14.2. Building Requests for the Rank Evaluation API

Pseudocode:

~~~java
// PSEUDOCODE: illustrative structure; builder/API names depend on Elasticsearch Java Client version.
RankEvalRequest request = buildRankEvalRequest(
    querySet,
    qrels,
    Metric.precisionAt(10, 1)
);

RankEvalResponse response = elasticsearchClient.rankEval(request);
saveMetricReport(
    querySet.version(),
    qrels.version(),
    "precision@10",
    response.metricScore(),
    response.details()
);
~~~

`RankEvalRequest`, `Metric.precisionAt`, `RankEvalResponse`, and the methods above are illustrative abstractions, not guaranteed API classes in every version. Check the generated Java API Client matching your cluster; if necessary, call the `/_rank_eval` REST endpoint via a managed HTTP client.

### 14.3. Separating Query Builders from Metric Runners

A controllable architecture:

1. Query repository stores versioned query sets.
2. Judgment repository stores qrels and rubric versions.
3. Ranking variant builder constructs Search API requests.
4. Evaluation runner calls `/_rank_eval` for each metric.
5. Result store saves per-query metrics, aggregates, and failures.
6. Report generator builds comparison tables, regressions, and segment breakdowns.

Never allow the metric runner to mutate the query set or judgments during evaluation. Measurement inputs must remain immutable throughout a run.

### 14.4. CI Regression Tests

You can run a small stable suite whenever changing:

- Mappings or analyzers.
- Synonym dictionaries.
- Query templates.
- Boosts or rescoring.
- Elasticsearch/Lucene versions.
- Vector models or hybrid fusion configurations.

Example policies:

- Overall NDCG@10 does not drop beyond an agreed threshold.
- Recall@20 does not drop significantly in the troubleshooting cohort.
- Precision@5 does not drop on navigational queries.
- No critical language group suffers severe regression.
- Search latency and resource usage stay within SLOs.

Thresholds must reflect baseline behavior and evaluation-set variance rather than copying an arbitrary number across products.

## 15. Common Mistakes and Misconceptions

| Misconception / Error | Consequence | Fix |
|---|---|---|
| Comparing only `_score` | Scores are not comparable across queries/indices/corpora | Use judgments and ranking metrics |
| Query set has only head queries | Misses long-tail and critical intents | Stratified sampling across intent/frequency/language |
| Labeling only baseline's top hits | Qrels biased toward old system | Candidate pooling from multiple rankings |
| Always treating unjudged as irrelevant | Penalizes systems surfacing newly discovered docs | Separate unjudged from explicit non-relevant, expand qrels |
| Treating high Precision as sufficient | May miss many relevant documents | Track Recall@k |
| Treating high MRR as perfect ranking | Measures only the first relevant hit | Check NDCG/Precision/Recall too |
| Omitting gain/threshold in NDCG | Results cannot be compared across teams | Record metric config and rubric |
| Changing qrels between runs | Unfair comparisons | Version query sets and judgments |
| Reporting only aggregate metrics | Hides segment regressions | Report per-query and per-segment breakdowns |
| Repeatedly tuning on the test set | Overfits the evaluation suite | Separate dev/validation/test |
| Treating clicks as absolute relevance labels | Position and presentation bias | Human judgments, debiasing, and A/B tests |
| Changing multiple factors at once | Cannot tell what caused improvements | Controlled experiments, one factor at a time |
| Ignoring failed `rank_eval` tasks | Aggregate metric omits queries | Inspect `failures` and coverage |
| Corpus changes during comparison | Ordering and judgments fall out of sync | Freeze snapshot or record corpus version |

## 16. Pre-Publication Evaluation Checklist

- [ ] Query set represents real traffic, intents, frequencies, and languages.
- [ ] Qrels have a defined rubric and relevance scale.
- [ ] Unjudged is distinguished from explicit non-relevant.
- [ ] Candidate pool spans multiple retrieval strategies.
- [ ] Inter-annotator disagreement is checked.
- [ ] Corpus, query set, qrels, and mappings are versioned.
- [ ] Metric, cutoff `k`, and relevance threshold are documented.
- [ ] Macro, per-query, and segment results are reported—not just one aggregate score.
- [ ] Baseline and variants use the exact same query/judgment sets.
- [ ] `failures` in the Rank Evaluation API response are checked.
- [ ] Latency/resources are evaluated alongside relevance metrics.
- [ ] A held-out test set untouched during tuning exists.
- [ ] An online experiment plan exists for high-impact user-facing changes.

## 17. Self-Check Questions

1. How does a query set differ from qrels?
2. Why does a query need judgments for both relevant and non-relevant documents?
3. How do Precision@k and Recall@k differ in their denominators?
4. If the first relevant document sits at rank 4, what is RR?
5. Does MRR reflect relevant documents from the second relevant position onward?
6. Why is NDCG suitable for multi-level relevance?
7. How are DCG, IDCG, and NDCG related?
8. Why must NDCG specify a gain function and handling for queries with zero relevant documents?
9. How does an unjudged document differ from an explicit rating of 0?
10. How do macro-averaging and micro-aggregation weight queries differently?
11. When is MRR more suitable than NDCG? When is NDCG more suitable than MRR?
12. Which inputs does Elasticsearch `_rank_eval` require to compute a metric?
13. How does `relevant_rating_threshold` affect Precision, Recall, and MRR?
14. What does `dcg.normalize=true` mean?
15. Why should you not change analyzers, boosts, and corpus at the same time in a comparison?
16. How can click data suffer from position bias?
17. Why must per-query metrics be stored instead of keeping only the aggregate metric?
18. How do you avoid overfitting a query set when tuning rankings?

### Scenario Exercise

A knowledge platform has 2 million documents and 4 query groups: API doc lookup, troubleshooting, conceptual learning, and unaccented Vietnamese queries. Engineering wants to raise NDCG@10; Product requires no drop in Recall@20 for troubleshooting and preserving MRR@5 for navigational queries. They are comparing a BM25 baseline, BM25 with title boost, and hybrid lexical/vector retrieval.

Design an evaluation plan:

1. Build a query set stratified across the four groups and frequencies.
2. Define a 0–3 relevance rubric and blind labeling workflow.
3. Build qrels from candidate pools across all three approaches.
4. Choose Precision@10, Recall@20, MRR@5, and NDCG@10 with clear thresholds/gains.
5. Use `_rank_eval` to measure each variant against the same query set/qrels.
6. Report macro, per-query, and segment metrics.
7. Analyze regressed queries, especially unaccented Vietnamese and troubleshooting.
8. Evaluate latency, resources, and online A/B guardrails.
9. Define rollout and rollback criteria combining both relevance and SLOs.

Explain why hybrid retrieval cannot be selected solely because one aggregate metric rose if troubleshooting or navigational cohorts fell below acceptable thresholds.

## 18. References

- [Rank evaluation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval) — submitting search requests and relevance ratings to evaluate ranking.
- [Relevance tuning](https://www.elastic.co/docs/solutions/search/relevance) — approaches for tuning relevance and ranking.
- [Query and filter context](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-filter-context) — distinguishing scoring from filtering.
- [Explain API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-explain) — investigating document scores.
- [Search profile](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-profile) — analyzing query execution cost.

**Completion Criteria:** Learners can construct a versioned query set and qrels with a rubric; compute and explain Precision@k, Recall@k, MRR@k, and NDCG@k; run `_rank_eval` across multiple queries; compare baseline and ranking variants on identical judgments; analyze results by query and segment; and articulate the limits of offline metrics prior to rollout decisions.
