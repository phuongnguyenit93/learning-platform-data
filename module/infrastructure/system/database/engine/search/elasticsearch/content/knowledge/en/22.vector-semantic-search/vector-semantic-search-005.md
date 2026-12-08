# k, num_candidates, Filters, and Recall-Latency Trade-offs

**Chapter:** Vector and Semantic Search  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Scope:** Understand the roles of k and num_candidates in approximate k-nearest neighbors (ANN); tune HNSW search width; use pre-filter and post-filter with proper semantics; measure recall against exact nearest neighbors; trade off quality, latency, CPU, memory, and shard count; practice REST API and Java/Spring Data Elasticsearch integration.

## 1. Problem: Finding Nearest Vectors in Large Datasets

A knowledge platform generates an embedding for every document. When a user asks a question, the application generates a query embedding and finds the documents with the closest vectors. With a few thousand documents, sequential scanning may be acceptable. With millions or hundreds of millions of vectors, computing distances against every document per request can be too expensive.

Elasticsearch supports approximate k-nearest neighbors (ANN) on indexed dense_vector fields. The ANN approach typically uses an HNSW graph to explore a fraction of the vector space instead of computing exact distances across the entire dataset.

Two parameters you must understand clearly:

- **k:** the number of nearest neighbors the query wants returned.
- **num_candidates:** the number of candidates each shard considers during approximate search before results are merged.

The two parameters are related yet do not share the same meaning. k defines the desired output list size; num_candidates adjusts search width on each shard and directly impacts the ability to find the true nearest neighbors.

A real-world search system must also filter by tenant, status, language, access permissions, or document type. Placing filters in the wrong position can yield fewer than k results even when enough qualifying documents exist in the index. Setting num_candidates too high may increase recall while also raising latency and resource costs.

### Learning Objectives

After this lesson, learners can:

- Distinguish k, size, and num_candidates.
- Explain how ANN/HNSW finds candidates per shard.
- Choose an initial num_candidates and tune it on real data.
- Distinguish pre-filter and post-filter in kNN search.
- Explain why post-filter can return fewer than k results.
- Design vector filters for tenant, status, and metadata.
- Measure ANN Recall@k against exact nearest neighbors.
- Measure p50/p95/p99 latency, throughput, and resources.
- Recognize the effects of shard count, filter selectivity, and embedding models.
- Integrate kNN requests and results into Java/Spring Data Elasticsearch.

## 2. k, size, and num_candidates Solve Three Different Things

### 2.1. k: Number of Neighbors to Fetch

k defines how many nearest neighbors the vector search portion needs to find. For example, k = 10 means the system wants a list of at most 10 documents closest to the query vector among eligible documents.

If fewer than k documents satisfy the filter, actual results may be fewer than k.

### 2.2. size: Number of Search Hits Returned in the Response

size limits the number of hits in the Search API response. For a standalone vector query, set size equal to k or smaller than k so the response matches UI needs.

If size is smaller than k, the application only receives up to size hits. If size is larger than k, that does not automatically make kNN search for more vector neighbors beyond the requested k. In hybrid queries combining lexical queries and kNN, result fusion can complicate the relationship between size and k; test with the exact request structure.

### 2.3. num_candidates: ANN Search Width Per Shard

num_candidates is the number of nearest-neighbor candidates each shard evaluates during ANN. Elasticsearch then merges candidates from all shards and picks the final results up to k.

Example with 4 shards:

- k = 10: the application wants at most 10 final results.
- num_candidates = 100: each shard finds up to roughly 100 candidates to enter the merge step.
- Coordinator receives candidates from shards and selects the nearest list as requested.

num_candidates is a **per-shard** parameter, not a cluster-wide total candidate count. Therefore, increasing shard count can raise total candidates evaluated and merge cost, even when num_candidates stays unchanged.

num_candidates must be sufficiently larger than k; a common configuration sets num_candidates greater than k. Elasticsearch caps num_candidates at 10,000 per shard. Check the limits and defaults of your running cluster version.

### 2.4. Illustrative Example

~~~text
Query vector
    |
    v
+----------------------+  +----------------------+  +----------------------+
| Shard 1               |  | Shard 2               |  | Shard 3               |
| ANN search            |  | ANN search            |  | ANN search            |
| num_candidates = 100  |  | num_candidates = 100  |  | num_candidates = 100  |
|       |               |  |       |               |  |       |               |
| 100 candidates        |  | 100 candidates        |  | 100 candidates        |
+----------+-----------+  +----------+-----------+  +----------+-----------+
           \                       |                          /
            \                      |                         /
             +---------------------v------------------------+
             | Coordinator merges shard candidates          |
             | Select top k = 10                            |
             +---------------------+------------------------+
                                   |
                                   v
                         Up to 10 final hits
~~~

The diagram shows that num_candidates controls the volume of candidates examined on each shard, while k controls how many final vector results are selected.

### 2.5. Comparison Table

