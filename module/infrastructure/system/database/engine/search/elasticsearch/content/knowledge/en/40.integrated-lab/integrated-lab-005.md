# Building Hybrid Keyword-Vector Search and Evaluating Labeled Query Sets

This lesson belongs to the **Integrated Labs** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for indexing, full-text search, and document data analysis, from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration.

In this lab, you build a search endpoint combining BM25 and approximate kNN, fuse both ranked lists using Reciprocal Rank Fusion (RRF), and evaluate ranking quality against a labeled query set (query set + relevance judgments). The lab uses a product catalog to demonstrate both queries requiring exact matching such as product codes/names and natural-language intent queries.

The goal is not merely getting a hybrid query to return results. You will build a fixed evaluation dataset, compare lexical-only, vector-only, and hybrid search, read metrics at top K, tune parameters based on evidence, and record a reproducible configuration.

## Objectives

After this lesson, you can:

- Explain the roles and limitations of lexical search, dense vector search, and hybrid search.
- Design a mapping containing text, keyword, filter fields, and dense_vector.
- Generate document embeddings and query embeddings using the same model.
- Run BM25, approximate kNN, and the RRF retriever.
- Apply identical tenant/category/status filters to both lexical and vector branches.
- Design a representative query set and qrels with per-query relevance labels.
- Distinguish binary relevance from graded relevance.
- Evaluate Precision@K, Recall@K, MRR, and NDCG@K.
- Use the Elasticsearch Rank Evaluation API for supported Query DSL queries.
- Evaluate RRF results using the same qrels in a test harness.
- Tune rank_window_size, rank_constant, k, num_candidates, and query fields.
- Prevent leakage between the tuning set and the final test set.
- Productionize hybrid search with logging, versioning, security, and monitoring.

## 1. Problem Statement and Architecture

### 1.1. When Is Hybrid Search Needed?

Lexical search relies on tokens, analyzers, term frequency, and BM25. It works well when users type exact names, codes, models, SKUs, brands, or terms requiring precise matching. For example, searching "MX Keys Mini" needs strong signals from the product name.

Vector search compares the query embedding against document embeddings. It can find documents sharing the same meaning even when phrased differently. For example, "headphones used on airplanes to reduce noise" can find a product described as "active noise cancellation for flights" even without verbatim keyword overlap.

Each approach has weaknesses:

| Search Method | Strengths | Risks |
|---|---|---|
| Lexical/BM25 | Matches specific names, codes, keywords, and phrases | Struggles when queries use synonyms or different phrasing |
| Dense vector/kNN | Captures semantic similarity | Can miss exact codes, model numbers, or rare keywords |
| Hybrid | Combines exact lexical signals and semantic similarity | Requires evaluation, filter parity, and managing costs of two branches |

Hybrid search executes multiple retrievers and fuses their results into a single ranking. In this lab, RRF combines rankings from BM25 and kNN. RRF works well because the two branches have incomparable score scales: BM25 scores and vector similarity scores do not share the same unit.

### 1.2. Processing Flow

```mermaid
flowchart LR
    A["User query"] --> B["Normalize query and filters"]
    B --> C["Embedding model"]
    B --> D["BM25 / standard retriever"]
    C --> E["kNN retriever"]
    D --> F["RRF fusion"]
    E --> F
    F --> G["Top K results"]
    G --> H["Search UI / API"]
    I["Query set + qrels"] --> J["Evaluation harness"]
    G --> J
    J --> K["P@K / MRR / NDCG@K"]
    K --> L["Tuning and regression tests"]
```

Both retrieval branches must use the same index, same tenant scope, and same business constraints. If lexical search only scans the current tenant while vector search scans the entire catalog, fused results can leak data or yield inconsistent rankings.

### 1.3. Elasticsearch Version

The RRF retriever reached generally available status in Elasticsearch 8.16. This lab uses retriever tree syntax and dense_vector with approximate kNN. If your cluster runs an older version, check feature/version compatibility; you can execute two separate queries and fuse rankings in the application layer, or upgrade the cluster following system procedures.

The mapping and REST API examples below use syntax common to Elasticsearch 8.16+ and remain compatible with newer versions supporting retrievers. Certain vector indexing/quantization details vary by version; always verify against the exact deployed version.

## 2. Preparing the Corpus and Embeddings

### 2.1. Document Design

The demo catalog uses these fields:

| Field | Mapping | Purpose |
|---|---|---|
| productId | keyword | Product code and identifier |
| title | text + keyword subfield | BM25 and exact sorting/filtering if needed |
| description | text | Full-text content |
| category | keyword | Business filter |
| brand | keyword | Filter/facet |
| status | keyword | Search only active products |
| price | scaled_float | Filter/range |
| embedding | dense_vector | Approximate kNN |

