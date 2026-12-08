# Distinguishing Keyword Search, Vector Search, and Semantic Search

## 1. Why Are Multiple Search Approaches Needed?

A product search system might receive a query like: “quiet air purifier for small bedroom”. In the catalog, a matching product might be described as “fine dust filtration device for 20 m² space, low noise level”. The two sentences use different words, yet have similar intent.

If searching solely by keywords, the system might miss the product because the phrases “air purifier” and “fine dust filtration device” do not overlap. Vector search can detect proximity in numerical representations produced by an embedding model. Semantic search uses those representations and models to retrieve based on the meaning, context, or intent of the query.

Each approach has its own strengths. Keyword search fits product codes, proper names, exact phrases, and controlled terms. Vector search is useful when wording differs while content is similar. Semantic search is the goal of retrieving based on meaning; in Elasticsearch, it is commonly implemented using vector search with dense or sparse embeddings. Many applications combine both to preserve keyword precision while expanding the ability to find relevant content.

This lesson belongs to the **Vector and Semantic Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module covers indexing and full-text search on documents, mapping, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, backup, and Java or Spring Data Elasticsearch integration. This lesson builds the foundation for choosing the right retrieval approach before diving into vector and semantic search implementation.

After this lesson, you can explain the differences between lexical search, vector search, and semantic search; identify the role of embeddings; read vector mappings; write basic kNN queries; and choose how to combine results in a real-world application.

## 2. What Is Keyword Search (Lexical Search)?

Keyword search, or lexical search, matches text units analyzed from a query against text units indexed in a document. For a `text` field, Elasticsearch runs an analyzer to tokenize, normalize casing, remove stop words, or apply stemming depending on configuration. At query time, the query analyzer processes the search string according to corresponding rules and matches against the inverted index.

Example document:

```json
{
  "title": "Máy lọc không khí AirPure 300",
  "description": "Thiết bị lọc bụi mịn cho phòng ngủ, vận hành êm",
  "sku": "AP-300"
}
```

A user searches for `AirPure 300` or `AP-300`. For product names and codes, lexical search can deliver highly accurate results when fields, analyzers, and queries are properly designed.

Lexical search typically uses BM25 to score relevance. Scores can be influenced by term frequency in the document, term rarity across the entire dataset, and document length. Therefore, results are not merely “contains the word or not”; they are also ranked by how well the text matches.

Example Query DSL:

```http
GET /products/_search
{
  "query": {
    "multi_match": {
      "query": "máy lọc không khí phòng ngủ",
      "fields": [
        "title^3",
        "description"
      ]
    }
  }
}
```

The `title` field is boosted higher than `description`. Results depend on the analyzer, mapping, similarity configuration, and indexed content.

### 2.1. Strengths of Lexical Search

- Well-suited for identifiers, serial numbers, proper names, and mandatory keywords.
- Results can be explained via matched tokens, analyzers, and BM25.
- Easy to combine with `term`, `range`, `bool.filter`, synonyms, and search rules.
- Does not require deploying a machine learning model or embedding service.
- Can achieve high precision when users know the exact words or codes to find.

### 2.2. Limitations of Lexical Search

Lexical search can miss documents when the query and content use different phrasing. Analyzers, synonyms, and fuzziness help address part of the problem, but cannot automatically understand full semantics.

For example, `budget accommodation` and `affordable hotel` may not match if there are no synonyms or shared tokens. Keyword search also cannot automatically infer that “phone good for night photography” relates to camera specifications, aperture, or sensors.

For product code fields, you should not replace lexical search with vector search. Embeddings may treat two similar-looking codes as close in vector space even though they represent two different products.

## 3. What Is Vector Search?

Vector search retrieves documents based on the similarity between a query vector and vectors stored in the index. A vector is a sequence of numbers representing data in a multi-dimensional space.

Illustrative example of a three-dimensional vector:

```text
document A = [0.82, 0.15, 0.31]
document B = [0.79, 0.18, 0.28]
document C = [0.05, 0.91, 0.12]
query      = [0.80, 0.16, 0.30]
```

In this example, A and B are closer to the query than C according to an appropriate metric. However, those numbers only have meaning if they are generated within the same vector space with consistent rules.