| Parameter | Scope | Meaning | Primary impact |
|---|---|---|---|
| k | Final vector results | Number of neighbors to fetch | List size and result selection work |
| size | Search response | Maximum hits returned | Payload and hits received by app |
| num_candidates | Per shard | ANN candidate search width | Recall, latency, and CPU |
| from | Search response | Hit offset | Not a suitable deep-pagination mechanism for ANN |
| search_after | Search response | Continue from sort values | Requires proper sort/pagination semantics; does not replace num_candidates |

## 3. ANN and HNSW: Why Does num_candidates Affect Recall?

### 3.1. Exact Nearest Neighbors

Exact search computes similarity/distance between the query vector and all vectors in the eligible document set, then sorts accurately to take the top k.

With N vectors of D dimensions each, base computation scales by N × D per query, aside from data access and sorting overhead. Exact search can work for small datasets or very tightly filtered candidate sets, yet struggles to scale when N is large.

### 3.2. Approximate Nearest Neighbors

ANN finds a candidate set likely to be close to the query vector without comparing against every vector accurately. Results are typically faster on large datasets yet may miss some true nearest neighbors.

Thus ANN has two aspects to measure:

- **Recall:** out of the true top k neighbors per exact search, how many does ANN find?
- **Latency:** how long does it take to produce ANN results?

### 3.3. HNSW Conceptually

HNSW (Hierarchical Navigable Small World) organizes vectors into a multi-layered graph. Search starts in a sparse layer, moves through nodes seemingly closer to the query vector, and continues exploring neighborhoods in lower layers.

~~~mermaid
flowchart TD
    Q["Query vector"] --> H["Upper graph layer: find nearby region"]
    H --> M["Middle layer: expand neighborhood"]
    M --> L["Lower layer: evaluate candidates"]
    L --> R["Select top k results"]
~~~

num_candidates controls candidate search width during this process. Increasing num_candidates gives the algorithm opportunities to explore more regions of the graph and recover more true nearest neighbors. In return, it performs more work.

### 3.4. num_candidates Is Not an Embedding Generation Parameter

The embedding model determines the vectors representing content. num_candidates only affects how Elasticsearch searches within already indexed vectors.

You cannot fix low-quality embeddings by raising num_candidates infinitely. If two unrelated documents have overly close vectors due to the model or preprocessing, ANN may accurately find the closest vectors yet the results remain semantically unhelpful.

Separate two types of quality:

- **ANN recall:** does ANN roughly find the closest vector neighbors compared to exact vector search?
- **Semantic relevance:** do the retrieved documents actually satisfy the user's need?

High ANN recall does not automatically prove high semantic relevance.

## 4. Mapping and Vector Data

To use kNN ANN, the dense_vector field must be configured with appropriate indexing.

### 4.1. dense_vector Mapping

Lab example using 3-dimensional vectors for readability:

