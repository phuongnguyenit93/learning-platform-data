# Approximate kNN Search with HNSW and Exact Search

## 1. From Embeddings to Vector Search

A semantic search system typically converts content into a floating-point vector called an **embedding**. An embedding model transforms text, images, or other data into a sequence of numbers such that semantically close content tends to have close vectors under a chosen metric.

For example, a catalog system might store:

- Product content: “Wireless noise cancelling headphones”.
- Embedding: a vector with hundreds or thousands of dimensions.
- Metadata: product_id, category, brand, tenant_id, status.
- Model version and preprocessing information.

When a user asks “headphones for airplane travel”, the application generates a query embedding from the question using **the same model and the same preprocessing pipeline** as the indexed data. Elasticsearch compares the query vector against document vectors to find the nearest documents.

This lesson focuses on two ways to perform k-nearest neighbors (kNN):

- **Approximate kNN:** searches approximately using the HNSW index structure. The system explores a candidate subset smaller than the entire corpus to reduce latency, at the trade-off of potentially missing some of the best neighbors.
- **Exact kNN:** computes similarity against every document in the candidate set after filtering. Results are exact under the chosen metric, yet cost grows with the number of vectors to scan.

Elasticsearch stores vectors using the dense_vector field type. When indexing is enabled, Elasticsearch can build HNSW to serve approximate kNN. When an approximate structure is unnecessary, you can store vectors unindexed and use dense_vector query or script_score for exact search.

This lesson belongs to the **Vector and Semantic Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The content connects embeddings, dense_vector mappings, HNSW, similarity metrics, shards/segments, Query DSL, filtering, quantization, recall evaluation, and Java/Spring Data Elasticsearch integration.

After this lesson, you can:

1. Explain kNN, embeddings, similarity, and vector distance.
2. Distinguish approximate kNN from exact brute-force search.
3. Create dense_vector fields and keep dimensions/model contracts consistent.
4. Describe the HNSW graph and the roles of m and ef_construction.
5. Tune k and num_candidates to balance recall against latency.
6. Choose cosine, dot_product, l2_norm, or max_inner_product matching the embeddings.
7. Place filters inside kNN to pre-filter results.
8. Use dense_vector query or script_score for exact search.
9. Evaluate recall@k using exact search as ground truth.
10. Understand quantization, oversampling, and rescoring.
11. Read the impact of shards, segments, page cache, and indexing workloads.
12. Integrate vector search into Java/Spring Data Elasticsearch.

**Core principle:** approximate search optimizes speed on large corpora; exact search scans the entire filtered set and serves well as an evaluation baseline or for small-set search. Choose a consistent metric and model, measure recall/latency on real data, and only then tune HNSW.

## 2. kNN and Essential Concepts

### 2.1. Vectors and Embeddings

A vector is a sequence of numbers representing an object in a multi-dimensional space:

~~~json
{
  "embedding": [0.91, 0.12, -0.08, 0.44]
}
~~~

The example above has 4 dimensions for illustration. Real embeddings can have hundreds or thousands of dimensions depending on the model.

An embedding model learns how to map content into vector space. If the model is trained to represent semantics, similar contents tend to lie close together under the corresponding metric.

Do not interpret individual dimensions as named attributes. Most embeddings are distributed representations; meaning lies in the overall vector and how the model was trained.

### 2.2. k-Nearest Neighbors

Given a query vector q, kNN finds the k documents with vectors closest to q:

~~~text
query vector q
      |
      v
compare against document vectors
      |
      v
rank by similarity / distance
      |
      v
return k nearest documents
~~~

k is the desired number of neighbors. If k = 10, the goal is to return the 10 best-matching documents in the search set according to the chosen metric.

kNN only evaluates vector proximity. It does not inherently understand access permissions, tenants, product statuses, or business rules. Those conditions must be combined using filters.

### 2.3. Similarity and Distance

There are two ways to express the same goal:

- Higher similarity means vectors are more alike.
- Lower distance means vectors are closer together.

Elasticsearch converts metric results into positive _scores, where a higher score means the document ranks higher. Do not compare numerical scores across different metrics or models without normalizing semantics.

### 2.4. Approximate Does Not Mean Random

Approximate kNN uses a data structure to avoid scanning all vectors. The algorithm finds a candidate set likely to contain the best neighbors, then ranks those candidates.

Results are usually very close to exact results when well-configured, though there is no guarantee of always returning the global exact top k neighbors. The degree to which true neighbors are found is called **recall**.

### 2.5. Exact Search

Exact search computes similarity between the query vector and every document containing a vector in the candidate set. If a query filters category=audio, the system may only need to compute over matching audio documents.

Exact search can serve as:

- A baseline to measure approximate kNN quality.
- Search on small sets or heavily filtered sets.
- Use cases requiring exact results per the metric.
- Verifying model behavior, metrics, and vector data.

On large corpora, scanning every vector for every request can consume substantial CPU and latency.

## 3. dense_vector Mapping and the Embedding Contract

### 3.1. Creating a dense_vector Field

Example mapping:

~~~http
PUT products-vector
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "tenant_id": {
        "type": "keyword"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 384,
        "similarity": "cosine"
      }
    }
  }
}
~~~

Key properties:

- type: dense_vector defines a vector-storing field.
- dims: number of vector dimensions. The query vector must have the exact dimension count.
- similarity: metric used when searching indexed vectors.
- index: enables/disables indexing for approximate kNN; current default is true.
- index_options: configures vector index type and HNSW/quantization parameters where supported.
- element_type: element representation type such as float, byte, bit, or bfloat16 depending on version and feature.

For labs, use small dimensions for readability. In production, dimensions must match the output of the embedding model.

### 3.2. Do Not Mix Embeddings From Different Models

A vector from model A cannot be treated as equivalent to a vector of the same dimensionality from model B. Two models can use the same dimensions while learning two distinct representation spaces.

Store metadata such as:

~~~json
{
  "embedding_model": "text-embedding-model-v3",
  "embedding_version": "2026-11",
  "embedding_dims": 384,
  "embedding_text_hash": "..."
}
~~~

When changing models, tokenizers, normalization, or embedding prompts, re-evaluate quality and plan re-embedding/reindexing. Do not mix vectors from two model versions in the same field just because dimensions match.

### 3.3. Use the Same Pipeline for Documents and Queries