In real-world applications, vectors are typically generated by a machine learning model called an **embedding model**. The model takes text, images, or other data and converts them into a numeric vector. The training objective of the model determines which contents end up close together.

Elasticsearch stores vectors in fields such as `dense_vector` or `sparse_vector`, then finds vectors close to the query using k-nearest neighbors (kNN), or uses exact queries on a small subset.

### 3.1. Dense Vector

A dense vector is a fixed-length array where each dimension typically holds a value. For example, a model might produce vectors of 384, 768, or 1536 dimensions.

```json
{
  "embedding": [0.12, -0.04, 0.88, 0.31]
}
```

The values above are just a shortened example; the actual number of dimensions must match the model used. Dense embeddings are typically well-suited for representing overall meaning, context, and multilingual content if the model is trained for that purpose.

### 3.2. Sparse Vector

A sparse vector has a large feature space, but only a small fraction of dimensions have non-zero values. With models like ELSER, dimensions can correspond to expanded tokens or concepts, along with weights. This approach retains many signals related to words and concepts and is often easier to interpret than dense embeddings.

Elasticsearch provides the `sparse_vector` field and corresponding query to search over sparse representations. Both dense and sparse are vector search, yet their representations and retrieval behaviors differ.

## 4. What Is Semantic Search?

Semantic search is an approach to finding content based on meaning and intent, even when the query and document do not share the same words. For example:

- Query: “how to sleep well in hot weather”.
- Document: “tips for cooling the bedroom and improving summer sleep quality”.

The two passages may have few overlapping words while still being related in meaning. An appropriately trained embedding model can place them close together in vector space.

It is important to distinguish that **vector search is a retrieval technique**, whereas **semantic search is the goal of searching by meaning**. Vector search can be used for semantic search, finding similar images, product recommendations, or near-duplicate record detection. Conversely, semantic search can be implemented using dense vectors, sparse vectors, or Elasticsearch-managed workflows.

An arbitrary vector does not automatically become a semantic representation. If a vector is generated from random numbers, sensor readings, or a transformation that did not learn linguistic meaning, nearest-neighbor lookup is still vector search, though not necessarily semantic search.

### 4.1. Role of the Embedding Model

The embedding model determines how data is mapped into vector space. A good model for questions and documents needs to bring related pairs closer together while separating unrelated content.

The same sentence can produce different vectors when using two different models. Therefore:

- Document vectors and query vectors must be generated by the same model or a pair of models designed to be compatible.
- The number of dimensions must match the mapping.
- The same preprocessing, normalization, and chunking pipeline must be applied consistently.
- When changing models, you must plan to regenerate embeddings and reindex the data.
- For multilingual data, you must verify that the model supports the users' languages and check quality on real datasets.

## 5. Comparing the Three Search Approaches

| Criterion | Keyword (lexical) | Vector | Semantic |
|---|---|---|---|
| Retrieval basis | Tokens and text statistics | Similarity between vectors | Meaning/intent represented by a model |
| Core components | Analyzer, inverted index, BM25 | Embedding, vector field, similarity/kNN | Embedding model or semantic model, vector retrieval |
| Exact word overlap required | Often to some degree, depending on query/analyzer | No | No |
| Exact identifiers | Very well-suited | Should not be used as sole criterion | Should not be used as sole criterion |
| Different phrasing | Limited without synonyms | Can handle if embeddings reflect meaning | Primary objective |
| Operational cost | Usually lower, no embedding model needed | Costs for generating/storing/searching vectors | Additional model, inference, and evaluation costs |
| Explainability | Tokens, analyzer, BM25 | Metric and vector similarity | Depends on model and workflow |
| Example | Searching SKU `AP-300` | Finding products with vectors close to the viewed product | “light rain jacket” finding description “waterproof coat for commuting” |

Semantic search is often built on vector search, yet they are not synonymous concepts. A system can run vector search for recommendations without ever receiving natural language queries. A semantic search system can use sparse vectors for concept expansion instead of dense vectors.

## 6. Practical Example: Same Data, Three Retrieval Approaches

Suppose a catalog has three products:

| ID | Name | Description |
|---|---|---|
| P-01 | AirPure 300 | Air purifier for bedrooms, reduces fine dust and operates quietly. |
| P-02 | QuietFan Q2 | Air circulation fan, low noise level, used in bedrooms. |
| P-03 | AirPure Filter AP-300 | Replacement filter exclusively for the AirPure 300 machine. |

A user enters: “quiet air cleaning device for bedroom”.

- **Lexical search** can find P-01 and P-02 if there are shared tokens such as “air”, “bedroom”, “quiet”, or appropriate synonyms. P-03 might appear because it contains the product name, yet it does not necessarily satisfy the intent of buying a complete device.
- **Vector search** can rank P-01 high because the query embedding is close to P-01's description. P-02 may also be close since it relates to air and noise levels. Quality depends on the embedding model and how vectors are generated.
- **Semantic search** aims to understand “air cleaning device” and “quiet for bedroom”, then retrieve documents by meaning. It still needs metadata and filters to exclude replacement parts if the user is looking for a new machine.

This is why relevance is not just about choosing a query type. You must combine semantic signals with product type, sales status, access permissions, price, and business conditions.

## 7. Vector Similarity Metrics

Elasticsearch supports multiple similarity metrics. Choose a metric based on how the model generates vectors and the mapping configuration.

### 7.1. Cosine Similarity

Cosine similarity measures the cosine of the angle between two vectors:

```text
cosine(q, d) = dot(q, d) / (norm(q) * norm(d))
```

It focuses on the direction of vectors rather than magnitude. This is a common choice for text embeddings. When using cosine, vectors must not be zero vectors.

### 7.2. Dot Product

Dot product is the scalar product:

```text
dot(q, d) = sum_i(q_i * d_i)
```

The value depends on both direction and magnitude. Safe usage depends on the normalization requirements of the model and mapping; do not arbitrarily normalize or change the metric without checking the embedding pipeline.

### 7.3. L2 Norm

L2 norm measures the Euclidean distance between two vectors:

```text
L2(q, d) = sqrt(sum_i((q_i - d_i)^2))
```

The smaller the distance, the closer the vectors. In the Elasticsearch API, the similarity name and how it is converted into a query score are governed by the field mapping.

### 7.4. Choosing a Metric

| Metric | Intuition | When to consider |
|---|---|---|
| `cosine` | Compares vector direction | Common text embeddings, models evaluated with cosine. |
| `dot_product` | Scalar product | Models trained/normalized for dot product. |
| `l2_norm` | Euclidean distance | Models or tasks using Euclidean distance. |

Do not choose a metric simply because one metric produces larger-looking scores. Cosine, dot product, and L2 scores are not on the same scale; follow the model's guidelines and measure on an evaluation set.

## 8. Mapping dense_vector in Elasticsearch

Example mapping for a catalog using three-dimensional embeddings to illustrate structure. Sample vectors in the lab are mock data, not generated by an actual semantic model.

```http
PUT /products-vector-lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "description": {
        "type": "text"
      },
      "status": {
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
```

Explanation:

- `dense_vector` declares a field storing dense vectors.
- `dims` is the number of dimensions; values at index and query time must match.
- `index: true` enables using a vector index structure for approximate kNN search.
- `similarity` specifies the metric used to compare vectors.

With a real model, replace `dims: 3` with the exact number of dimensions produced by the model. Do not truncate or pad with zeros to force vectors to fit the mapping; doing so alters the embedding space and can render results meaningless.

Check the mapping:

```http
GET /products-vector-lab/_mapping
```

## 9. Indexing Sample Vector Data

Use three mock vectors to observe the kNN mechanism:

```http
PUT /products-vector-lab/_doc/1?refresh=wait_for
{
  "product_id": "P-01",
  "title": "AirPure 300",
  "description": "Máy lọc không khí cho phòng ngủ, giảm bụi mịn và vận hành êm.",
  "status": "active",
  "embedding": [0.90, 0.10, 0.05]
}

PUT /products-vector-lab/_doc/2?refresh=wait_for
{
  "product_id": "P-02",
  "title": "QuietFan Q2",
  "description": "Quạt tuần hoàn không khí độ ồn thấp cho phòng ngủ.",
  "status": "active",
  "embedding": [0.82, 0.18, 0.12]
}

PUT /products-vector-lab/_doc/3?refresh=wait_for
{
  "product_id": "P-03",
  "title": "AirPure Filter AP-300",
  "description": "Bộ lọc thay thế cho máy AirPure 300.",
  "status": "active",
  "embedding": [0.05, 0.15, 0.95]
}
```