~~~http
PUT /knowledge-vector-lab
{
  "settings": {
    "number_of_shards": 2,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "doc_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      },
      "language": {
        "type": "keyword"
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
~~~

Explanation:

- dims must match the dimension count of the embedding model.
- index true enables approximate kNN search on the vector field.
- similarity determines how vectors are compared.
- tenant_id, status, and language are metadata for filtering.

In production, dims is typically much larger, such as hundreds or thousands of dimensions depending on the model. Do not copy dims 3 from the lab into a real index.

### 4.2. Query Vectors Must Share the Same Embedding Space

Query vectors must be generated by the same embedding model/version and the same preprocessing pipeline as the document vectors in the index.

Do not mix:
- Vectors from two models with different dimensions.
- Vectors with identical dimensions trained in different embedding spaces.
- Normalized vectors with unnormalized vectors when similarity requires normalization.
- Vectors generated from different model versions without a migration strategy.

If upgrading the embedding model, store the model version and design re-embedding/reindexing. Matching dimensions does not mean two vectors can be compared semantically directly.

### 4.3. Choosing Similarity

Common similarity choices for dense_vector include cosine, dot_product, l2_norm, and max_inner_product; exact support depends on vector type and Elasticsearch version.

| Similarity | General meaning | Notes |
|---|---|---|
| cosine | Angle between two vectors | Independent of vector magnitude directly; zero vector is invalid |
| dot_product | Scalar product | Has normalization requirements depending on element type |
| l2_norm | Euclidean distance | Closer vectors have smaller distance |
| max_inner_product | Maximizes inner product | Score conversion depends on sign and magnitude |

Choose similarity matching the embedding model and how it was trained. Do not arbitrarily change similarity at query time relative to the mapping; they must be compatible.

## 5. Basic kNN Search Example

The lab data has mock vectors grouped along three directional clusters. The numbers serve only for technical illustration, not as real embedding model output.

### 5.1. Ingesting Data

~~~http
POST /knowledge-vector-lab/_bulk
{"index":{"_id":"doc-101"}}
{"doc_id":"doc-101","title":"Elasticsearch vector search basics","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.90,0.10,0.10]}
{"index":{"_id":"doc-102"}}
{"doc_id":"doc-102","title":"Approximate nearest neighbor search","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.82,0.18,0.12]}
{"index":{"_id":"doc-103"}}
{"doc_id":"doc-103","title":"Database indexing and storage","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.10,0.90,0.10]}
{"index":{"_id":"doc-104"}}
{"doc_id":"doc-104","title":"SQL query optimization","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.12,0.82,0.16]}
{"index":{"_id":"doc-105"}}
{"doc_id":"doc-105","title":"Neural network image embeddings","tenant_id":"tenant-b","status":"published","language":"en","embedding":[0.20,0.12,0.90]}
{"index":{"_id":"doc-106"}}
{"doc_id":"doc-106","title":"Draft vector search notes","tenant_id":"tenant-a","status":"draft","language":"en","embedding":[0.88,0.12,0.12]}
{"index":{"_id":"doc-107"}}
{"doc_id":"doc-107","title":"Tìm kiếm vector trong Elasticsearch","tenant_id":"tenant-a","status":"published","language":"vi","embedding":[0.86,0.14,0.11]}
{"index":{"_id":"doc-108"}}
{"doc_id":"doc-108","title":"Hybrid retrieval and ranking","tenant_id":"tenant-a","status":"published","language":"en","embedding":[0.78,0.20,0.15]}
~~~

Inspect the Bulk response, then refresh:

~~~http
POST /knowledge-vector-lab/_refresh
GET /knowledge-vector-lab/_count
~~~

Eight documents are expected if all Bulk items succeed.

### 5.2. Running kNN with k and num_candidates

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status",
    "language"
  ]
}
~~~

This is a top-level kNN search in the Search API:

- query_vector is the question's embedding.
- k requests up to three nearest neighbors.
- num_candidates sets candidate search width per shard.
- size limits the number of returned hits.
- _source returns only metadata needed by the application.

The lab set is tiny, so the request mainly verifies syntax and results. Do not use latency or recall on eight documents to pick production parameters.

### 5.3. Experimenting with Changing k

Keep query vector and num_candidates constant, and try:

- k = 1, size = 1.
- k = 3, size = 3.
- k = 5, size = 5.

Observe hit counts, payloads, and returned documents. When increasing k, the application receives more results; if num_candidates does not scale accordingly, the candidate pool may be too narrow to maintain good recall.

### 5.4. Experimenting with Changing num_candidates

Keep k = 3 and test num_candidates = 3, 5, 10, 20 if the dataset is large enough. For kNN requests, num_candidates must be at least equal to k.

On large datasets, measure:
- Do candidates change?
- Does Recall@3 relative to exact top 3 increase?
- How much does p50/p95/p99 latency increase?
- How do CPU and heap change?

There is no single optimal num_candidates for every index. Results depend on vector count, vector distribution, shard count, filter selectivity, hardware, and query workload.

## 6. Pre-Filter and Post-Filter: Filter Placement Changes Results

Filtering is one of the most important factors when deploying vector search. For example, the system must only return documents for tenant-a, or only published documents.

### 6.1. Pre-Filter Inside kNN

A filter declared inside knn is applied during vector search:

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10,
    "filter": {
      "bool": {
        "filter": [
          {
            "term": {
              "tenant_id": "tenant-a"
            }
          },
          {
            "term": {
              "status": "published"
            }
          }
        ]
      }
    }
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status"
  ]
}
~~~

This is a pre-filter:

- Tenant and status conditions are applied as part of vector search.
- ANN finds nearest neighbors within the eligible document set.
- If enough documents satisfy the filter, the goal is to return k results.
- If fewer than k eligible documents exist, the response may contain fewer than k hits.

Pre-filter fits mandatory constraints such as tenant isolation, access permissions, publication status, or content type.

### 6.2. Post-Filter After Nearest Neighbor Selection

Post-filter is applied after the nearest-neighbor selection step:

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  },
  "post_filter": {
    "term": {
      "tenant_id": "tenant-a"
    }
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status"
  ]
}
~~~

If the three global nearest neighbors include two tenant-a documents and one tenant-b document, post_filter drops the tenant-b document after vector search has already picked the top 3. Only two hits remain even though many other matching tenant-a documents exist in the index.

Post-filter fits when the product intentionally wants to filter an already selected list of nearest neighbors and accepts fewer hits. It does not fit when the filter is mandatory and the system needs to find k eligible documents.

### 6.3. Comparison

| Criterion | Pre-filter: knn.filter | Post-filter: post_filter |
|---|---|---|
| Application timing | During vector search | After selecting nearest neighbors |
| Search set | Documents satisfying filter | ANN searches on a broader set first |
| Can return fewer than k? | Yes, if insufficient eligible documents | Yes, due to filter dropping post-selection results |
| Use for mandatory tenant/ACL | Suitable | Should not replace pre-filter |
| Use for optional UI filters | Depends on semantics | Can fit if fewer results are acceptable |
| Latency impact | Filter selectivity may make ANN work harder | Can reduce ANN work, yet risks losing hits after filtering |

### 6.4. Why Can Pre-Filtering Take Longer?

Filters restrict the eligible document set. When a filter is very selective, ANN has to traverse the graph and check conditions to gather enough eligible candidates. Work can increase depending on vector distribution and selectivity.

Do not conclude that pre-filter is always faster than post-filter. It guarantees better semantics for mandatory conditions, while latency depends on workload. Measure across real selectivity levels.

### 6.5. Multi-Condition Filters

Pre-filters can combine bool filters:

~~~json
{
  "bool": {
    "filter": [
      {
        "term": {
          "tenant_id": "tenant-a"
        }
      },
      {
        "term": {
          "status": "published"
        }
      },
      {
        "term": {
          "language": "vi"
        }
      },
      {
        "range": {
          "published_at": {
            "gte": "2026-01-01"
          }
        }
      }
    ]
  }
}
~~~

Only use conditions with clear mappings and semantics. For complex ACLs, ensure every vector query path enforces the same server-side security policy.

## 7. Query DSL kNN and Search API Top-Level kNN

Elasticsearch provides kNN declarations in the top-level Search API and as a knn query in Query DSL. Choose a clear structure and check your exact cluster version.

### 7.1. Top-Level knn

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10,
    "filter": {
      "term": {
        "status": "published"
      }
    }
  }
}
~~~