The workflow must be consistent:

1. Select an embedding model.
2. Normalize content using the same rules.
3. Generate document embeddings at ingest time.
4. Store vectors along with metadata.
5. At search time, generate query embeddings using the same model and preprocessing.
6. Send vectors with matching dimensions to Elasticsearch.

If document embeddings are generated from title + description while query embeddings come only from title, quality may still be good if the model is designed for it, yet that is a product choice requiring evaluation. What matters is that query and document representations belong to compatible vector spaces.

### 3.4. Dense Vector Is Single-Valued

One dense_vector field stores one vector per document. Do not use a dense_vector field as an array of independent vectors. If one document requires multiple embeddings, design multiple fields or a nested model compatible with your version and API.

Dense vectors do not support standard aggregations or sorting like keyword/numeric fields. Store additional scalar metadata for filtering, grouping, or business sorting.

### 3.5. index true and index false

| Mapping | Purpose | Search |
|---|---|---|
| index: true | Builds structures for approximate kNN | knn option/query |
| index: false | Stores vectors for exact scoring | dense_vector query or script_score |
| index_options.type: flat | Brute-force vector index in supported configurations | Exact/flat retrieval per version capability |

If you only need exact scoring, disabling indexing can reduce HNSW build cost and speed up ingest. If approximate kNN at scale is needed, enable indexing to build the search structure.

### 3.6. Zero Vectors and Dimensions

With cosine similarity, a zero-magnitude vector is invalid because cosine is undefined. The query vector must also have exact dimensions and obey metric constraints.

Validate at the application layer:

- No NaN or Infinity.
- Element count equals dimensions.
- Not a zero vector when using cosine.
- Query vector generated by the right model.
- If using dot_product with float, document and query vectors must be normalized to unit length.

## 4. Choosing a Similarity Metric

Elasticsearch supports primary metrics for dense_vector: cosine, dot_product, l2_norm, and max_inner_product. The metric must match how the embedding model was trained and normalized.

### 4.1. Cosine Similarity

Cosine measures the angle between two vectors, depending less on vector magnitude:

\[
\operatorname{cosine}(q,v)=
\frac{q \cdot v}{\|q\|\|v\|}
\]

Cosine values lie in [-1, 1] for non-zero vectors. Cosine generally suits semantic embeddings where vector direction matters more than magnitude.

Example mapping:

~~~json
{
  "embedding": {
    "type": "dense_vector",
    "dims": 384,
    "similarity": "cosine"
  }
}
~~~

With cosine, Elasticsearch normalizes vectors upon indexing so it can compute internally more efficiently. Document _score is transformed using the formula:

\[
\_score = \frac{1+\operatorname{cosine}(q,v)}{2}
\]

The score is therefore not raw cosine. Ranking order still increases monotonically with cosine similarity.

Cosine does not accept zero vectors.

### 4.2. Dot Product

Dot product is the sum of products of corresponding dimensions:

\[
q \cdot v = \sum_i q_i v_i
\]

With element_type float, Elasticsearch requires both document vectors and query vectors to be unit length when using dot_product. In this case, dot product is equivalent to cosine and is computed efficiently.

Mapping:

~~~json
{
  "embedding": {
    "type": "dense_vector",
    "dims": 384,
    "similarity": "dot_product"
  }
}
~~~

Do not use dot_product for unnormalized float vectors if the model does not guarantee unit length. If magnitude carries meaning and you do not want to normalize, consider max_inner_product.

### 4.3. L2 Norm

L2 norm is Euclidean distance:

\[
d(q,v)=\sqrt{\sum_i(q_i-v_i)^2}
\]

The closer the vectors, the smaller the distance. Elasticsearch converts distance into score:

\[
\_score = \frac{1}{1+d(q,v)^2}
\]

Mapping:

~~~json
{
  "embedding": {
    "type": "dense_vector",
    "dims": 384,
    "similarity": "l2_norm"
  }
}
~~~

L2 typically fits when the model and embedding training were evaluated using Euclidean distance. Do not switch cosine to L2 simply because both vectors are float arrays.

### 4.4. Max Inner Product

Max inner product uses inner product without requiring float vectors to be normalized. Vector magnitude can significantly influence ranking.

Elasticsearch converts results into positive scores:

- If inner product is non-negative, score equals inner product + 1.
- If inner product is negative, score is transformed to avoid negative scores.

This metric fits when magnitude is a meaningful part of the model representation. Follow the embedding model's exact guidelines.

### 4.5. Metric Selection Table

| Metric | Primary condition | When appropriate |
|---|---|---|
| cosine | Non-zero vectors; Elasticsearch normalizes for indexed cosine | Common semantic embeddings |
| dot_product | Float vectors must be unit length | Models producing normalized embeddings |
| l2_norm | Compares Euclidean distance | Models trained/evaluated with L2 |
| max_inner_product | Magnitude affects ranking | Models using maximum inner product |

There is no single best metric for all embeddings. Use the metric specified by the model card or training method, then verify on a labeled query set.

## 5. HNSW: Structure for Approximate Search

### 5.1. What Is HNSW?

HNSW stands for Hierarchical Navigable Small World. It is a multi-layered graph structure used to find nearest neighbors efficiently in vector space.

Conceptually:

- Each vector is a node.
- Nodes are connected to a number of neighbors.
- Upper layers have fewer nodes and allow fast traversal across the space.
- Search starts at an entry point in an upper layer, moving to nodes that appear closer to the query.
- It then continues in lower layers with a finer search scope.
- The algorithm maintains a candidate set rather than comparing against every vector.

~~~mermaid
flowchart TD
    Q["Query vector"] --> E["Entry point in upper layer"]
    E --> H["Traverse through closer nodes"]
    H --> M["Descend to next layer"]
    M --> L["Explore candidates in lower layer"]
    L --> C["Keep best candidates"]
    C --> R["Return top k"]
~~~

The diagram only illustrates intuition. Actual HNSW uses graph traversal and priority queues with specific candidate selection rules.

### 5.2. Why Is HNSW Faster Than Brute Force?

Brute force computes similarity against all N vectors. With D dimensions, computation scales nearly O(N × D) per query, excluding fetch and other steps.

HNSW explores a portion of the graph to collect candidates. It avoids comparing against every vector, significantly reducing latency on large corpora.