Verify the documents:

```http
GET /products-vector-lab/_search
{
  "query": {
    "match_all": {}
  },
  "_source": [
    "product_id",
    "title",
    "description",
    "embedding"
  ]
}
```

The vectors in the example are chosen so that P-01 and P-02 are closer to each other than P-03 under cosine. This is solely an algorithmic illustration; you cannot infer the meaning of real vectors by inspecting individual dimensions.

## 10. Approximate kNN Search

Approximate kNN finds vectors close to the query using a vector index structure, typically based on HNSW. Instead of computing similarity against every document, the algorithm traverses a portion of the candidate space to reduce latency on large datasets.

Example:

```http
POST /products-vector-lab/_search
{
  "size": 2,
  "_source": ["product_id", "title", "description"],
  "knn": {
    "field": "embedding",
    "query_vector": [0.88, 0.12, 0.08],
    "k": 2,
    "num_candidates": 20
  }
}
```

Key parameters:

- `field`: the vector field to search.
- `query_vector`: the query vector.
- `k`: the number of nearest results to return from kNN.
- `num_candidates`: the number of candidates evaluated per shard before merging results.

`num_candidates` is usually larger than `k`. Increasing candidates can improve recall, but increases CPU cost and latency. Appropriate values must be measured on real data and shard counts.

In this lab, P-01 and P-02 are expected to be closer to the query than P-03. Because the vectors are illustrative data, score ordering only serves to verify query structure rather than prove semantic quality.

## 11. Filtering Vector Results by Business Conditions

Vector similarity does not replace filters. A commercial application may only allow searching active products, belonging to the right tenant, and within a selected category.

You can add a filter directly inside the kNN query:

```http
POST /products-vector-lab/_search
{
  "size": 5,
  "knn": {
    "field": "embedding",
    "query_vector": [0.88, 0.12, 0.08],
    "k": 5,
    "num_candidates": 50,
    "filter": {
      "bool": {
        "filter": [
          {
            "term": {
              "status": "active"
            }
          }
        ]
      }
    }
  }
}
```

A filter inside kNN is applied as a filtering condition for candidate retrieval according to the semantics of the kNN query. Read the documentation for your running Elasticsearch version to understand the differences between pre-filter and post-filter across different query forms.

If you need to ensure users only see documents they have permission to read, ACL/tenant conditions must be enforced server-side. Do not accept security filters from the client without validation.

## 12. Exact Vector Scoring and Approximate kNN

There are two common strategies:

| Method | Approach | Best suited for |
|---|---|---|
| Approximate kNN | Searches within a vector index structure to fetch nearest candidates | Large datasets requiring low latency. |
| Exact scoring | Computes similarity for every document in the subset selected by query/filter | Small sets, heavily filtered candidates, or when exact results on that subset are needed. |

Example of exact scoring using `script_score`:

```http
POST /products-vector-lab/_search
{
  "size": 3,
  "query": {
    "script_score": {
      "query": {
        "term": {
          "status": "active"
        }
      },
      "script": {
        "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
        "params": {
          "query_vector": [0.88, 0.12, 0.08]
        }
      }
    }
  }
}
```

The script computes cosine similarity for each document satisfying the inner query. Adding `1.0` keeps the score non-negative in the example. This approach can be expensive if the query has to scan millions of documents; filter the dataset first and measure the cost.

Approximate kNN trades some recall for performance. Exact scoring is exact over the evaluated document set, yet may be unsuitable when that set is too large.

## 13. Semantic Search with semantic_text

Elasticsearch provides the `semantic_text` field to simplify the semantic search workflow. When indexing content into this field, Elasticsearch sends the text to a configured inference endpoint, generates embeddings, and stores the vector representation for querying.

Example mapping:

```http
PUT /knowledge-semantic
{
  "mappings": {
    "properties": {
      "doc_id": {
        "type": "keyword"
      },
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "my-text-embedding-endpoint"
      }
    }
  }
}
```

`my-text-embedding-endpoint` is the name of the inference endpoint created and configured in the cluster by an administrator. The endpoint needs to use a model suitable for the data and be permitted to be called from Elasticsearch. Some deployments have a default endpoint; this default varies by version and deployment type. In production environments, explicitly specify the inference endpoint to control the model.

Index a document:

```http
PUT /knowledge-semantic/_doc/1?refresh=wait_for
{
  "doc_id": "KB-001",
  "title": "Hướng dẫn chăm sóc pin laptop",
  "content": "Giảm nhiệt độ khi sạc, tránh để pin cạn kiệt thường xuyên và dùng bộ sạc phù hợp."
}
```

Semantic query:

```http
POST /knowledge-semantic/_search
{
  "query": {
    "match": {
      "content": {
        "query": "làm thế nào để pin máy tính dùng được lâu hơn"
      }
    }
  }
}
```

With a `semantic_text` field, the `match` query is processed by Elasticsearch according to the field's semantic workflow and inference configuration. There is no need to manually pass numeric vectors in the request as when using `dense_vector` directly.

To run the example, you need an active inference endpoint, an accessible model, and a deployment supporting the `semantic_text` workflow. If the endpoint is missing, mapping or indexing operations may return errors.

## 14. Semantic Search Using Sparse Vectors

Dense vectors represent content as continuous coordinates. Sparse vectors hold a sparse set of features, usually weighted tokens or concepts. ELSER (Elastic Learned Sparse Encoder) is Elastic's model that generates sparse representations for semantic retrieval.

Sparse retrieval can be useful when you need to expand queries to related terms while retaining observable lexical signals. For example, a query for “electric car” can be expanded to concepts related to EV, battery, or charging if the model has learned those relationships.

Common fields and queries:

- The `sparse_vector` field stores sparse representations.
- The `sparse_vector` query sends text and an inference endpoint to generate the query representation.
- An ingest pipeline or inference workflow generates representations for documents.
- Endpoint, model, and field configurations must be compatible.

Example query shape:

```http
POST /articles-elser/_search
{
  "query": {
    "sparse_vector": {
      "field": "content_embedding",
      "inference_id": "my-elser-endpoint",
      "query": "cách giảm tiêu thụ điện của xe điện"
    }
  }
}
```

This is an API illustration; the index must have a sparse vector field created via the corresponding ELSER workflow, and the `my-elser-endpoint` inference endpoint must exist. You cannot simply add a `sparse_vector` field and expect Elasticsearch to generate embeddings automatically without configuring an inference workflow.

## 15. Keyword Search and Semantic Search in the Same Index

An application often needs to store text for lexical search alongside a semantic field for searching by meaning. You can use `text` together with `semantic_text`:

```http
PUT /help-center
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "text"
      },
      "content_semantic": {
        "type": "semantic_text",
        "inference_id": "my-text-embedding-endpoint"
      },
      "category": {
        "type": "keyword"
      },
      "status": {
        "type": "keyword"
      }
    }
  }
}
```

Index data containing both forms:

```http
PUT /help-center/_doc/1?refresh=wait_for
{
  "title": "Chính sách nghỉ phép năm",
  "content": "Nhân viên có số ngày nghỉ phép năm theo thâm niên và chính sách công ty.",
  "content_semantic": "Nhân viên có số ngày nghỉ phép năm theo thâm niên và chính sách công ty.",
  "category": "hr",
  "status": "published"
}
```

You can use an ingest pipeline or `copy_to` to avoid sending the same text twice in two fields. When using `copy_to`, carefully verify the mapping and semantics of the target field to ensure the content is passed through inference as intended.

Lexical query:

```http
POST /help-center/_search
{
  "query": {
    "match": {
      "content": "nghỉ phép năm"
    }
  }
}
```

Semantic query:

```http
POST /help-center/_search
{
  "query": {
    "match": {
      "content_semantic": {
        "query": "tôi được nghỉ có lương bao nhiêu ngày mỗi năm"
      }
    }
  }
}
```