This form is easy to read for a standalone vector search request.

### 7.2. knn Query Inside Query DSL

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "query": {
    "knn": {
      "field": "embedding",
      "query_vector": [0.85, 0.15, 0.10],
      "k": 3,
      "num_candidates": 10,
      "filter": {
        "term": {
          "status": "published"
        }
      }
    }
  }
}
~~~

This structure is useful when combining the kNN query within Query DSL. Check your cluster's API version and query-clause combination support before use.

### 7.3. Combining Lexical and Vector Retrieval

An application can combine:
- Lexical queries for exact terms, API names, product codes.
- Vector search for semantics and varying phrasing.
- Filters for tenant, status, and access permissions.

The Search API supports requests containing both query and top-level knn; how scores/hits merge needs separate design and evaluation. Do not arbitrarily add raw BM25 scores and vector similarity because they do not necessarily share a scale.

You can use reciprocal rank fusion or a hybrid ranking strategy supported by your Elasticsearch version to combine ranks. When evaluating, hold the query set, filters, k, num_candidates, and fusion config fixed to isolate what caused any change.

## 8. Measuring Recall@k: How Many True Nearest Neighbors Does ANN Find?

You cannot tune num_candidates by intuition or by looking only at hit counts. You need an exact baseline to measure recall.

### 8.1. Definition of Recall@k for ANN

For each query:

- ExactTopK: the set of k nearest documents according to exact vector scoring over the same eligible documents.
- AnnTopK: the set of documents returned by ANN.

\[
Recall@k = \frac{|ExactTopK \cap AnnTopK|}{|ExactTopK|}
\]

If at least k eligible documents exist, the denominator is k. If filtering leaves fewer than k documents, the denominator is the actual count of eligible documents.

Example:
- Exact top 5: A, B, C, D, E.
- ANN top 5: A, B, D, F, G.
- Intersection: A, B, D.
- Recall@5 = 3/5 = 0.6.

Recall@k measures how close ANN is to exact vector ranking. It does not directly measure whether the retrieved documents are useful to the user.

### 8.2. Exact Baseline Using script_score

For small datasets or tightly filtered sets, you can compute exact similarity using script_score. Example with cosine similarity:

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "tenant_id": "tenant-a"
              }
            },
            {
              "term": {
                "status": "published"
              }
            }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.85, 0.15, 0.10]
        }
      }
    }
  },
  "_source": [
    "doc_id",
    "title",
    "tenant_id",
    "status"
  ]
}
~~~

Script score computes similarity over documents matching the query filter and sorts accurately by score. This baseline can be expensive because it evaluates vectors for every matching document. Do not use it indiscriminately across an entire large production corpus.

Ensure exact and ANN use:
- The same query vector.
- The same embedding field/model.
- The same similarity metric.
- The same tenant/status/language filters.
- The same document set and missing-vector handling rules.

If exact uses a different filter set than ANN, the recall comparison is invalid.

### 8.3. Labeled Test Query Set

Build a representative query set:
- Popular and long-tail queries.
- Short queries and long questions.
- Language groups.
- Multiple tenants or data segments.
- Low, medium, and high filter selectivity.
- Query vectors near cluster boundaries.
- Queries with fewer than k eligible documents.

Store query vectors/model version, filters, exact top-k, and ANN top-k to reproduce measurements.

### 8.4. ANN Recall Differs From Semantic Relevance

There are two separate evaluation layers:

| Evaluation layer | Question | Method |
|---|---|---|
| ANN recall | Does ANN find the closest vectors compared to exact? | Recall@k against exact top-k |
| Semantic relevance | Do retrieved documents answer the user's question? | Qrels/human judgments, NDCG, MRR, task success |

Increasing num_candidates generally improves the ANN recall layer, yet does not necessarily improve semantic relevance if the embedding model or data is unsuitable.

## 9. Trading Off num_candidates Against Latency and Resources

### 9.1. General Trend