HNSW trades a portion of accuracy for speed. If the search budget is too low, some true neighbors may remain unexplored.

### 5.3. Parameter m

m is the maximum number of neighbors each node can connect to in the graph per HNSW configuration.

- Larger m generally builds a denser graph.
- A denser graph can improve recall.
- Memory and indexing costs increase.
- Graph traversal may also incur extra work.

The current default value in dense_vector mapping is 16 for supported HNSW index types. Only change it after benchmarking on real datasets.

### 5.4. Parameter ef_construction

ef_construction controls how many candidates are considered when building the neighbor list for a new node.

- Larger values generally produce higher-quality graphs.
- Indexing is slower and incurs extra graph-building work.
- Better graph quality can help query-time recall.
- This is an index-build parameter, not a query budget.

The current default value is 100 in dense_vector mapping for supported HNSW index types.

### 5.5. num_candidates Is a Key Query-Time Parameter

In Elasticsearch, num_candidates is the candidate budget for approximate HNSW search. It is the primary knob balancing latency and recall at search time.

- num_candidates must be greater than or equal to k.
- Maximum supported value is 10,000.
- Increasing num_candidates lets search explore more candidates, potentially increasing recall.
- In return, latency and processing work increase.

Elasticsearch searches the graph per segment, keeps top k at each shard, and merges shard results to produce the global top k. Thus, many segments can increase candidate exploration.

Do not confuse num_candidates with ef_search in other HNSW libraries. In the Elasticsearch Search API, num_candidates is the parameter used to control the candidate set.

### 5.6. Impact of Shards and Segments

Vector graphs are organized per segment on shards. A search may need to explore graphs across multiple segments and multiple shards.

Influencing factors:

- Number of primary shards.
- Number of segments per shard.
- Vector index size.
- Data distribution.
- Candidates per segment.
- Concurrent search and indexing load.
- Whether the page cache can hold the necessary vector data.

HNSW needs vector data/graphs to be served efficiently from the filesystem page cache. If vector data far exceeds the page cache, disk I/O can cause latency to spike sharply.

Do not increase shard count just to speed up vector search. More shards can increase fan-out, graph traversal, and merge work. Choose shard count based on index size, node resources, and overall workload.

### 5.7. HNSW and Indexing Cost

Building graphs is CPU-intensive and can slow down ingest compared to storing unindexed vectors.

During ingest:

- Use bulk indexing with reasonable batch sizes.
- Monitor indexing latency and merges.
- Avoid refreshing too frequently during mass ingestion.
- Monitor segment count.
- Ensure nodes have adequate RAM/page cache.
- Measure graph build times after changing m or ef_construction.

## 6. Approximate kNN via the Search API

### 6.1. Creating an HNSW Mapping

Example mapping with 3-dimensional vectors:

~~~http
PUT products-ann
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "similarity": "cosine",
        "index": true,
        "index_options": {
          "type": "hnsw",
          "m": 16,
          "ef_construction": 100
        }
      }
    }
  }
}
~~~

The HNSW type is declared explicitly to make the lab readable. In production, the default index type, quantization, and supported index_options depend on Elasticsearch version, element_type, and dimensions. Check actual mappings and version-specific documentation before relying on defaults.

### 6.2. Indexing Document Vectors

~~~http
POST products-ann/_bulk?refresh=true
Content-Type: application/x-ndjson

{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
~~~

These 3-dimensional vectors are mock data to illustrate metrics and APIs. They are not real natural language embeddings and do not represent model quality.

### 6.3. Querying via the Top-Level knn Option

~~~http
POST products-ann/_search
Content-Type: application/json

{
  "size": 3,
  "knn": {
    "field": "embedding",
    "query_vector": [1.0, 0.0, 0.0],
    "k": 3,
    "num_candidates": 6
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

Parameters:

- field: dense_vector field to search.
- query_vector: query embedding.
- k: desired number of nearest neighbors.
- num_candidates: number of candidates explored to select top k.
- size: number of final hits returned in the response.

With query vector [1, 0, 0] and cosine metric, p-001, p-002, and p-003 are designed to align closest to the query direction in the fixture. Approximate results remain approximate; the exact baseline later verifies the ordering.

### 6.4. Using the knn Query Inside bool

When combining vector queries with other queries/filters, you can use the knn query:

~~~http
POST products-ann/_search
Content-Type: application/json

{
  "size": 3,
  "query": {
    "knn": {
      "field": "embedding",
      "query_vector": [1.0, 0.0, 0.0],
      "k": 3,
      "num_candidates": 6
    }
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

A knn query can be placed inside a bool query to combine conditions. Pay attention to filter placement: a filter inside the knn clause has pre-filter semantics; a filter as a sibling of knn inside bool may be applied after vector retrieval.

### 6.5. Controlling the Candidate Budget

Example fetching 10 results with 100 candidates:

~~~json
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.1, 0.2, 0.3],
    "k": 10,
    "num_candidates": 100
  },
  "size": 10
}
~~~

When tuning:

1. Keep k and the corpus fixed.
2. Run a low num_candidates as a latency baseline.
3. Gradually increase num_candidates.
4. Compare recall@k against exact results.
5. Record p50/p95/p99 latency and CPU.
6. Choose the level meeting SLO and search quality.

Do not assume higher num_candidates is always better. Past a certain point, recall may improve minimally while latency grows significantly.

## 7. Filters in Approximate kNN: Pre-Filter and Post-Filter

### 7.1. Filter Inside the knn Clause

To search only audio products, place the filter inside knn:

~~~json
{
  "knn": {
    "field": "embedding",
    "query_vector": [1.0, 0.0, 0.0],
    "k": 3,
    "num_candidates": 6,
    "filter": {
      "term": {
        "category": "audio"
      }
    }
  },
  "size": 3
}
~~~

Elasticsearch finds nearest neighbors within the filtered document set and attempts to return k matching documents.

### 7.2. Sibling Filter May Run After kNN

Example:

~~~json
{
  "query": {
    "bool": {
      "must": {
        "knn": {
          "field": "embedding",
          "query_vector": [1.0, 0.0, 0.0],
          "k": 3,
          "num_candidates": 6
        }
      },
      "filter": {
        "term": {
          "category": "audio"
        }
      }
    }
  },
  "size": 3
}
~~~

In this form, knn retrieval does not know about the category filter beforehand. Elasticsearch fetches nearest candidates first, and then the bool filter removes non-audio documents. The response may contain fewer than k hits even if the index holds more similar audio documents.

### 7.3. Comparison

| Filter placement | Timing | Behavior |
|---|---|---|
| knn.filter | During kNN | Pre-filter; finds k neighbors in the filtered set |
| bool.filter sibling of knn query | After candidate retrieval | May return fewer than k |
| top-level post_filter | After search retrieval | May drop hits without making candidate retrieval search further |
| Exact query bool.filter | Before exact vector scoring | Scores only documents in the filtered set |

With selective filters, pre-filter is usually the right choice to ensure enough k results within the allowed set. However, filtered HNSW search sometimes has to explore more of the graph to find enough matching candidates, so latency may rise.

With very broad filters, post-filter can be a trade-off option if fewer hits are acceptable. Measure on real workloads.

### 7.4. Filters Do Not Replace Backend Authorization

Tenant, access permissions, status, and soft-delete must be enforced by a trusted backend. Do not let clients remove security filters or alter tenant_id arbitrarily.

For multi-tenant vector search, filters must sit at the right retrieval scope. If a tenant filter is only applied after taking top candidates, candidates from other tenants can occupy slots and reduce results for the current tenant; additionally, audit every access path so unauthorized data is never returned.

## 8. Exact kNN via dense_vector Query

### 8.1. How Does Exact Search Work?

Exact search computes similarity between the query vector and every document containing a vector in the selected set. If a query filter narrows the document set, only matching documents need scoring.

Exact search does not use an HNSW graph to skip vectors. Results are exact nearest neighbors under the metric and document set defined by the query.

### 8.2. Mapping for an Exact-Only Index

If approximate kNN is not needed, vector indexing can be disabled:

~~~http
PUT products-exact
Content-Type: application/json

{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 3,
        "index": false
      }
    }
  }
}
~~~