A dense vector is a numeric array with fixed dimensionality. The dims value must match the embedding model's output exactly. You cannot generate document vectors with model A and query vectors with model B, even if both models share the same dimensionality; their vector spaces are not guaranteed to be compatible.

### 2.2. Creating the Index

To make the lab easy to run on a single-node cluster, the example uses one primary shard and zero replicas. This configuration is only for hands-on practice; production requires shards/replicas sized for capacity, HA, and workload.

```http
PUT /products-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "1s"
  },
  "mappings": {
    "properties": {
      "productId": { "type": "keyword" },
      "title": {
        "type": "text",
        "analyzer": "standard",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "description": {
        "type": "text",
        "analyzer": "standard"
      },
      "category": { "type": "keyword" },
      "brand": { "type": "keyword" },
      "status": { "type": "keyword" },
      "price": {
        "type": "scaled_float",
        "scaling_factor": 100
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
```

The lab intentionally uses three-dimensional vectors to keep requests compact. The vectors below are synthetic vectors to verify wiring and query behavior, not meaningful linguistic embeddings. In real deployments, replace them with embeddings produced by a single model; set dims to the model's output size and use the exact same model/version for both documents and queries.

With real data, configure the dense_vector field with realistic dimensions (e.g., 384, 768, or 1,024 depending on the model), appropriate similarity, and version-specific index options. Approximate kNN builds vector index structures, increasing ingest cost and memory/disk footprint. Dense vectors are not used for sorting or aggregations like regular numeric fields.

### 2.3. Loading Demo Data

The demo dataset has eight products across three semantic groups: audio, charging, and computing. Synthetic vectors are designed so audio items cluster together, charging items cluster together, and keyboard items cluster together.

```http
POST /products-lab/_bulk?refresh=true
{"index":{"_id":"P-001"}}
{"productId":"P-001","title":"QuietFlight ANC Headphones","description":"Over-ear Bluetooth headphones with active noise cancellation and long battery life for flights and travel.","category":"audio","brand":"AcmeAudio","status":"active","price":3290000,"embedding":[0.96,0.10,0.02]}
{"index":{"_id":"P-002"}}
{"productId":"P-002","title":"AirBuds Pro Wireless Earbuds","description":"Compact wireless earbuds with noise isolation for commuting and calls.","category":"audio","brand":"AcmeAudio","status":"active","price":1890000,"embedding":[0.90,0.15,0.04]}
{"index":{"_id":"P-003"}}
{"productId":"P-003","title":"Studio Reference Headphones","description":"Wired over-ear studio monitor headphones with neutral sound for audio production.","category":"audio","brand":"StudioWorks","status":"active","price":2790000,"embedding":[0.78,0.25,0.02]}
{"index":{"_id":"P-004"}}
{"productId":"P-004","title":"Portable Bluetooth Speaker","description":"Compact outdoor speaker for travel, music and small gatherings.","category":"audio","brand":"SoundTrail","status":"active","price":1490000,"embedding":[0.72,0.18,0.22]}
{"index":{"_id":"P-005"}}
{"productId":"P-005","title":"Braided USB-C Fast Charge Cable","description":"USB Type-C cable supporting fast charging and data transfer for phones and tablets.","category":"charging","brand":"VoltLab","status":"active","price":290000,"embedding":[0.02,0.96,0.04]}
{"index":{"_id":"P-006"}}
{"productId":"P-006","title":"65W GaN USB-C Charger","description":"Compact fast charger with USB-C Power Delivery for laptops and mobile devices.","category":"charging","brand":"VoltLab","status":"active","price":990000,"embedding":[0.05,0.90,0.10]}
{"index":{"_id":"P-007"}}
{"productId":"P-007","title":"Mechanical Keyboard for Coding","description":"Compact mechanical keyboard with tactile switches for programming and office work.","category":"computing","brand":"KeyForge","status":"active","price":2190000,"embedding":[0.01,0.05,0.98]}
{"index":{"_id":"P-008"}}
{"productId":"P-008","title":"Wireless Ergonomic Keyboard","description":"Low-profile wireless keyboard designed for comfortable typing at a workstation.","category":"computing","brand":"KeyForge","status":"active","price":1790000,"embedding":[0.02,0.10,0.94]}
```

The bulk response must have errors=false. If an item fails mapping, fix the mapping or payload and reload before evaluating. Check document count and sample documents:

```http
GET /products-lab/_count
```

```http
GET /products-lab/_search
{
  "size": 8,
  "_source": [
    "productId",
    "title",
    "category",
    "embedding"
  ],
  "query": {
    "match_all": {}
  }
}
```

### 2.4. Production Embedding Pipeline

In a real system, never manually populate vectors:

1. Select an embedding model appropriate for the language and domain.
2. Define the input text: title, description, category, or a structured combination.
3. Apply identical text preprocessing at ingest and query time.
4. Generate document vectors with the chosen model.
5. Write vectors into the dense_vector field.
6. When users search, generate query vectors using the exact same model/version.
7. Pass the query vector to the kNN retriever.
8. Track model version and embedding version in pipeline metadata.

If you change the model, dimensions, or preprocessing, regenerate embeddings and usually reindex into a new index. Never mix vectors from two models in the same field without a verified vector-space transformation.

## 3. Running Each Retrieval Branch Independently

Before fusing, measure lexical and vector search independently to see what each branch contributes. If neither branch retrieves a relevant candidate, RRF cannot conjure the missing document on its own.

### 3.1. Lexical Search with BM25

Example user query: "headphones for quiet flights". The query searches title and description, prioritizes title with a boost, and filters category and status:

```http
POST /products-lab/_search
{
  "size": 5,
  "query": {
    "bool": {
      "must": [
        {
          "multi_match": {
            "query": "headphones for quiet flights",
            "fields": [
              "title^3",
              "description"
            ],
            "type": "best_fields"
          }
        }
      ],
      "filter": [
        { "term": { "category": "audio" } },
        { "term": { "status": "active" } }
      ]
    }
  }
}
```

BM25 relies on tokens produced by the analyzer. Boosting title^3 gives title matches greater impact than description matches. Filters add no relevance score and exclude out-of-scope results.

### 3.2. Approximate kNN Search

The synthetic query vector corresponds to the intent of finding headphones for flights. kNN retrieves the documents closest to the query vector:

```http
POST /products-lab/_search
{
  "size": 5,
  "knn": {
    "field": "embedding",
    "query_vector": [0.95, 0.12, 0.03],
    "k": 5,
    "num_candidates": 20,
    "filter": {
      "bool": {
        "filter": [
          { "term": { "category": "audio" } },
          { "term": { "status": "active" } }
        ]
      }
    }
  }
}
```

Parameter meanings:

- field: the dense_vector field to search.
- query_vector: the query embedding.
- k: number of vector results to return.
- num_candidates: number of candidates explored per shard before selecting results; higher values can improve recall at higher cost.
- filter: filter conditions applied during kNN retrieval.

The query vector must have three dimensions in this lab and belong to the same similarity/model space as indexed vectors. In production, dimensionality is typically larger and num_candidates must be benchmarked against recall, latency, shard count, and resources.

### 3.3. Why Filter Both Branches?

Category/status filters must appear in both the lexical query and the kNN filter. Filtering only after fusion allows out-of-scope documents to occupy slots inside the candidate window, reducing valid results. In multi-tenant environments, the tenant filter is a security boundary and must be enforced server-side in every retrieval branch.

## 4. Fusing BM25 and Vector Results with RRF

### 4.1. Why Not Add Scores Directly?

BM25 and vector similarity follow different score distributions. Adding raw scores with an arbitrary weight easily lets one branch dominate the other merely due to a larger numeric range.

RRF uses only each document's rank position within each list. Formula:

```text
RRF_score(document) =
  Σ 1 / (rank_constant + rank_in_retriever)
```

If a document does not appear in a list, that branch contributes 0. Documents appearing near the top across multiple branches receive a higher combined score.

### 4.2. Hybrid Query with the RRF Retriever

The request below runs a standard retriever for BM25 and a kNN retriever for vector search, then fuses both lists:

```http
POST /products-lab/_search
{
  "size": 5,
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "bool": {
                "must": [
                  {
                    "multi_match": {
                      "query": "headphones for quiet flights",
                      "fields": [
                        "title^3",
                        "description"
                      ]
                    }
                  }
                ],
                "filter": [
                  { "term": { "category": "audio" } },
                  { "term": { "status": "active" } }
                ]
              }
            }
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.95, 0.12, 0.03],
            "k": 8,
            "num_candidates": 20,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "category": "audio" } },
                  { "term": { "status": "active" } }
                ]
              }
            }
          }
        }
      ],
      "rank_window_size": 8,
      "rank_constant": 20
    }
  }
}
```

RRF requires at least two child retrievers. rank_window_size is the number of candidates taken from each branch for fusion and must be greater than or equal to the final size. rank_constant controls how much lower-ranked positions contribute: larger values narrow score gaps between ranks and give lower-positioned results relatively greater influence.

With large catalogs, a larger rank_window_size can improve the chance of surfacing relevant documents from one branch, but increases search and merge cost. Do not blindly default to 100 or 1,000; measure against your query set.

### 4.3. Filters, Sorting, and RRF Limitations

Place filters inside each retriever so both candidate sets respect the same business scope. RRF currently supports features such as aggregations, highlighting, collapse, and profiling; certain options such as top-level sort, scroll, and rescore are not supported within an RRF retriever. If business ordering is needed, determine clearly whether it is a relevance requirement or post-retrieval sorting.