When increasing num_candidates:
- ANN gets more opportunities to find true nearest neighbors.
- Recall@k usually increases or stays flat, with diminishing returns.
- CPU and processing time typically increase.
- Candidate merge and memory pressure can rise.
- Tail latency can spike more noticeably under high query concurrency.

This is a general trend, not a guarantee that every increase in num_candidates raises recall. HNSW and data distributions can cause non-linear changes.

### 9.2. Illustrative Benchmark Table

The table below is mock data to illustrate reading results, not an Elasticsearch benchmark:

| k | num_candidates | Recall@10 | p95 latency |
|---:|---:|---:|---:|
| 10 | 50 | 0.91 | 18 ms |
| 10 | 100 | 0.95 | 23 ms |
| 10 | 200 | 0.97 | 31 ms |
| 10 | 400 | 0.98 | 49 ms |
| 10 | 800 | 0.985 | 78 ms |

In this example, raising from 50 to 100 improves recall by 0.04 at a p95 cost of +5 ms. Raising from 400 to 800 improves recall by only 0.005 while p95 rises by 29 ms. The engineering team can pick a balance point based on SLOs and business value.

### 9.3. Do Not Choose Based Only on Average Latency

Average latency can hide tail latency. Measure:
- p50: typical request experience.
- p95: slowest 5% of requests.
- p99: tail latency.
- Throughput at target concurrency.
- CPU, heap, GC, and memory.
- Queueing and timeout errors.

A configuration with good p50 yet p99 exceeding the SLO under higher traffic is not a good production configuration.

### 9.4. Choosing num_candidates by SLO

Practical workflow:
1. Choose k per the number of results required by UI or downstream.
2. Set initial num_candidates higher than k, e.g., 5–10x k as a starting point for benchmarking, not a fixed rule.
3. Run a representative query set and measure recall/latency.
4. Step up num_candidates incrementally.
5. Stop when recall reaches business thresholds or cost increases outweigh gains.
6. Repeat across filter selectivities, shard counts, and concurrency levels.
7. Check for regressions after changing mappings, embedding models, or shard topology.

## 10. Filter Selectivity and How It Changes the Problem

Selectivity represents the proportion of documents remaining after filtering.

Example index with 10 million documents:
- Filter tenant-a leaves 5 million: 50% selectivity.
- Filter language=vi leaves 1 million: 10% selectivity.
- Filter tenant-a + status=published + rare category leaves 20,000: 0.2% selectivity.

The more selective the filter, the fewer eligible vectors exist. Yet ANN must find the closest vectors within that specific eligible subset.

### 10.1. Testing Across Three Selectivity Levels

| Group | Filter | Eligible documents | What to measure |
|---|---|---:|---|
| Broad | status=published | 8,000,000 | Recall and latency on broad set |
| Medium | tenant_id=tenant-a | 1,000,000 | Filter and ANN cost |
| Selective | tenant + language + category | 15,000 | Ability to gather enough k results |

Figures are illustrative. Derive actual distributions from product data.

### 10.2. Pre-Filter Can Change Cost

With pre-filter, ANN must satisfy filter conditions during search. A selective filter may force the algorithm to explore further to find enough eligible candidates. Depending on selectivity and index structure, cost can vary substantially.

With post-filter, vector search searches a broader set and removes results afterward. This may be faster in some cases, yet risks returning fewer than k and fails requirements if the filter is mandatory ACL/tenant isolation.

### 10.3. When the Filtered Set Is Very Small, Consider Exact Search

If the filter leaves only a few hundred or a few thousand documents, exact script_score over the filtered set can be:
- Simpler in semantics.
- Exact nearest neighbors within that set.
- Potentially faster than ANN traversing a large graph and then applying filters.

This is not an absolute rule. Benchmark exact and ANN on the same dataset, filters, vectors, and SLOs before choosing.

## 11. How Does Shard Count Affect kNN?

num_candidates applies per shard. When an index has multiple shards:
- Each shard executes its own ANN search.
- Each shard generates a candidate list per num_candidates.
- The coordinator merges candidates from all shards and picks the final results.
- Total candidates to process and merge can grow with shard count.

Examples:
- 2 shards × 100 candidates: up to roughly 200 candidates before the merge step.
- 8 shards × 100 candidates: up to roughly 800 candidates before the merge step.

This is a conceptual calculation; actual candidate counts also depend on filters, data, and search mechanics.

Do not increase shard count just to “boost recall”. Shard topology also impacts indexing, memory, recovery, merges, routing, and many other query types.

### 11.1. Benchmarking the Same num_candidates Across Multiple Shards

For a fair comparison:
- Use the same corpus snapshot.
- Keep k, num_candidates, query vectors, and filters identical.
- Vary shard count in a controlled way.
- Measure recall, p95/p99 latency, CPU, heap, and throughput.
- Inspect vector distribution across shards.

If reindexing to a different shard count, ensure documents and vectors are neither missing nor version-mismatched.

### 11.2. Data Skew

If data is unevenly distributed across shards or tenants concentrate on a few shards, latency can be dominated by the slowest shard. Monitor shard-level behavior with appropriate profiling tools rather than looking only at total latency.