Storing both forms in parallel allows the application to choose the appropriate retrieval strategy or combine them in hybrid search.

## 16. Hybrid Search: Combining Lexical and Vector

Hybrid search runs multiple retrieval strategies and then merges the results. Lexical search can accurately match names, codes, or rare keywords. Vector/semantic search can find documents expressing the same idea in different ways.

You should not directly add BM25 scores and cosine similarities without calibration, because the two scoring systems have different distributions and scales. A common approach is **Reciprocal Rank Fusion (RRF)**, which merges based on the rank position of each document in each result list.

General formula:

```text
RRF(d) = sum over retrievers r of 1 / (k0 + rank_r(d))
```

Where `rank_r(d)` is the rank of document `d` in the list of retriever `r`, and `k0` is a constant adjusting the influence of rank. Documents ranking high across multiple lists are generally favored.

Example hybrid search with one standard retriever and one kNN retriever:

```http
POST /products-vector-lab/_search
{
  "size": 5,
  "retriever": {
    "rrf": {
      "retrievers": [
        {
          "standard": {
            "query": {
              "multi_match": {
                "query": "máy lọc không khí phòng ngủ",
                "fields": ["title^2", "description"]
              }
            }
          }
        },
        {
          "knn": {
            "field": "embedding",
            "query_vector": [0.88, 0.12, 0.08],
            "k": 10,
            "num_candidates": 50
          }
        }
      ],
      "rank_constant": 60,
      "rank_window_size": 50
    }
  }
}
```

In the example, the vector is still three-dimensional lab data. In a real application, replace it with a query embedding from the same model that generated the document embeddings. `rank_window_size` determines how many results each retriever passes into the fusion step; larger values can improve quality but increase cost.

RRF merges two lists without assuming the raw scores of the two retrieval systems share the same scale. After evaluation, you can use weighted RRF or a linear retriever if you want to adjust the influence of each branch.

## 17. When to Choose Lexical, Vector, Semantic, or Hybrid?

| Use case | Good starting approach | Reason |
|---|---|---|
| Finding SKU, order ID, contract number | Exact term/keyword query | Requires exact matching. |
| Finding articles by title or known keywords | Lexical search | Users have specific terms. |
| Finding documents using natural phrasing | Semantic search | Needs to understand meaning rather than tokens alone. |
| Finding products similar to the viewed product | Vector search | Finds neighbors in embedding space. |
| Finding images with similar content | Vector/multimodal search | Compares image or multimodal embeddings. |
| Finding documents with both exact codes and related meaning | Hybrid search | Combines precision and recall. |
| Searching a small set with tight filters needing exact scores | Exact vector scoring | Can scan the entire narrowed set. |
| Searching millions of vectors with low latency | Approximate kNN | Balances speed and recall. |

Start from user needs and data types. Not every application needs embeddings. If the data consists primarily of codes, proper names, and exact attributes, lexical search may be sufficient, easier to operate, and easier to explain.

## 18. Chunking Long Documents Before Embedding

A long document may cover multiple topics. If you generate a single embedding for the entire document, the vector can dilute the section actually relevant to the question.

**Chunking** splits a document into smaller passages before generating embeddings. Each chunk becomes a retrieval unit, usually stored with additional metadata to track which document it belongs to and where it is located.

Example structure:

```json
{
  "document_id": "manual-001",
  "chunk_id": "manual-001-03",
  "title": "Hướng dẫn vận hành",
  "chunk_text": "Để khởi động thiết bị, nhấn giữ nút nguồn trong ba giây...",
  "chunk_index": 3,
  "content_embedding": [0.12, -0.04, 0.88]
}
```

At query time, the system finds relevant chunks and can then group them back to the original document. Chunk design should consider:

- Passage length appropriate for the model and document type.
- Preserving titles, parent sections, or necessary context.
- Using overlap between chunks to avoid cutting off ideas at boundaries.
- Storing document ID, chunk index, source, and access permissions.
- Avoiding creating too many duplicate chunks that bloat the index.

There is no single optimal chunk size for every model and corpus. Evaluate using real questions and check whether returned chunks provide enough context to answer.

## 19. Retrieval Quality and Evaluation Methods