index=false avoids building an approximate vector index structure and can improve indexing speed when exact search is the sole objective.

### 8.3. Indexing the Same Vector Fixture

~~~http
POST products-exact/_bulk?refresh=true
Content-Type: application/x-ndjson

{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
~~~

### 8.4. Exact Search Using dense_vector Query

~~~http
POST products-exact/_search
Content-Type: application/json

{
  "size": 3,
  "query": {
    "bool": {
      "must": {
        "dense_vector": {
          "field": "embedding",
          "query_vector": [1.0, 0.0, 0.0],
          "similarity_function": "cosine"
        }
      },
      "filter": {
        "term": {
          "category": "audio"
        }
      }
    }
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

The dense_vector query scores all documents with vectors in the filtered query set. Because the fixture filters category=audio, sports documents do not participate in vector scoring.

Support and naming for the dense_vector query depend on the Elasticsearch version. If your running version does not support this query yet, use script_score with a filter as shown next.

### 8.5. Exact Search Using script_score

~~~http
POST products-exact/_search
Content-Type: application/json

{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "bool": {
          "filter": [
            {
              "term": {
                "category": "audio"
              }
            }
          ]
        }
      },
      "script": {
        "source": "cosineSimilarity(params.queryVector, 'embedding') + 1.0",
        "params": {
          "queryVector": [1.0, 0.0, 0.0]
        }
      }
    }
  },
  "_source": [
    "product_id",
    "title",
    "category"
  ]
}
~~~

script_score runs the script for documents selected by the inner query. The filter inside script_score.query limits how many documents undergo similarity calculation.

If using match_all, the script may have to run over the entire corpus, causing latency to rise rapidly. Do not use vector script_score on large sets without a sufficiently selective pre-filter.

### 8.6. dense_vector Query and script_score Can Differ in Numeric Scores

Both methods can rank documents in the same order when using the same metric, yet _score values do not necessarily match:

- dense_vector query uses Elasticsearch's built-in score transformation.
- script_score returns the value computed by the script, such as cosineSimilarity + 1.0.

Do not compare score thresholds from the two APIs without accounting for the transformation. If combining scores with lexical relevance, normalize or use an appropriate fusion strategy.

## 9. Approximate vs. Exact: Which to Choose?

| Criterion | Approximate kNN with HNSW | Exact kNN |
|---|---|---|
| Search method | Graph traversal and candidate retrieval | Computes similarity on every document in the filtered set |
| Accuracy | May miss true neighbors | Exact per metric/filtered set |
| Latency | Usually lower on large corpora | Increases with number of vectors scanned |
| Indexing | Builds graph, can consume CPU/memory | Can store vectors without indexing |
| Query tuning | k, num_candidates, and HNSW graph | Filter scope, script/query cost |
| Used for | Large-scale production retrieval | Small sets, filtered subsets, ground truth |
| Evaluation | Requires recall benchmark | Serves as baseline for recall |

### 9.1. When to Choose HNSW?

- Large corpus.
- Search requests have low latency SLOs.
- Each query needs top-k neighbors.
- Recall below 100% is acceptable in exchange for speed.
- Infrastructure has enough RAM/page cache for the vector graph.

### 9.2. When to Choose Exact?

- Small corpus or very narrow filters.
- Need a clean baseline to evaluate HNSW.
- Need exact results according to the metric.
- Batch analysis without interactive latency requirements.
- Want custom vector scoring via script_score.

### 9.3. Combining Both Approaches

An evaluation workflow typically uses exact search to build ground truth on a sample query set, then runs HNSW across various num_candidates values and compares:

- Recall@k.
- Latency p50/p95/p99.
- CPU.
- Memory/page cache.
- Index size.
- Ingest/merge cost.

In production, you can use HNSW for retrieval and then exact-rescore candidates or use quantized vector rescoring. However, exact rescoring only re-evaluates candidates already found; it does not recover neighbors missed completely during retrieval.

## 10. Measuring recall@k Against an Exact Baseline

### 10.1. What Is Recall@k?

Suppose exact search returns set E of k ground-truth documents, and approximate search returns set A of k documents. Recall@k:

\[
\operatorname{Recall@k} = \frac{|A \cap E|}{k}
\]

If k=10 and approximate returns 9 documents overlapping with the exact top 10, recall@10 = 0.9.

Recall measures the proportion of true neighbors found. It does not directly measure ranking order among the found neighbors; you can supplement with NDCG@k or other ranking metrics when needed.