## 12. k and num_candidates in Product Scenarios

### 12.1. Semantic Search Displaying 10 Documents

- k = 10.
- size = 10.
- Start num_candidates higher than k, then benchmark.
- Pre-filter tenant/status inside knn.filter.
- Measure Recall@10 and p95 latency.

### 12.2. RAG Fetching 50 Chunks as Context

- k = 50 if downstream needs up to 50 chunks.
- num_candidates must be large enough so ANN does not miss many useful neighbors.
- Reranking after retrieval may be needed.
- Do not blindly put all 50 chunks into the prompt; apply deduplication, context budget, and relevance thresholds.
- Measure recall at the retrieval stage and answer quality at the end-to-end stage.

### 12.3. Per-Tenant Search with Highly Selective Filters

- Mandatory pre-filter for tenant and ACL.
- Benchmark across selectivity bands.
- Compare ANN against exact search if tenant sets are small.
- Never use post_filter as a substitute for access permissions.

### 12.4. Hybrid Search

- Choose k and num_candidates for the vector branch.
- Place lexical queries and filters with correct semantics.
- Combine rankings using a controlled method.
- Evaluate lexical-only, vector-only, and hybrid on the same qrels.
- Measure relevance, recall, and total latency.

## 13. Exact Search vs. ANN: When to Use Each?

| Criterion | Exact vector search | ANN kNN |
|---|---|---|
| Neighbor accuracy | Exact per chosen metric on evaluated set | Approximate |
| Cost | Scales with number of vectors to compare | Typically scales better on large corpora |
| Latency | Can be high on large sets | Usually lower when well-tuned |
| Very selective filters | Can be suitable | Needs pre-filter benchmarking |
| Recall ground truth | Used as baseline | Compared against exact |
| Key configs | Script/metric and filter set | k, num_candidates, mapping/index options |

Exact script_score is useful for:
- Small datasets.
- Tightly filtered candidate sets.
- Offline evaluation and ground-truth generation.
- Debugging specific queries.

ANN fits:
- Large corpora.
- Interactive search requiring low latency.
- Workloads that tolerate approximation within a measured recall threshold.

Do not run exact script_score across an entire large corpus on every request just because it is simple to understand; the cost may fail production SLOs.

## 14. Lab: Measuring the Impact of k, num_candidates, and Filters

**Environment:** Development/staging Elasticsearch supporting dense_vector ANN. The lab uses a small index to test requests/responses. For meaningful recall and latency measurements, repeat on a sufficiently large corpus and representative workload.

### Step 1 — Create the Mapping

Run the mapping from section 4.1 for the knowledge-vector-lab index.

### Step 2 — Ingest Data

Run the bulk request from section 5.1. Check the Bulk response for zero item errors, refresh the index, and confirm document count.

### Step 3 — Run the ANN Baseline

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  }
}
~~~

Record the list of doc_ids, scores, latency, and request parameters.

### Step 4 — Run ANN with Larger num_candidates

Try 20, 50, or values appropriate for API limits and dataset size. Keep k and query vector unchanged. Compare result sets and latency.

### Step 5 — Add a Pre-Filter

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10,
    "filter": {
      "bool": {
        "filter": [
          {
            "term": {
              "tenant_id": "tenant-a"
            }
          },
          {
            "term": {
              "status": "published"
            }
          }
        ]
      }
    }
  }
}
~~~

Verify every hit belongs to tenant-a and is published. If fewer than three matching documents exist, results may be fewer than three.

### Step 6 — Compare Post-Filter

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [0.85, 0.15, 0.10],
    "k": 3,
    "num_candidates": 10
  },
  "post_filter": {
    "term": {
      "tenant_id": "tenant-a"
    }
  }
}
~~~

Compare hit counts with pre-filter. Post-filter can drop some global nearest neighbors after ANN has already picked the top k. This is an exercise to observe semantics, not how to enforce security filters in production.

### Step 7 — Create an Exact Baseline

~~~http
POST /knowledge-vector-lab/_search
{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "tenant_id": "tenant-a"
              }
            },
            {
              "term": {
                "status": "published"
              }
            }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.85, 0.15, 0.10]
        }
      }
    }
  }
}
~~~

Save the exact top 3. Compare with ANN pre-filter using the exact same two filter conditions and query vector. Compute Recall@3 based on document ID sets.

### Step 8 — Compute Recall@k

For each query:
1. Take exact top k IDs.
2. Take ANN top k IDs.
3. Count IDs appearing in both sets.
4. Divide by the requested exact neighbor count.
5. Aggregate across queries and filter groups.

Do not compare absolute scores between exact script_score and ANN if their score return offsets/transforms differ. Compare document IDs and neighbor order under the same metric.

### Step 9 — Build a Benchmark Table

Record results for each configuration:

| Query group | k | num_candidates | Recall@k | p50 | p95 | p99 |
|---|---:|---:|---:|---:|---:|---:|
| Broad filter | 10 | 100 | ... | ... | ... | ... |
| Broad filter | 10 | 200 | ... | ... | ... | ... |
| Tenant filter | 10 | 100 | ... | ... | ... | ... |
| Selective filter | 10 | 200 | ... | ... | ... | ... |