Vector search can return results that are “close” according to embeddings yet not necessarily useful to the user. You need to evaluate using a query set and relevance labels.

Commonly used metrics:

- **Precision@k**: proportion of relevant results in the top k.
- **Recall@k**: proportion of relevant documents found in the top k out of all known relevant documents.
- **MRR**: evaluates the position of the first relevant result.
- **nDCG@k**: evaluates ranking when relevance has multiple graded levels.
- **Latency p50/p95/p99**: response times at percentiles.

Build an evaluation set with representative queries: short keywords, natural questions, identifiers, multilingual questions, queries with negation, and queries with no matching results. Label relevance for the results, then compare lexical, vector, and hybrid.

Do not evaluate using only a few demo queries. A model may perform very well on long sentences yet poorly on proper names, numbers, or unaccented Vietnamese. Monitor both quality and latency after changing models, chunking, metrics, candidate counts, or RRF parameters.

## 20. Performance, Storage, and Vector Operations

Vectors can occupy substantial storage. With 32-bit float dense vectors, raw data scales roughly by dimensions multiplied by document count, not counting index structures and overhead.

Optimization directions:

- **Reduce unnecessary data**: only embed fields that truly need searching.
- **Choose reasonable models and dimensions**: larger vectors generally increase storage and compute costs; do not assume higher dimensions are always better.
- **Quantization**: reduces storage precision to save memory and speed up search, at the potential trade-off of lower recall or accuracy.
- **Tune num_candidates**: increasing candidates usually improves recall while increasing latency and CPU.
- **Measure shards and segments**: vector indexes are built per shard; shard count, segment size, and merges affect performance.
- **Apply filters in the right place**: restrict the candidate set by tenant, status, or access permissions.
- **Controlled chunking**: too many chunks increase the number of vectors to store and retrieve.
- **Monitor inference**: embedding generation can be a major cost at ingest or query time.

Some Elasticsearch versions support quantization types such as int8, int4, or BBQ. Configurations, defaults, and support depend on version, field mapping, and deployment. Read the documentation for your exact version before applying them.

For indexes primarily serving vectors, Elasticsearch may provide an index mode optimized for vector workloads in supported versions/deployments. Do not enable a mode solely because of its name; compare benchmarks, ingest/update requirements, filtering, and operability.

## 21. Security and Access Control in Semantic Retrieval

Semantic search does not alter data authorization principles. If a user is not allowed to read a document, vector retrieval must not include that document in the results.

Key principles:

- Apply server-side ACL/tenant filters across every lexical and vector branch.
- Do not let the client dictate tenant IDs or permission lists.
- Ensure the same filters are applied when merging hybrid results.
- Verify permissions against the parent document when retrieving by chunk.
- Do not send sensitive data to external embedding services without authorization.
- Manage API keys, inference endpoints, and model invocation privileges using appropriate secrets/roles.
- Consider whether data sent to a model is stored or processed outside the cluster.

If a system has multiple retriever branches, missing a filter on even one branch can leak results. Test scenarios involving unauthorized users, non-existent tenants, document ACL changes, and stale chunks remaining in the index.

## 22. Common Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| kNN reports wrong vector dimensions | Query vector does not match mapping `dims`. | Count elements and check model output. |
| Irrelevant vector results | Document and query use different models or model does not fit the language. | Verify model ID, preprocessing, and evaluation set. |
| Vector query returns no results | Field has no vectors, wrong field name, filter excludes all documents, or index not refreshed. | Check mapping, documents, and filters. |
| Slow kNN | Large `num_candidates`, heavy vector index, unsuitable shard/segment layout. | Measure latency and test candidate sizes on representative data. |
| Approximate kNN misses good results | ANN structure recall is insufficient for the workload. | Increase candidates, evaluate recall, or try exact search on small subsets. |
| Semantic field fails to index | Inference endpoint does not exist, is unavailable, or lacks permissions. | Check inference endpoint, model, and access permissions. |
| Abnormal hybrid ranking | Raw scores have different scales or one branch has too small a candidate set. | Use RRF, adjust rank window, and inspect per-branch results. |
| Poor Vietnamese semantic search | Model does not support Vietnamese well or training data is unsuitable. | Create a Vietnamese benchmark, test multilingual models, and evaluate. |
| Long documents fail to match the right passage | Embedding the entire document dilutes small-passage signals. | Chunk documents and evaluate size/overlap. |
| Documents leaked via vector search | Missing ACL/tenant filter in one retrieval branch. | Check server-side filters for all retrievers and chunks. |