### 10.2. Building a Ground-Truth Query Set

An evaluation set should contain:

- Query vectors representative of real inputs.
- Production-like filters and tenant scopes.
- Exact top-k for each query.
- Queries spanning multiple categories, lengths, and content types.
- Hard, popular, and rare queries.
- Recorded embedding model version.

The exact baseline must use the exact same vector model, similarity metric, filters, and data snapshot as the HNSW test.

### 10.3. Do Not Measure Just One Query

Recall depends on query distribution and filters. A num_candidates setting might work well for popular queries yet poorly for rare queries or selective filters.

Report:

- Mean recall@k.
- Recall percentiles or hard-query subsets.
- Percentage of queries meeting a recall threshold.
- p50/p95/p99 latency.
- Actual hit counts returned.
- CPU and memory.
- Load under concurrent queries.

### 10.4. Evaluation Example

| num_candidates | Illustrative Recall@10 | Illustrative p95 latency |
|---:|---:|---:|
| 20 | 0.88 | 18 ms |
| 50 | 0.94 | 25 ms |
| 100 | 0.97 | 39 ms |
| 200 | 0.985 | 62 ms |

These numbers merely illustrate trade-offs, not an Elasticsearch benchmark or a guarantee for a specific cluster.

Choose settings according to SLO. If increasing candidates from 100 to 200 barely improves recall while latency jumps steeply, 100 may be more suitable.

## 11. Quantization, Memory, and Rescoring

### 11.1. Why Is Quantization Needed?

Float32 vectors consume significant memory. As document count and dimensions grow, vector data plus HNSW graphs can put heavy pressure on RAM/page cache.

Quantization reduces representation precision to save memory:

- int8_hnsw: 8-bit scalar quantization.
- int4_hnsw: 4-bit scalar quantization.
- bbq_hnsw: binary quantization.
- flat/quantized flat types have different semantics from HNSW.

Higher compression typically saves more memory, though it can lower recall. The default type selected by Elasticsearch can vary by version, dimensions, and element_type. Inspect your cluster's mapping/index_options rather than relying on default assumptions.

### 11.2. Memory Reductions Are Estimates

Per current Elasticsearch documentation, scalar/binary quantization levels can reduce vector footprints approximately by:

| Type | Memory relative to original float | Trade-off |
|---|---:|---|
| int8 | Roughly 4x less | Minor accuracy loss |
| int4 | Roughly 8x less | Higher accuracy loss |
| BBQ | Roughly 32x less | Larger accuracy loss, usually requires rescoring |

These are estimates for the vector representation/index, not total cluster-wide heap. Graphs, metadata, segments, and other structures still require memory.

### 11.3. Oversampling and Rescoring

With quantized vectors, approximate search can retrieve more candidates than k. Elasticsearch then uses the original vectors to rescore a larger candidate set and select the final top k.

Flow:

~~~text
HNSW / quantized retrieval
          |
          v
retrieve more candidates than k
          |
          v
rescore using original vectors
          |
          v
select top k after rescoring
~~~

Example:

~~~json
{
  "knn": {
    "field": "embedding",
    "query_vector": [0.1, -0.2, 0.3],
    "k": 10,
    "num_candidates": 100,
    "rescore_vector": {
      "oversample": 2.0
    }
  },
  "size": 10
}
~~~

oversample=2.0 requests rescoring a set larger than top k using the original vectors. Suitable values depend on model, dimensions, quantization, and corpus; measure recall/latency.

rescore_vector is only meaningful for quantized dense_vector fields. For unquantized vectors, Elasticsearch already uses the original vectors for scoring and ignores this rescoring option.

### 11.4. Rescoring Cannot Find Unretrieved Candidates

If an exact nearest neighbor does not appear in the candidate set because HNSW skipped it, the rescoring step cannot materialize that document. Rescoring improves ordering within the retrieved candidate set; it does not replace recall tuning.

When recall is low, check num_candidates and graph quality first. If quantization causes recall loss, evaluate oversampling/rescoring.

## 12. Hybrid Search: Combining Lexical and Vector

Vector search does not always replace full-text search. For product codes, proper names, serial numbers, and exact terminology, lexical queries can be essential. For semantic intent or phrasing without matching keywords, vector retrieval can be helpful.

A system can combine:

- Lexical retrieval via BM25.
- Vector retrieval via kNN.
- Metadata filters.
- Score fusion or reranking.

The top-level knn option can be combined with query in the Search API per version semantics, or via an appropriate retriever/score fusion pipeline. Do not directly add BM25 scores and vector scores without verifying scales and ranking behavior.

A straightforward approach is Reciprocal Rank Fusion (RRF): combining ranks from multiple retrievers instead of adding raw scores. When using hybrid search, evaluate using relevance judgments and a representative query set.

## 13. Operating Vector Indexes

### 13.1. Page Cache and Memory

Approximate HNSW search requires efficient access to graph/vector data. Elasticsearch recommends that vector data fit in node page cache for good performance.

Monitor:

- Available RAM and page cache.
- JVM heap.
- Disk I/O and page faults.
- Search latency on cold/warm cache.
- Vector index size.
- Segment count and merge activity.

Do not assume all vector data lives inside JVM heap. Lucene vector structures and file-backed data rely heavily on the filesystem page cache.

### 13.2. Segment Merges

HNSW structures are tied to segments. When segments merge, vector structures can be rebuilt for the new segment. A high segment count can force search to traverse more graphs.

Operations must balance:

- Refresh interval.
- Ingest throughput.
- Merge throughput.
- Search latency.
- Segments per shard.

Do not run force merge frequently on actively written indexes. Force merge can be resource-intensive and is not a default tuning measure for all vector indexes.

### 13.3. Shard Sizing

Each shard holds a portion of the corpus and processes candidates locally. Too many shards increase fan-out; overly large shards can increase memory/segment pressure.

Choose shards based on:

- Number of vectors.
- Dimensions and vector type.
- Index size.
- Node count and RAM.
- Query concurrency.
- Ingest/merge workload.
- Tenant/routing patterns.

Measure recall and latency on a production-like topology. Single-shard results do not always extrapolate to multi-shard results.

### 13.4. Ingest and Refresh

HNSW graph construction adds vector indexing overhead. For batch ingest:

- Use the Bulk API.
- Set refresh interval appropriately for freshness needs.
- Limit concurrency according to CPU and memory.
- Monitor merge backlog.
- Avoid indexing the same embedding repeatedly if unnecessary.
- Store model version and document version to control re-embedding.

### 13.5. Reindexing When Changing Embedding Models

If changing models or dimensions, you usually need to create a new field/index or a new index with the proper mapping. A migration can consist of:

1. Creating a new versioned index.
2. Recomputing embeddings using the new model.
3. Bulk indexing vectors and metadata.
4. Evaluating recall/relevance.
5. Comparing latency/capacity.
6. Switching the alias once data is ready.
7. Retaining rollback capability per operational procedures.

Do not update part of the documents to a new embedding model while leaving the rest on the old model if they are compared together in one vector space.

## 14. REST Lab: Comparing HNSW and Exact Search

The lab uses a set of mock 3-dimensional vectors and two separate indexes. The goal is to understand the APIs and how to compare them, not to validate the quality of a language embedding model.

### 14.1. Preparation

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export ANN_INDEX="lab_vector_ann_004"
export EXACT_INDEX="lab_vector_exact_004"
~~~

Do not commit API keys or put secrets into URLs/logs. If an index with the same name already exists, choose another lab name; do not delete indexes whose ownership is unclear.

### 14.2. Create the HNSW Index

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$ANN_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "embedding": {
          "type": "dense_vector",
          "dims": 3,
          "similarity": "cosine",
          "index": true,
          "index_options": {
            "type": "hnsw",
            "m": 16,
            "ef_construction": 100
          }
        }
      }
    }
  }'
~~~

### 14.3. Create the Exact-Only Index

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$EXACT_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "title": { "type": "text" },
        "category": { "type": "keyword" },
        "embedding": {
          "type": "dense_vector",
          "dims": 3,
          "index": false
        }
      }
    }
  }'
~~~

The exact-only index does not build HNSW. The default similarity of unindexed float dense_vector is cosine in current versions; if your version supports dense_vector query with similarity_function, you can declare it explicitly in the request.

### 14.4. Index the Same Corpus Into the HNSW Index

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$ANN_INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
NDJSON
~~~

### 14.5. Index the Same Corpus Into the Exact-Only Index

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_bulk?refresh=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/x-ndjson" \
  --data-binary @- <<'NDJSON'
{"index":{"_id":"p-001"}}
{"product_id":"p-001","title":"Tai nghe chống ồn cao cấp","category":"audio","embedding":[0.99,0.10,0.00]}
{"index":{"_id":"p-002"}}
{"product_id":"p-002","title":"Tai nghe Bluetooth thể thao","category":"audio","embedding":[0.90,0.30,0.10]}
{"index":{"_id":"p-003"}}
{"product_id":"p-003","title":"Tai nghe không dây văn phòng","category":"audio","embedding":[0.80,0.60,0.00]}
{"index":{"_id":"p-004"}}
{"product_id":"p-004","title":"Loa Bluetooth mini","category":"audio","embedding":[0.00,1.00,0.00]}
{"index":{"_id":"p-005"}}
{"product_id":"p-005","title":"Giày chạy bộ","category":"sports","embedding":[-0.90,0.10,0.00]}
{"index":{"_id":"p-006"}}
{"product_id":"p-006","title":"Bình nước thể thao","category":"sports","embedding":[0.70,0.20,0.60]}
NDJSON
~~~

If both bulk responses have no errors, each index holds 6 documents with the same vector values.

### 14.6. Run Approximate HNSW

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$ANN_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "knn": {
      "field": "embedding",
      "query_vector": [1.0, 0.0, 0.0],
      "k": 3,
      "num_candidates": 6
    },
    "_source": ["product_id", "title", "category"]
  }'
~~~

Observe hits, _score, took, and sort order. For small corpora, Elasticsearch may use flat search below a certain segment threshold; this does not change approximate kNN API semantics, yet can cause small fixtures to return results matching exact search.

### 14.7. Run Exact Search via dense_vector Query

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "query": {
      "dense_vector": {
        "field": "embedding",
        "query_vector": [1.0, 0.0, 0.0],
        "similarity_function": "cosine"
      }
    },
    "_source": ["product_id", "title", "category"]
  }'
~~~

If the running Elasticsearch version does not yet support dense_vector query, use script_score in the next step. The exact query is expected to rank p-001, p-002, and p-003 first based on the fixture's cosine similarity.