Ellipsis cells are filled with actual measurements. Do not copy illustrative benchmark numbers from this lesson as cluster results.

### Step 10 — Clean Up Lab Index

~~~http
DELETE /knowledge-vector-lab
~~~

Only delete test indexes you created in a development environment after confirming no data needs to be kept.

## 15. Systematic Production Tuning

### 15.1. Define SLOs First

For example, a product team sets:
- Minimum Recall@10 per query group.
- p95 latency within search SLO.
- Clear cap on p99 latency.
- CPU/heap not impacting indexing and other workloads.
- Tenant/ACL filters always enforced.

Specific thresholds depend on the product; do not use one universal threshold for all systems.

### 15.2. Experiment Matrix

Vary one factor at a time in a controlled manner:

| Experiment | Vary | Hold fixed |
|---|---|---|
| A | num_candidates | k, query set, filters, shards |
| B | k | num_candidates, query set, filters, shards |
| C | filter selectivity | k, num_candidates, query vectors |
| D | shard count | corpus, k, num_candidates, filters |
| E | concurrency | query mix, index, configuration |
| F | embedding version | Query set and evaluation protocol; build a matching new baseline |

For embedding version changes, exact neighbor ground truth also changes with the new vector space. Do not compare ANN recall of a new model against an exact baseline from an old model.

### 15.3. Stepping Up num_candidates

You can start with steps such as:
- 50
- 100
- 200
- 400
- 800

This is only an illustrative test range. Choose steps appropriate for k, corpus, shard count, and cluster limits. Do not exceed API limits or set num_candidates overly high without measuring cost.

### 15.4. Choosing the Balance Point

Plot or tabulate Recall@k against p95 latency. Choose a configuration on the Pareto frontier:
- No other configuration has both higher recall and lower latency.
- Meets the product's recall threshold.
- Meets p95/p99 SLOs.
- Stays within CPU/heap budget at target concurrency.

If increasing num_candidates barely improves recall while p95 spikes sharply, consider keeping a lower setting or improving embeddings/indexes/filters first.

### 15.5. Testing Under Concurrent Workload

Single-query benchmarks do not reflect production. Run workloads with:
- Diverse query vectors.
- Multiple filter selectivities.
- Concurrency near peak.
- Concurrent indexing/refresh if production has them.
- Different tenant and language groups.
- Sufficient duration to observe tail latency and resource pressure.

## 16. Other Factors Affecting Recall and Latency

### 16.1. Embedding Quality

If the model fails to represent semantic relationships properly, exact nearest neighbors can still be irrelevant. Evaluate models with qrels/task metrics, not just ANN recall.

### 16.2. Vector Dimensions

Higher-dimensional vectors typically consume more memory and compute. Changing models or dimensions can affect latency, index size, and recall. Comparing models requires the same query set, protocol, and corresponding exact baseline.

### 16.3. HNSW Index Options

Index-time HNSW configurations such as m and ef_construction affect the built graph:
- m relates to node link counts in the graph.
- ef_construction affects search scope during graph construction.

These are index-time decisions, unlike search-time num_candidates. Tuning index options generally requires reindexing/rebuilding graphs and separate benchmarking. Do not adjust m, ef_construction, and num_candidates simultaneously if the goal is to isolate what caused recall changes.

### 16.4. Quantization

Vector storage/quantization types can reduce memory and improve throughput, yet may impact approximation quality. When using quantized vectors, evaluate recall on the actual setup and check whether oversampling/reranking is needed per version capabilities.

### 16.5. Refresh and Index Updates

HNSW graphs update according to indexing/segment lifecycle operations. High ingest workloads, refreshes/merges, and segment counts can impact performance. Benchmark on an index in a production-like state, not just a freshly bulk-loaded index.

### 16.6. Shard Skew and Routing

Uneven document distribution can turn one shard into a bottleneck. Routing by tenant can narrow search scope in some designs, yet also causes shard skew if one tenant is disproportionately large. Evaluate both recall and load distribution.

## 17. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| ANN misses nearest neighbors | num_candidates too low | Step up and measure Recall@k |
| Increasing num_candidates leaves recall nearly flat | Embedding/model, graph, or query set is the bottleneck | Check exact ranking, model, and index options |
| Latency spikes sharply with large num_candidates | Each shard processes more candidates | Pick a balance point per recall/SLO |
| Fewer than k hits after filtering | Using post_filter or insufficient eligible documents | Use pre-filter when k qualifying results are required |
| Results contain documents from other tenants | Security filter placed after vector retrieval or missing | Place ACL/tenant in server-side knn.filter |
| num_candidates smaller than k | Insufficient candidate budget | Set num_candidates at least equal to k |
| Adding shards increases latency | Each shard produces candidates and coordinator must merge | Evaluate shard topology and routing |
| Unstable recall measurements | Exact/ANN differ in vector, metric, filter, or corpus | Pin the evaluation protocol |
| High ANN recall yet users are unsatisfied | Nearest vector does not equal relevant | Evaluate semantic relevance and embedding model |
| script_score too slow | Exact scoring on large document sets | Use only for small/offline sets or baselines |
| Query vector dimension mismatch | Query/document models inconsistent | Check dims and model version |
| Cosine query error or anomalous data | Zero vector or invalid vector data | Validate vectors at ingest and query time |
| High filter selectivity slows queries | ANN must find eligible candidates in a narrow set | Benchmark pre-filter, exact search, and index design |
| Good p50 yet bad p99 | Concurrency, shard skew, or resource contention | Measure tail latency and concurrent load |
| Score comparison between exact and ANN is skewed | Different score transforms/offsets | Compare document IDs/ranks under the same metric |