RRF produces a unified ranked list, not a guarantee that every good document is found. If candidate generation in both branches misses the right document, improve queries, embeddings, filters, or candidate windows before tuning rank_constant.

## 5. Building a Labeled Query Set (Query Set and Qrels)

### 5.1. What Does an Evaluation Set Need?

An evaluation set consists of three parts:

1. **Fixed corpus:** the index and data version used for experiments.
2. **Query set:** queries representing real search needs.
3. **Qrels:** relevance judgments, i.e., labels indicating how relevant documents are to each query.

A document can be highly relevant to query A yet irrelevant to query B. Therefore, labels must be attached to `(query_id, document_id)` pairs rather than fixed globally on documents.

### 5.2. Graded Relevance Scale

The lab uses a 0–3 scale:

| Rating | Meaning |
|---:|---|
| 0 | Not relevant |
| 1 | Partially relevant or an alternative option |
| 2 | Good match for the intent |
| 3 | Highly relevant, directly satisfies the intent |

Write clear guidelines for human labelers. For example, for "headphones for quiet flights", active noise-canceling over-ear headphones might get 3; noise-isolating earbuds might get 2; wired studio headphones might get 1 or 2 depending on criteria; a Bluetooth speaker gets 0.

Do not label based on the search engine's current ranking. Annotators should inspect the query and document content without knowing where BM25 or vector search currently ranks the document.

### 5.3. Demo Query Set

Use these queries to test three intent groups:

| Query ID | Query text | Intent | Filter |
|---|---|---|---|
| q01 | headphones for quiet flights | Find noise-canceling headphones for flights | category=audio |
| q02 | USB-C cable for fast charging | Find a USB-C fast charging cable | category=charging |
| q03 | keyboard for programming | Find a keyboard for programming | category=computing |

This trio is only enough for a basic lab. A real evaluation set should contain dozens to hundreds of queries covering exact SKUs, brand names, synonyms, short/long queries, typos, different languages, ambiguous queries, filter combinations, zero-result queries, and needs across user segments.

### 5.4. Demo Qrels

The table below assigns ratings to documents. In this lab, we explicitly label irrelevant documents too to illustrate rating 0. For large datasets, you can store only evaluated judgments; decide explicitly how unlabeled documents are treated in metrics.

| Query | P-001 | P-002 | P-003 | P-004 | P-005 | P-006 | P-007 | P-008 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| q01 | 3 | 2 | 1 | 0 | 0 | 0 | 0 | 0 |
| q02 | 0 | 0 | 0 | 0 | 3 | 2 | 0 | 0 |
| q03 | 0 | 0 | 0 | 0 | 0 | 0 | 3 | 2 |

For example, q02 rates the USB-C fast charge cable as 3 and the USB-C charger as 2 because it relates to fast charging though it is not a cable; audio and keyboard products are unrelated to this intent and receive 0. For q01, wired studio headphones receive only 1 because they are the right product type but lack noise-cancellation/travel signals.

### 5.5. Qrels Quality and Coverage

- Apply the same guidelines across all queries.
- For critical queries, use at least two independent labelers and an adjudication process for disagreements.
- Measure inter-annotator agreement; investigate queries with high disagreement.
- Ensure qrels cover the top K of multiple retrieval branches, not just current production top results.
- Include hard negatives in the evaluation set to verify the system distinguishes similar products.
- Version the query set, qrels, corpus, and guidelines.
- Never alter labels after inspecting a configuration's results just to make that configuration look better.
- Keep a held-out test set never used for parameter tuning.

## 6. Evaluating Retrieval Quality

### 6.1. Key Metrics

No single metric captures search quality completely. Choose metrics aligned with product goals:

| Metric | What It Measures | When Useful |
|---|---|---|
| Precision@K | Fraction of relevant results in top K | Users want few irrelevant results |
| Recall@K | Fraction of all relevant documents found in top K | Do not want to miss good candidates |
| MRR@K | Position of the first relevant result | Queries with one main answer or users usually pick the top result |
| NDCG@K | Ranking quality accounting for relevance grades | Graded labels 0–3 exist and highly relevant items belong at the top |
| ERR@K | User cascade model stopping once satisfied | Finding one good answer, such as Q&A or navigation |

Precision@K:

```text
P@K = relevant_documents_in_top_K / K
```

Recall@K:

```text
R@K = relevant_documents_in_top_K / all_relevant_documents_in_qrels
```

The reciprocal rank of a query is the inverse rank of the first relevant result. MRR is the mean reciprocal rank across all queries:

```text
RR(q) = 1 / rank_of_first_relevant_result
MRR = average(RR(q)) over all queries
```

With graded relevance, DCG accounts for both rating and position:

```text
DCG@K = sum((2^rating_i - 1) / log2(i + 1))
NDCG@K = DCG@K / IDCG@K
```

IDCG is the ideal DCG if documents were sorted by rating descending. NDCG ranges from 0 to 1 when the ideal score is nonzero. A rating-3 document at rank 1 contributes much more than a rating-1 document; placing the same document lower reduces its contribution.

### 6.2. Choosing Metrics by User Behavior

- For exact product code queries, prioritize MRR and Precision@1/3.
- For exploratory category browsing, track Recall@10 and NDCG@10.
- When products have varying degrees of suitability, use NDCG instead of binary relevant/irrelevant counts.
- For queries with many good results, do not look solely at MRR because it cares only about the first relevant hit.
- Always slice metrics by intent, category, language, and tenant group; an overall average can mask degradation in a specific query slice.

### 6.3. Macro Average vs. Traffic-Weighted Average

Macro average gives every query equal weight. This prevents rare but important queries from being drowned out by popular ones.

Traffic-weighted average weights queries by real search volume. This reflects overall user impact but can overlook smaller high-value query segments.

Reports should include both aggregate scores and per-query-group breakdowns. Never change the averaging method between baseline and candidate runs.

## 7. Using the Elasticsearch Rank Evaluation API

### 7.1. The API Needs a Query Set and Ratings

The Rank Evaluation API accepts a list of search requests, each with an ID, query, and document ratings list. It can compute Precision, Recall, Mean Reciprocal Rank, DCG/NDCG, and Expected Reciprocal Rank.

Example evaluating BM25 for query q01 with NDCG@5:

```http
POST /products-lab/_rank_eval
{
  "requests": [
    {
      "id": "q01",
      "request": {
        "query": {
          "bool": {
            "must": [
              {
                "multi_match": {
                  "query": "headphones for quiet flights",
                  "fields": ["title^3", "description"]
                }
              }
            ],
            "filter": [
              { "term": { "category": "audio" } },
              { "term": { "status": "active" } }
            ]
          }
        },
        "size": 5
      },
      "ratings": [
        { "_index": "products-lab", "_id": "P-001", "rating": 3 },
        { "_index": "products-lab", "_id": "P-002", "rating": 2 },
        { "_index": "products-lab", "_id": "P-003", "rating": 1 },
        { "_index": "products-lab", "_id": "P-004", "rating": 0 },
        { "_index": "products-lab", "_id": "P-005", "rating": 0 },
        { "_index": "products-lab", "_id": "P-006", "rating": 0 },
        { "_index": "products-lab", "_id": "P-007", "rating": 0 },
        { "_index": "products-lab", "_id": "P-008", "rating": 0 }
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

In real qrels, add one request per query with its corresponding ratings. You can invoke the API separately for Precision, Recall, MRR, or normalized DCG; keep query set, ratings, and K identical across comparisons.

### 7.2. Evaluating Vector-Only via Query DSL

To measure the vector branch alone, you can use a kNN query inside Query DSL if your deployed version supports that query form. Example:

```http
POST /products-lab/_rank_eval
{
  "requests": [
    {
      "id": "q01-vector",
      "request": {
        "query": {
          "knn": {
            "field": "embedding",
            "query_vector": [0.95, 0.12, 0.03],
            "k": 5,
            "num_candidates": 20,
            "filter": {
              "bool": {
                "filter": [
                  { "term": { "category": "audio" } },
                  { "term": { "status": "active" } }
                ]
              }
            }
          }
        },
        "size": 5
      },
      "ratings": [
        { "_index": "products-lab", "_id": "P-001", "rating": 3 },
        { "_index": "products-lab", "_id": "P-002", "rating": 2 },
        { "_index": "products-lab", "_id": "P-003", "rating": 2 },
        { "_index": "products-lab", "_id": "P-004", "rating": 0 },
        { "_index": "products-lab", "_id": "P-005", "rating": 0 },
        { "_index": "products-lab", "_id": "P-006", "rating": 0 },
        { "_index": "products-lab", "_id": "P-007", "rating": 0 },
        { "_index": "products-lab", "_id": "P-008", "rating": 0 }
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

If a specific version does not accept a knn query inside Rank Evaluation API requests, execute vector queries via _search and compute metrics in the test harness. Always verify the API against your exact Elasticsearch version before adding it to CI.

### 7.3. Limitations When Evaluating RRF

The Rank Evaluation API currently describes its request section with Query DSL query and size; the request schema does not expose a retriever tree to pass an RRF retriever directly. Therefore, do not paste a retriever.rrf object into a `_rank_eval` request and assume the API will evaluate it.

To evaluate hybrid ranking, use the same qrels but:

1. Send each query to `_search` with the RRF retriever.
2. Collect the ordered list of returned document IDs.
3. Join document IDs with ratings by query ID.
4. Compute P@K, Recall@K, MRR@K, and NDCG@K in the test harness.
5. Aggregate macro/traffic-weighted averages and slice by intent.
6. Record response IDs, query version, qrels version, index version, and RRF parameters.

This evaluates the true final RRF ranking rather than evaluating only a sub-branch.

### 7.4. Reading the Rank Evaluation Response

The response includes overall metric_score, per-query details, execution timing, hits with ratings, unrated_docs, and failures.

- metric_score: overall score of the metric being run.
- details: breakdown per request ID.
- hits: returned documents and their corresponding ratings.
- unrated_docs: documents appearing in results without a judgment yet.
- failures: errors encountered while running a specific request.

If unrated_docs is high, qrels do not sufficiently cover the candidate pool. Do not prematurely conclude the system returns irrelevant results; add judgments for unrated documents.

By default, ignore_unlabeled=false counts unlabeled documents as irrelevant in Precision metrics. If set to true, unlabeled documents are excluded from the calculation. Pick one policy and document it in reports; do not switch policies between runs.

## 8. Test Harness for RRF Results

### 8.1. Evaluation Data Structure

You can store the query set as JSON:

```json
{
  "datasetVersion": "catalog-qrels-v1",
  "index": "products-lab",
  "queries": [
    {
      "id": "q01",
      "text": "headphones for quiet flights",
      "filter": { "category": "audio", "status": "active" },
      "queryVector": [0.95, 0.12, 0.03],
      "ratings": {
        "P-001": 3,
        "P-002": 2,
        "P-003": 1,
        "P-004": 0,
        "P-005": 0,
        "P-006": 0,
        "P-007": 0,
        "P-008": 0
      }
    },
    {
      "id": "q02",
      "text": "USB-C cable for fast charging",
      "filter": { "category": "charging", "status": "active" },
      "queryVector": [0.02, 0.96, 0.06],
      "ratings": {
        "P-001": 0,
        "P-002": 0,
        "P-003": 0,
        "P-004": 0,
        "P-005": 3,
        "P-006": 2,
        "P-007": 0,
        "P-008": 0
      }
    },
    {
      "id": "q03",
      "text": "keyboard for programming",
      "filter": { "category": "computing", "status": "active" },
      "queryVector": [0.01, 0.08, 0.96],
      "ratings": {
        "P-001": 0,
        "P-002": 0,
        "P-003": 0,
        "P-004": 0,
        "P-005": 0,
        "P-006": 0,
        "P-007": 3,
        "P-008": 2
      }
    }
  ]
}
```

Do not commit queryVector to public files if vectors come from a costly inference endpoint or sensitive data; you can store query text and generate vectors during test execution. Either way, version the model and preprocessing.

### 8.2. Computing Metrics from Rankings

The test harness takes rankedIds as the ordered list of document IDs from hybrid `_search` and ratings as a map from document ID to grade. JavaScript example:

```javascript
function precisionAtK(rankedIds, ratings, k) {
  const relevant = rankedIds.slice(0, k)
    .filter(id => (ratings[id] ?? 0) >= 1).length;
  return relevant / k;
}

function recallAtK(rankedIds, ratings, k) {
  const totalRelevant = Object.values(ratings)
    .filter(rating => rating >= 1).length;
  if (totalRelevant === 0) return 0;

  const retrievedRelevant = rankedIds.slice(0, k)
    .filter(id => (ratings[id] ?? 0) >= 1).length;

  return retrievedRelevant / totalRelevant;
}

function mrrAtK(rankedIds, ratings, k) {
  const rank = rankedIds.slice(0, k)
    .findIndex(id => (ratings[id] ?? 0) >= 1);
  return rank < 0 ? 0 : 1 / (rank + 1);
}

function ndcgAtK(rankedIds, ratings, k) {
  const dcg = rankedIds.slice(0, k).reduce((sum, id, index) => {
    const grade = ratings[id] ?? 0;
    return sum + (Math.pow(2, grade) - 1) / Math.log2(index + 2);
  }, 0);

  const idealGrades = Object.values(ratings)
    .sort((a, b) => b - a)
    .slice(0, k);

  const idcg = idealGrades.reduce((sum, grade, index) => {
    return sum + (Math.pow(2, grade) - 1) / Math.log2(index + 2);
  }, 0);

  return idcg === 0 ? 0 : dcg / idcg;
}
```

This snippet assumes qrels have fully labeled the evaluated corpus; missing ratings default to 0. If qrels are incomplete, adopt an explicit unjudged policy or add labels before comparing.

### 8.3. Running the Same Query Set Across Three Methods

For each query, run:

- Lexical-only: standard retriever or BM25 query.
- Vector-only: kNN retriever.
- Hybrid: RRF combining standard + kNN.

Keep filters, query text, query vectors, candidate sizes, and index snapshot identical. Record top 10 IDs and scores for each method, then compute the same metrics for all three.

Sample report table:

| Query | Method | P@5 | Recall@5 | MRR@5 | NDCG@5 |
|---|---|---:|---:|---:|---:|
| q01 | BM25 | 0.60 | 1.00 | 1.00 | 0.91 |
| q01 | kNN | 0.60 | 1.00 | 1.00 | 0.91 |
| q01 | RRF | 0.60 | 1.00 | 1.00 | 0.95 |
| q02 | BM25 | 0.40 | 0.67 | 1.00 | 0.78 |
| q02 | kNN | 0.60 | 1.00 | 1.00 | 0.90 |
| q02 | RRF | 0.60 | 1.00 | 1.00 | 0.94 |

The numbers above only illustrate presentation format, not actual cluster measurements. Actual results depend on corpus, embedding model, analyzer, queries, and qrels.

## 9. Controlled Tuning of Hybrid Search

### 9.1. Check Candidate Recall First

RRF only fuses documents brought into a candidate list by at least one branch. If relevant documents appear in neither BM25 nor kNN top candidates, changing rank_constant will not help.

Before tuning RRF:

1. Measure Recall@K for BM25.
2. Measure Recall@K for kNN.
3. Verify filters and tenant scoping.
4. Increase num_candidates stepwise and measure recall/latency.
5. Check the embedding model and text preprocessing.
6. Only then tune RRF.

### 9.2. Parameters to Experiment With

| Parameter | Effect | How to Test |
|---|---|---|
| BM25 fields/boost | Changes lexical candidates/ranking | title^2, title^3, description, synonyms |
| k | Target vector result count | 5, 10, 20 |
| num_candidates | Per-shard candidate exploration | 20, 50, 100 |
| rank_window_size | Candidates per branch fed into fusion | 10, 20, 50 |
| rank_constant | Weight given to lower ranks | 20, 40, 60 |
| embedding model | Semantic space | Compare on dev set with fixed qrels |
| filter | Permitted document set | Verify identical conditions on both branches |

Do not change multiple parameters simultaneously. Run a controlled experiment matrix, save configs, and compare against baseline.

### 9.3. Train/Dev/Test Workflow

Split the query set by purpose:

- Dev/tuning set: used to adjust field boosts, k, num_candidates, rank_window_size, and rank_constant.
- Test set: run only after finalizing configuration; never used for tuning.
- Regression set: stable query suite run on every mapping, analyzer, model, or query template change.

If the same user intent or near-paraphrase queries appear in both dev and test, test results can become overly optimistic. Split by intent/session/topic when necessary to reduce leakage.

### 9.4. Accepting Changes Based on Trade-Offs

Do not simply pick the configuration with the highest NDCG. Also inspect:

- p50/p95/p99 latency.
- CPU, heap, vector memory, and disk.
- Query throughput.
- Candidate recall.
- Error rate and timeouts.
- Quality across query slices.
- Impact on large/small tenants and rare queries.

A configuration that nudges NDCG@10 slightly upward while doubling p99 latency may violate SLAs. Set acceptance thresholds before running experiments.

## 10. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| kNN returns dimension mismatch error | Query vector differs from mapping dims | Check model output and mapping dims |
| Vector branch returns confusing results | Inconsistent model/preprocessing | Use identical model/version for docs and queries |
| BM25 is good but hybrid drops | Candidate window or RRF parameter mismatch | Inspect top candidates per branch, tune window/constant |
| Hybrid misses right document | Both branches missed the candidate | Improve lexical fields, model, or num_candidates |
| Query returns cross-tenant results | Filter applied to only one branch | Enforce server-side tenant filter in every retriever |
| RRF query rejects sort/scroll | Option unsupported by RRF | Remove sort/scroll or handle in another step |
| NDCG fluctuates wildly across runs | Corpus/qrels/model/index changed | Version data and freeze test snapshots |
| Rank eval reports many unrated_docs | Low qrels coverage | Add judgments and broaden candidate pools |
| High Precision but low Recall | Candidate set too narrow or query too strict | Increase candidate window, check filters |
| Vector latency spikes | Large num_candidates/k or heavy vector index | Measure trade-offs and review index options |

## 11. Security and Operations

- Derive tenant filters from server-verified identity; never trust arbitrary tenant IDs from requests.
- Do not allow clients to send retriever trees or unrestricted raw Query DSL directly.
- Allowlist searchable, filterable, and boostable fields.
- Bound k, num_candidates, rank_window_size, size, and timeouts.
- Protect the embedding endpoint with dedicated credentials and quotas.
- Do not log queries or embeddings containing sensitive data without an approved policy.
- Record model ID, model version, index version, query template version, and qrels version.
- Provide a lexical fallback when the embedding service is temporarily unavailable.
- Monitor per-branch latency, candidate counts, empty results, timeouts, and inference errors.
- When changing models or dimensions, create a new index and reindex; never mix vector versions in the same field.
- Maintain a regression suite to catch analyzer or mapping changes that degrade search relevance.

## 12. End-to-End Lab Execution

Follow this sequence:

1. Create the `products-lab` index with text, keyword, filter fields, and `dense_vector`.
2. Load the eight demo documents and confirm the Bulk response has zero item errors.
3. Run lexical-only for q01, q02, and q03; save top 5 IDs.
4. Run vector-only with matching query vectors; save top 5 IDs.
5. Run RRF with both retrievers and identical filters; save top 5 IDs.
6. Build the query set and qrels per the tables in Section 5.
7. Run the Rank Evaluation API for the lexical baseline using NDCG@5.
8. Run the Rank Evaluation API for vector Query DSL if supported by your version; otherwise compute metrics in the harness.
9. Compute P@5, Recall@5, MRR@5, and NDCG@5 for RRF results.
10. Compare per-query metrics and macro averages across all three methods.
11. Vary `rank_window_size` and `rank_constant` across an experiment matrix.
12. Increase `num_candidates` and measure candidate recall alongside latency.
13. Select the configuration on the dev set, then evaluate once on the test set.
14. Save the query set, qrels, model version, mapping, config, and report.
15. Write a conclusion summarizing metric gains/losses, latency cost, and affected query slices.

### Expected Deliverables

A completed lab should include:

- Index mapping and dataset with embeddings.
- Three labeled queries and versioned qrels.
- Lexical-only, vector-only, and hybrid results for the same query set.
- Metric report showing P@5, Recall@5, MRR@5, and NDCG@5.
- Selected RRF configuration with rationale.
- List of queries with degraded relevance and remediation plan.
- Description of synthetic vector limitations and plan for substituting a real embedding model.

## 13. Production Checklist

- [ ] Lexical fields, analyzers, and boosts reflect language and business domain.
- [ ] Document and query embeddings use the same model/version/preprocessing.
- [ ] Dense vector dimensions and similarity are verified.
- [ ] Vector index options are chosen for your version and workload.
- [ ] Tenant/status/category filters are applied to every retriever.
- [ ] BM25 and kNN have been benchmarked independently.
- [ ] RRF rank_window_size, rank_constant, and size are backed by measurements.
- [ ] Query set is representative and qrels have clear guidelines.
- [ ] Graded labels exist where degrees of relevance matter.
- [ ] Qrels coverage is tracked; unrated_docs are not misinterpreted.
- [ ] Dev/test split prevents leakage.
- [ ] P@K, Recall@K, MRR, and NDCG are selected per user intent.
- [ ] Regression tests run on mapping, analyzer, model, or query template changes.
- [ ] Request limits, timeouts, fallback, and authorization are enforced.
- [ ] Dashboards monitor per-branch latency, errors, candidate sizes, and quality drift.

## 14. Review Questions

1. How do lexical search and dense vector search differ in representing relevance?
2. Why should BM25 scores not be added directly to cosine similarity scores?
3. How does RRF use rank positions to combine results?
4. How does `rank_window_size` affect recall and latency?
5. How does `num_candidates` differ from `k`?
6. Why must query and document embeddings use the same model and preprocessing?
7. How do qrels differ from a query set?
8. When should graded relevance be used instead of binary relevance?
9. Which two questions do Precision@K and Recall@K answer?
10. What limitation does MRR have when a query has multiple relevant results?
11. How does NDCG account for both position and document grade?
12. Why can hybrid RRF not be evaluated directly using a single Query DSL Rank Evaluation API request?
13. How are unrated documents treated when `ignore_unlabeled=false`?
14. Why should dev and test sets be split by intent/session?
15. When should the system fall back to lexical-only?

## 15. References

- [Elastic — Hybrid search](https://www.elastic.co/docs/solutions/search/hybrid-search)
- [Elastic — Reciprocal rank fusion](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/reciprocal-rank-fusion)
- [Elastic — RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever)
- [Elastic — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector)
- [Elastic — kNN search](https://www.elastic.co/docs/solutions/search/vector/knn)
- [Elastic — kNN query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query)
- [Elastic — Ranking evaluation](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/search-rank-eval)
- [Elastic — Rank evaluation API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-rank-eval)
- [Elastic — Retrievers](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers)

Hybrid search achieves a better ranking when lexical and semantic retrieval complement each other. Labeled query sets verify whether those improvements genuinely serve user needs rather than merely polishing a handful of examples. By holding the corpus, qrels, model version, and query profile fixed, then comparing BM25, kNN, and RRF using top-K metrics, engineering teams can tune with evidence and catch regressions before shipping changes to production.