### 14.8. Filtered Exact Search

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "query": {
      "bool": {
        "must": {
          "dense_vector": {
            "field": "embedding",
            "query_vector": [1.0, 0.0, 0.0],
            "similarity_function": "cosine"
          }
        },
        "filter": {
          "term": {
            "category": "audio"
          }
        }
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

Only audio documents are scored. p-001, p-002, and p-003 are expected at the top; p-005 and p-006 are outside the filter scope.

### 14.9. Exact Search Using script_score

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$EXACT_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "query": {
      "script_score": {
        "query": {
          "bool": {
            "filter": [
              { "term": { "category": "audio" } }
            ]
          }
        },
        "script": {
          "source": "cosineSimilarity(params.queryVector, '\''embedding'\'') + 1.0",
          "params": {
            "queryVector": [1.0, 0.0, 0.0]
          }
        }
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

Script score applies cosine similarity to audio documents. The script's score differs from the built-in transformation of dense_vector query; compare ranking order rather than requiring identical numeric scores.

### 14.10. Approximate with Pre-Filter

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$ANN_INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "size": 3,
    "knn": {
      "field": "embedding",
      "query_vector": [1.0, 0.0, 0.0],
      "k": 3,
      "num_candidates": 6,
      "filter": {
        "term": {
          "category": "audio"
        }
      }
    },
    "_source": ["product_id", "title"]
  }'
~~~

The filter is inside the knn clause. Elasticsearch finds neighbors within the audio set rather than taking top candidates from the entire index and filtering out sports afterward.

### 14.11. Experiment with Changing num_candidates

Re-run the ANN query with valid num_candidates values, such as 3, 4, and 6 in the fixture; for real corpora, use larger values scaled to corpus size and k. Record:

- Returned IDs.
- Recall@k against exact.
- took.
- p95/p99 across multiple runs.
- CPU and memory if metrics are available.

A six-document corpus is too small to demonstrate HNSW's advantages. Use larger datasets when running real benchmarks.

### 14.12. Clean Up Lab Indexes

Delete only after confirming both indexes were created by you and are no longer needed:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$ANN_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$EXACT_INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

These commands delete both lab indexes completely. Do not run them on production or shared indexes.

## 15. Java and Spring Data Elasticsearch Integration

### 15.1. Keeping the Embedding Contract in the Application

A DTO can represent the document:

~~~java
public record ProductDocument(
    String productId,
    String title,
    String category,
    List<Float> embedding,
    String embeddingModel,
    String embeddingVersion
) {}
~~~

The query service should receive a query vector generated by the properly versioned embedding model:

~~~java
public record VectorSearchRequest(
    List<Float> queryVector,
    int k,
    int numCandidates,
    String category
) {}
~~~

Validate dimensions, metric assumptions, and authorization before sending requests.

### 15.2. Approximate kNN Using Elasticsearch Java API Client

Illustrative pseudocode:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products-vector")
    .size(10)
    .knn(k -> k
        .field("embedding")
        .queryVector(queryVector)
        .k(10)
        .numCandidates(100)
        .filter(f -> f.term(t -> t
            .field("category")
            .value("audio")
        ))
    )
);
~~~

Builder syntax may vary by Java API Client version. Verify your generated client version and actual JSON request.

### 15.3. Exact Search Using script_score

Pseudocode:

~~~java
SearchRequest request = SearchRequest.of(s -> s
    .index("products-exact")
    .size(10)
    .query(q -> q.scriptScore(ss -> ss
        .query(inner -> inner.bool(b -> b
            .filter(f -> f.term(t -> t
                .field("category")
                .value("audio")
            ))
        ))
        .script(script -> script
            .source("cosineSimilarity(params.queryVector, 'embedding') + 1.0")
            .params("queryVector", JsonData.of(queryVector))
        )
    ))
);
~~~

Exact scoring incurs cost proportional to post-filter document count. Do not call script_score on match_all over a large corpus if the endpoint requires low latency.

### 15.4. Spring Data Elasticsearch

Spring Data Elasticsearch provides repositories, query abstractions, and SearchHits. Specific vector search support depends on the Spring Data and Elasticsearch client versions in use.

When abstractions cannot fully express knn options, filters, or vector queries, you can use the Elasticsearch Java API Client inside a repository adapter.

Check:

- dense_vector mapping and dimensions.
- Embedding model/version.
- Similarity metric.
- k and num_candidates.
- Whether filters sit inside knn or outside knn.
- Sort/score and source fields.
- Query timeouts and shard failures.
- Whether exact search scope filters before scoring.
- Response parsing and metrics.

Do not assume Pageable automatically translates to vector candidate pagination. kNN top-k retrieval and from/size pagination are two different concepts.

### 15.5. Error Handling and Validation

The application needs to handle:

- Vectors with wrong dimensions.
- Null query vector or zero vector when using cosine.
- Mapping mismatches across indexes.
- Vector model/version mismatches.
- Request timeouts or shard failures.
- Circuit breakers/resource pressure.
- Invalid candidate counts.
- Fewer documents than k after filtering.

Do not return an empty list for every exception. Distinguish “no matching neighbors” from “search request failed”.

## 16. Performance, Tuning, and Monitoring

### 16.1. Tuning Order

A practical tuning workflow:

1. Verify the right embedding model and similarity metric.
2. Validate dimensions and vector data.
3. Run an exact baseline on a manageable evaluation set.
4. Run HNSW with initial k and num_candidates.
5. Increase num_candidates to reach target recall.
6. Evaluate filter selectivity and pre-filtering.
7. Measure page cache, shards/segments, and concurrency.
8. Only then adjust m, ef_construction, or quantization.
9. Reindex/benchmark if graph structure changes.
10. Re-verify latency and recall on representative workloads.

### 16.2. Metrics to Monitor

| Metric | Why it is needed |
|---|---|
| Recall@k | Proportion of true neighbors found |
| NDCG@k or ranking metric | Quality of result ordering |
| Search latency p50/p95/p99 | User experience |
| num_candidates | Candidate exploration budget |
| k and actual hits returned | Whether results meet desired count |
| Filter selectivity | Proportion of documents remaining after filtering |
| CPU usage | Vector scoring/traversal cost |
| Page cache hit / disk I/O | Whether HNSW data is served from cache |
| JVM heap / GC | Node memory pressure |
| Segment count | Number of graphs to explore |
| Shard fan-out | Participating shards and merge cost |
| Indexing/merge latency | Cost of graph building and segment maintenance |
| Vector index size | Capacity planning |

### 16.3. Profiling and Exact Comparison

The Profile API helps analyze query execution, yet adds overhead. Use it for controlled diagnostics rather than taking profile latency as production benchmark figures.

Exact comparisons must use the exact same:

- Query vector.
- Similarity.
- Filter.
- Index snapshot.
- k.
- Document set.

If any condition differs, the recall calculation is no longer a fair comparison.

### 16.4. Filter Impact

Very selective filters can force HNSW to explore more of the graph to gather enough qualifying candidates. Elasticsearch may fall back to brute force per segment when matching document counts are below the candidate budget or when graph traversal visits more nodes than matching documents.

Therefore, do not assume tighter filters always make approximate kNN faster. Measure across varying selectivity levels.

### 16.5. Concurrency and Backpressure

Vector search can consume CPU, page cache, and network. Under concurrent load:

- Limit concurrent vector queries.
- Set timeouts.
- Rate limit per tenant/user.
- Monitor search queues and rejected requests.
- Separate interactive workloads from batch evaluations/exports.
- Reduce num_candidates when SLOs require it.
- Use backpressure instead of continuous retries.

### 16.6. Do Not Tune Using Only One Query

A benchmark query set should reflect:

- Short/long prefixes or questions.
- Popular/rare queries.
- Different category/tenant filters.
- Query vectors with diverse distributions.
- Corpus state changes after ingestion.
- Cold cache and warm cache.
- Concurrent load.

## 17. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Query vector rejected | Wrong dimensions or invalid vector | Validate model output and mapping |
| Vector field not found | Mapping is not properly dense_vector | Check mapping and field path |
| Unreasonable similarity ranking | Metric mismatch with model or normalization | Verify model contract and metric |
| Wrong dot product scores | Float vectors not unit length | Normalize both document and query vectors |
| Cosine query error | Zero vector | Filter/validate zero vectors |
| Low HNSW recall | num_candidates too small or poor graph | Increase candidates and evaluate m/ef_construction |
| High HNSW latency | High candidate budget, many segments/shards, or insufficient page cache | Measure candidates, segments, page cache, and fan-out |
| Filter returns fewer than k | Filter applied after kNN | Move filter inside knn clause when pre-filtering is needed |
| Filtered HNSW slower than expected | Selective filter complicates graph traversal | Benchmark selectivity, check fallback |
| Slow exact search | Scanning too many vectors | Narrow set with filters or use HNSW |
| script_score spikes CPU | Script runs over many documents | Filter before scoring, consider exact dense_vector query |
| Approximate differs from exact | HNSW is approximate | Measure recall@k, increase num_candidates |
| Rescore fails to recover missing neighbors | Candidates were not retrieved initially | Increase candidates/recall before rescoring |
| Slow vector indexing | Graph construction and merges are CPU-intensive | Tune bulk sizes, refresh, and ingest concurrency |
| Heap/page cache pressure | Large vector graph/data | Capacity planning, quantization, and node sizing |
| Results differ across model versions | Mixed embedding spaces | Re-embed/reindex consistently |
| Java query sends wrong filter | Builder places filter outside knn | Inspect actual generated JSON requests |
| Non-reproducible benchmarks | Different snapshot/queries/models | Pin corpus and query set |

### 17.1. Diagnostic Sequence

1. Read dense_vector mapping and dimensions.
2. Verify model/version and vector normalization.
3. Confirm similarity metric.
4. Check index=true/false and index_options.
5. Run exact baseline with matching filters.
6. Run HNSW and compare recall@k.
7. Increase num_candidates incrementally.
8. Check pre-filter/post-filter placement.
9. Inspect node heap, page cache, disk I/O, and segment count.
10. Analyze shard fan-out and concurrent requests.
11. Change HNSW build parameters only after benchmarking.
12. Re-verify the entire query contract in Java/Spring.

## 18. Self-Check Exercises

1. What is an embedding and why must query/document vectors share the same model space?
2. Distinguish similarity and distance.
3. At which step do exact kNN and approximate kNN differ?
4. How does HNSW use a multi-layer graph to reduce the number of vectors compared?
5. How do m and ef_construction affect graph construction?
6. How does num_candidates impact recall and latency?
7. Why does Elasticsearch traverse graphs per segment and then merge shard results?
8. When should you use cosine versus dot_product?
9. Why does dot_product with floats require unit-length vectors?
10. Why does cosine reject zero vectors?
11. Which use cases fit dense_vector index=false?
12. When does exact search with script_score become too expensive?
13. How does a filter inside the knn clause differ from a sibling filter in bool?
14. Why can very selective filters make HNSW search slower?
15. How is Recall@k calculated?
16. Why is an exact baseline needed to tune approximate search?
17. What memory savings and trade-offs does quantization bring?
18. Can rescore_vector recover neighbors absent from the candidate set?
19. Why are page cache and segment count important for HNSW?
20. Design a migration when changing embedding models or dimensions.
21. Propose a num_candidates benchmark across multiple queries and filter selectivities.
22. When should you choose HNSW, exact dense_vector query, or script_score?

## 19. Pre-Production Checklist

- [ ] Embedding model and version are documented.
- [ ] Document and query vectors use the same model/preprocessing.
- [ ] Dimensions match the mapping.
- [ ] No NaN, Infinity, or zero vectors indexed when using cosine.
- [ ] Similarity metric matches the model.
- [ ] Dot product float vectors are unit-length normalized.
- [ ] dense_vector mapping and index_options fit the version.
- [ ] HNSW m and ef_construction chosen after benchmarking.
- [ ] k and num_candidates are within valid limits.
- [ ] Recall@k measured against an exact baseline.
- [ ] p50/p95/p99 latency meets SLOs.
- [ ] Filters placed inside knn clause when pre-filtering is required.
- [ ] Tenant/authorization filters controlled by backend.
- [ ] Exact search runs only on suitable filtered subsets.
- [ ] script_score does not scan large corpora unexpectedly.
- [ ] Quantization evaluated for recall and memory.
- [ ] Rescoring used only for quantized vectors when appropriate.
- [ ] Page cache, RAM, disk I/O, and segment count monitored.
- [ ] Shard count and fan-out benchmarked.
- [ ] Ingest/refresh/merge do not degrade search SLOs.
- [ ] Java/Spring request JSON verified.
- [ ] Timeouts, shard failures, and resource errors handled.
- [ ] Re-embed/reindex plan ready for model changes.
- [ ] Regression suite exists for recall and ranking quality.

## 20. Official References

- [Elasticsearch — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): dense_vector mapping, similarity, index_options, HNSW, and quantization.
- [Elasticsearch — Approximate kNN search](https://www.elastic.co/docs/solutions/search/vector/knn/approximate-knn): HNSW, Search API, indexing, and approximate retrieval.
- [Elasticsearch — Exact kNN search](https://www.elastic.co/docs/solutions/search/vector/knn/exact-knn): dense_vector query and script_score.
- [Elasticsearch — Optimize approximate kNN performance and accuracy](https://www.elastic.co/docs/solutions/search/vector/knn/optimize-performance-accuracy): num_candidates, recall, quantization, oversampling, and rescoring.
- [Elasticsearch — Filter approximate kNN results](https://www.elastic.co/docs/solutions/search/vector/knn/filtered-knn-search): pre-filter, post-filter, and filtered HNSW behavior.
- [Elasticsearch — Search API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-search): knn option, query, filters, and response.
- [Elasticsearch — kNN search API v8](https://www.elastic.co/docs/api/elasticsearch/v8/operation/operation-knn-search): legacy API and deprecation note in favor of the Search API knn option.

**Key takeaway:** HNSW finds approximate matches by exploring a graph and candidate set; exact search computes similarity on every document in the filtered set. num_candidates is the main query-time tuning knob for HNSW, while m and ef_construction affect graph building. Use exact search as a baseline, measure recall@k and latency on representative queries/filters, keep embedding models consistent, and monitor page cache, shards, and segments in production.