## 18. Pre-Production Checklist

- [ ] dense_vector mapping has proper dims/index/similarity.
- [ ] Document and query vectors use the same model/version.
- [ ] Query vectors have exact dimensions and valid values.
- [ ] k reflects the number of results needed downstream.
- [ ] size is set appropriately for the response.
- [ ] num_candidates is greater than or equal to k and within limits.
- [ ] num_candidates tuned on real corpus/workload.
- [ ] Mandatory tenant/ACL/status filters placed in pre-filter.
- [ ] Post-filter used only when fewer than k results is acceptable.
- [ ] Exact baseline exists for the evaluation set.
- [ ] Recall@k measured across multiple query groups and filter selectivities.
- [ ] p50/p95/p99 latency measured at target concurrency.
- [ ] CPU, heap, memory, and shard distribution monitored.
- [ ] Shard count and routing do not cause severe skew.
- [ ] Re-embedding plan ready for embedding model upgrades.
- [ ] Semantic relevance evaluated separately from ANN recall.
- [ ] Regression benchmarks run after index or model changes.

## 19. Self-Check Questions

1. How do k and num_candidates differ in purpose?
2. Is num_candidates applied per shard or cluster-wide?
3. Why must num_candidates be sufficiently larger than k?
4. How does size differ from k?
5. Conceptually, how does HNSW solve nearest-neighbor search?
6. How does increasing num_candidates usually affect recall and latency?
7. Why cannot increasing num_candidates fix a poor embedding model?
8. At what point is a pre-filter in knn.filter applied?
9. How can post_filter cause a response to have fewer than k results?
10. Why should post_filter not replace tenant/ACL filters?
11. How does filter selectivity affect ANN search?
12. When can exact script_score make more sense than ANN?
13. Against which set is ANN Recall@k calculated?
14. Why does ANN recall differ from semantic relevance?
15. Why must the exact baseline and ANN use the same vectors, metric, and filters?
16. Why can shard count increase candidate merge work?
17. How do m and ef_construction differ from num_candidates?
18. Why measure p95/p99 and concurrency instead of only p50?
19. When changing embedding models, why must a new exact baseline be created?
20. How do you choose a balance point between recall, latency, and resource cost?

### Scenario Exercise

A RAG system has 30 million chunks, 12 shards, multiple tenants, and two languages. The API needs 20 chunks per question. The engineering team is considering num_candidates values of 100, 200, 400, and 800. One tenant holds 40% of the data, while many tenants hold under 0.1%. The p95 SLO is 100 ms.

Create a plan to:
1. Choose k and size for the retrieval stage.
2. Design pre-filters for tenant, status, and language.
3. Build a representative query set by tenant size, locale, and intent.
4. Build exact top-k baselines per query/filter.
5. Measure Recall@20 across num_candidates levels.
6. Measure p50/p95/p99 and throughput at target concurrency.
7. Analyze the impact of 12 shards and data distribution.
8. Compare ANN with exact search for very small tenants.
9. Choose configurations meeting the recall threshold and p95 SLO.
10. Design regression benchmarks when changing embedding models or HNSW index options.

Explain why a single num_candidates may not be optimal for every filter selectivity, and why tenant filters must never be dropped to improve latency.

## 20. References

- [kNN search](https://www.elastic.co/docs/solutions/search/vector/knn) — approximate nearest neighbor vector search and kNN parameters.
- [kNN query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-knn-query) — Query DSL for kNN, k, num_candidates, and filters.
- [Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector) — dense_vector mapping, dimensions, similarity, and indexing options.
- [Filtered kNN search](https://www.elastic.co/docs/solutions/search/vector/knn#_filtering_approximate_k_nearest_neighbor_search) — pre-filter in vector search.
- [Script score query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-script-score-query) — exact vector scoring and similarity functions.
- [Hybrid search](https://www.elastic.co/docs/solutions/search/hybrid-search) — combining lexical and semantic retrieval.

**Completion criteria:** Learners accurately distinguish k, size, and num_candidates; explain ANN/HNSW and the per-shard effect of num_candidates; apply pre-filters for mandatory conditions and recognize post-filter risks; build exact baselines and calculate Recall@k; benchmark recall alongside p50/p95/p99 latency across filter selectivities/shard topologies; and select SLO-compliant configurations while integrating kNN requests into Java/Spring Data Elasticsearch.