## 23. Practice Exercises

Use the `products-vector-lab` index from the lab section.

**Exercise 1 — Classification.** A user enters the exact code `AP-300`. Which approach should you start with?

*Answer:* Lexical search on a keyword field or a term query, because identifiers require exact matching.

**Exercise 2 — Different phrasing.** A user searches for “budget accommodation”, and the document says “affordable hotel”. Why might lexical search miss it?

*Answer:* The two phrases may not share tokens after analysis. Semantic search can find it if the embedding model has learned that semantic relationship.

**Exercise 3 — Vectors.** The query vector has 768 dimensions while the mapping declares `dims: 384`. What should be done?

*Answer:* Use the matching model and corresponding mapping; do not truncate the vector or pad values to force a match.

**Exercise 4 — Model consistency.** Document embeddings are generated by model A, and query embeddings are generated by model B with the same number of dimensions. Can they be compared directly?

*Answer:* No. Having the same number of dimensions does not guarantee that two vector spaces are compatible. You must use the same model or a pair of models trained to be compatible.

**Exercise 5 — Exact vs. approximate.** A dataset has only a few hundred documents and requires exact similarity calculation over the entire filtered set. Which method is worth considering?

*Answer:* Exact scoring such as `script_score` on the filtered set. For large datasets, approximate kNN is usually more suitable for latency.

**Exercise 6 — Hybrid.** Why shouldn't you directly add BM25 scores and cosine scores?

*Answer:* The two scores have different scales and distributions. RRF merges ranks to avoid assuming they share the same scale.

**Exercise 7 — Chunking.** A 100-page manual has only a single embedding. Why might a question about a small step return poor results?

*Answer:* A whole-document vector mixes many topics. Splitting the document into chunks helps retrieve the relevant passage more accurately.

**Exercise 8 — Semantic quality.** A model performs well on English yet poorly on Vietnamese. Can you conclude that vector search is unsuitable?

*Answer:* Not yet. You need to verify whether the model supports Vietnamese, create a Vietnamese evaluation set, and test multilingual or more suitable models.

**Exercise 9 — Security.** A hybrid query has a tenant filter on the lexical branch, while the kNN branch has no tenant filter. What is the risk?

*Answer:* The kNN branch can return documents from other tenants into the merged list. Every branch must apply server-side security filters.

**Exercise 10 — Choosing an approach.** An application needs to search by exact name, question meaning, and status attributes. How should it be designed?

*Answer:* Combine lexical search for names/codes, semantic or vector retrieval for meaning, and filters for status/ACL. You can use RRF to merge the two result lists.

## 24. References

- [Elastic — Search approaches](https://www.elastic.co/docs/solutions/search/search-approaches): overview of full-text, semantic, vector, hybrid, and reranking.
- [Elastic — Vector search in Elasticsearch](https://www.elastic.co/docs/solutions/search/vector): embeddings, dense/sparse vectors, semantic search, hybrid retrieval, quantization, and chunking.
- [Elastic — kNN search in Elasticsearch](https://www.elastic.co/docs/solutions/search/vector/knn): prerequisites, approximate kNN, exact kNN, and query vector builders.
- [Elastic — Semantic search with semantic_text](https://www.elastic.co/docs/solutions/search/semantic-search/semantic-search-semantic-text): inference, mapping, indexing, and querying semantic_text.
- [Elastic — RRF retriever](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/retrievers/rrf-retriever): merging lexical and vector result sets with Reciprocal Rank Fusion.
- [Elastic — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): dense_vector mapping and parameters.

**Key takeaway:** Lexical search matches tokens and ranks using text signals; vector search compares numeric representations; semantic search uses models to retrieve by meaning. The embedding model determines quality and the vector space. For real-world applications, choose according to query type, keep models consistent, use filters for business conditions, and evaluate hybrid search on a labeled query set before deployment.
