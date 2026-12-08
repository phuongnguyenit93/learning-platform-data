# Sparse Vectors, Semantic Text, and Version Prerequisites

## 1. The Semantic Search Problem

In the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module, Elasticsearch supports document indexing, full-text search, Query DSL, relevance scoring, aggregations, vector search, and Java or Spring Data Elasticsearch integration. Traditional keyword search relies on terms produced after text analysis. This works well when users remember the exact words to find, yet can miss documents expressing the same idea with different words.

For example, a user asks “how to reduce electricity bills when running the air conditioner”, while the document states “energy-saving measures for AC units”. The two sentences are close in meaning yet share few matching words. Semantic search uses machine learning models to represent text as vectors, retrieving documents based on semantic relevance.

Elasticsearch supports multiple ways to store and query these representations. This lesson focuses on two components:

- **Sparse vector**: a field storing features/tokens alongside weights. This is a common choice for learned sparse retrieval models such as ELSER.
- **Semantic text**: a mapping-level semantic inference field. Elasticsearch automatically invokes an inference endpoint, generates vectors, and handles text chunking.

The two concepts are related yet not synonymous. Sparse vector is a field type holding a sparse representation; semantic text is a high-level field type that can store either sparse or dense vectors depending on the inference endpoint.

After this lesson, learners can:

1. Explain sparse representations, token-weight pairs, and learned sparse retrieval.
2. Create an inference endpoint and ingest pipeline to generate ELSER tokens into sparse_vector.
3. Use the sparse_vector query with query text or precomputed vectors.
4. Configure semantic_text and understand the roles of inference_id, search_inference_id, and chunking.
5. Query semantic_text with match queries and recognize underlying sparse/dense queries.
6. Choose ELSER or a multilingual embedding model based on data language.
7. Check version constraints, license, index compatibility, and default inference endpoint changes.
8. Evaluate when to use manual fields versus semantic_text.

## 2. What Is a Sparse Vector?

### 2.1. Sparse Vectors and Dense Vectors

A dense vector has a fixed number of dimensions. For instance, a 768-dimensional embedding typically stores an array of 768 numbers:

```json
{
  "embedding": [0.12, -0.08, 0.41, 0.03]
}
```

The shortened example has only four dimensions; real models typically produce many more dimensions. Most dimensions hold a non-zero value.

A sparse vector stores non-zero weighted features as name-number pairs:

```json
{
  "tokens": {
    "machine": 1.2,
    "learning": 2.1,
    "neural": 0.8,
    "network": 1.7
  }
}
```

Instead of allocating a large array where most elements are 0, sparse representations record only weighted features. With learned sparse retrieval, features are typically tokens predicted by the model; they do not necessarily match verbatim words in the document.

### 2.2. Learned Sparse Retrieval and ELSER

ELSER (Elastic Learned Sparse EncodeR) is Elastic's retrieval model. It transforms text into a set of tokens and weights learned from training data. These tokens are learned associations reflecting relevance, **not simply a list of synonyms**.

For instance, a passage mentioning “car” may be expanded with features related to “vehicle”, “automobile”, or transportation context, even if those words never appear directly in the original sentence.

At index and query time:

1. The inference model converts document content into token-weight pairs.
2. These pairs are stored in a sparse_vector field.
3. Query text is converted by the same inference model into token-weight pairs.
4. Elasticsearch matches features between query and document, then computes relevance scores.

Intuitively, the score can be understood as the sum of products of weights for shared features:

\[
score(d,q) \approx \sum_{t \in T_d \cap T_q} w_{d,t}\,w_{q,t}
\]

Where \(T_d\) is the document's feature set, \(T_q\) is the query's feature set, and \(w\) is the corresponding weight. This is an intuitive explanatory model for sparse scoring; do not treat it as the complete formula for all internal details of every version.

### 2.3. Characteristics of the sparse_vector Field

Sparse vector is designed to store feature-weight pairs and serve dedicated sparse queries:

- Used with the sparse_vector query; you may encounter text_expansion in older code.
- Does not support analyzers, sorting, or aggregations like standard text/keyword fields.
- Accepts only positive values; negative values are rejected.
- Storage precision is limited to roughly 9 significant bits, corresponding to roughly 0.4% relative error.
- For new indexes, token pruning may be enabled by default to drop low-significance features and improve performance.
- Under current defaults, vectors are not returned in `_source` of search/get APIs; they can be requested via `fields` or configured to be stored in `_source`.

Do not use sparse_vector to replace text fields if the application still needs highlighting, analyzers, keyword matching, or aggregations. Usually you should store both the original content in text and the ML representation in sparse_vector.

## 3. Manually Creating sparse_vector with ELSER

When using sparse_vector directly, the application must manage inference and token storage steps. A common approach is creating an inference endpoint, declaring the mapping, and using an ingest pipeline to generate sparse representations.

### 3.1. Creating an Inference Endpoint

Example creating an ELSER endpoint on Elasticsearch's inference service:

```http
PUT _inference/sparse_embedding/elser-v2-endpoint
{
  "service": "elasticsearch",
  "service_settings": {
    "num_allocations": 1,
    "num_threads": 1,
    "model_id": ".elser_model_2"
  }
}
```

elser-v2-endpoint is the endpoint name chosen by the application. model_id is the ELSER v2 model ID supported in the deployment. If the model is not yet downloaded and deployed, Elasticsearch initiates this process; wait for the endpoint to become ready before indexing or querying.

On deployments using Elastic Inference Service (EIS), endpoint configuration may differ. Use the service and endpoint ID supported by your running deployment type.

You can test inference directly:

```http
POST _inference/sparse_embedding/elser-v2-endpoint
{
  "input": "The vehicle needs regular maintenance and a reliable braking system."
}
```

The response returns sparse_embedding, where each item contains an embedding object of token-weights and is_truncated indicating whether the input was truncated. Check is_truncated for long content; if truncated, the trailing text may not have been processed by the model.

### 3.2. Declaring the Mapping

Store the original content and token vectors in two separate fields:

```http
PUT /elser_manual_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "text"
      },
      "content_tokens": {
        "type": "sparse_vector"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

content holds the original text for display or lexical search. content_tokens contains features generated by ELSER. Do not manually create tokens using standard word splitting and put them into sparse_vector; weights must come from a compatible inference model.

### 3.3. Creating an Ingest Pipeline

An inference processor can call the model as documents pass through the pipeline:

```http
PUT _ingest/pipeline/elser-manual-pipeline-006
{
  "description": "Generate ELSER sparse tokens from content",
  "processors": [
    {
      "inference": {
        "model_id": "elser-v2-endpoint",
        "input_output": [
          {
            "input_field": "content",
            "output_field": "content_tokens"
          }
        ]
      }
    }
  ]
}
```

model_id in the inference processor accepts the inference endpoint ID. input_field specifies the source text; output_field is the field receiving token-weight pairs. Pipelines relieve the application from calling inference separately and merging responses into documents.

### 3.4. Indexing Documents Through the Pipeline

```http
POST /elser_manual_006/_doc/1?pipeline=elser-manual-pipeline-006&refresh=wait_for
{
  "title": "Vehicle maintenance",
  "content": "Regular vehicle maintenance includes checking brakes, tires, engine oil, and battery condition.",
  "category": "automotive"
}
```

The pipeline runs inference and populates content_tokens before the document is indexed. Applications should monitor inference errors, timeouts, truncated inputs, and model deployment throughput.

### 3.5. Querying Sparse Vectors

Use the same inference endpoint to convert query text into a sparse query vector:

```http
GET /elser_manual_006/_search
{
  "size": 5,
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "inference_id": "elser-v2-endpoint",
      "query": "How can I keep my car safe and reliable?"
    }
  }
}
```

inference_id must be compatible with the model that generated tokens at index time. Do not use a different model endpoint simply because it also returns sparse vectors; feature spaces and weights may be incompatible.

If the application has already computed the query vector using that exact model, it can pass query_vector to skip query-time inference:

```json
{
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "query_vector": {
        "vehicle": 1.4,
        "brakes": 1.1,
        "maintenance": 0.9
      }
    }
  }
}
```

The weights in the example only illustrate request structure. In real applications, never guess features or weights; obtain them from the proper inference model.

## 4. Token Pruning for Sparse Vectors

Sparse representations can contain many tokens. Some tokens are very common and have low weights, contributing little to distinguishing documents. Token pruning drops insignificant features to reduce search cost.

### 4.1. Configuring Pruning on the Field

Example configuring index options:

```http
PUT /elser_pruned_006
{
  "mappings": {
    "properties": {
      "content_tokens": {
        "type": "sparse_vector",
        "index_options": {
          "prune": true,
          "pruning_config": {
            "tokens_freq_ratio_threshold": 5,
            "tokens_weight_threshold": 0.4
          }
        }
      }
    }
  }
}
```

Two primary parameters:

| Parameter | Meaning |
| --- | --- |
| tokens_freq_ratio_threshold | Tokens with frequency exceeding this multiple of average frequency may be treated as outliers. |
| tokens_weight_threshold | Tokens with weight below this threshold may be treated as insignificant. |

Under current default configurations, common thresholds are 5 and 0.4. A token is only dropped when both high frequency and low weight indicate it is unimportant. Default values were chosen based on ELSER v2 experiments; re-evaluate on your own data.

### 4.2. Query-Time Pruning

The sparse_vector query can also enable pruning:

```json
{
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "inference_id": "elser-v2-endpoint",
      "query": "How can I maintain a vehicle?",
      "prune": true,
      "pruning_config": {
        "tokens_freq_ratio_threshold": 5,
        "tokens_weight_threshold": 0.4,
        "only_score_pruned_tokens": false
      }
    }
  }
}
```

Distinguish pruning in index_options from pruning in the query:

- Field-level pruning controls sparse vector storage/indexing configuration.
- Query-level pruning drops low-significance tokens in the query vector to reduce search work.

Query pruning runs at the shard level. On multi-shard indexes, dropped token sets can differ across shards due to varying document distributions. For queries requiring high quality, Elastic recommends considering rescoring with the pruned tokens to reduce this discrepancy. Do not enable pruning solely for faster queries; compare recall and ranking on an evaluation query set.

## 5. What Is Semantic Text?

semantic_text is a high-level field type for semantic search on text. It automates most of the work previously wired manually:

- Selecting the internal vector type (sparse_vector or dense_vector) based on the inference endpoint.
- Generating vectors when indexing documents.
- Calling inference when processing queries.
- Splitting long text into chunks when needed.
- Combining chunks to compute document relevance.

The application sends raw text into the semantic_text field; it does not have to manually create sparse_vector or dense_vector at the client layer.

### 5.1. Semantic Text Only Accepts Text

semantic_text supports text. If you need embeddings for images, audio, video, or PDFs using a multimodal inference endpoint, look at the semantic field type with a compatible model. Do not send binaries or GeoJSON objects into semantic_text expecting it to understand all modalities automatically.

### 5.2. Declaring the Mapping

Example mapping using a specific inference endpoint:

```http
PUT /semantic_text_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "my-text-inference-endpoint",
        "chunking_settings": {
          "strategy": "sentence"
        }
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

inference_id is the endpoint used to generate representations at index time. When search_inference_id is omitted, this endpoint is also used to generate query representations. The endpoint name in the example is a placeholder; the endpoint must exist beforehand and have a matching task type.

### 5.3. Inference Endpoints and Models

semantic_text can use endpoints performing:

- sparse_embedding: generates sparse vectors, such as ELSER.
- text_embedding: generates dense vectors from text.
- embedding: other compatible endpoints.

The field type selects the internal representation based on the endpoint. With semantic_text, you do not need to manually declare dims or build vector fields as with manual dense_vector.

For English text, ELSER is Elastic's sparse retrieval option. For non-English text, Elastic documentation recommends multilingual E5; for example, the `.multilingual-e5-small-elasticsearch` endpoint uses the text_embedding task and produces dense vectors. Evaluate models on your actual language and domain, especially with Vietnamese, proper names, product codes, and specialized terminology.

### 5.4. Chunking Long Text

Inference endpoints have limits on text volume per call. semantic_text automatically splits long text into small passages (chunks), generates vectors for each chunk, and stores chunk start/end positions in the original text.

At query time, chunks are searched individually; the best-matching passage contributes to the document's score. This prevents long documents from being compressed into a single representation that loses important passages.

You can configure chunking_settings according to the endpoint's strategies, such as sentence or word, and adjust size/overlap where supported. Changing chunking settings does not automatically apply to already indexed documents; reindexing is required to regenerate chunks under the new configuration.

Do not disable chunking with strategy none if text can exceed the model's token limit. Some services may return errors or truncate inputs; verify the specific endpoint's behavior.

## 6. Querying Semantic Text

### 6.1. Using match Query

For semantic_text, the recommended query approach is match query:

```http
GET /semantic_text_006/_search
{
  "size": 5,
  "query": {
    "match": {
      "content": {
        "query": "Làm thế nào để giảm điện năng tiêu thụ của máy lạnh?"
      }
    }
  }
}
```

The match query accepts natural text and uses the inference endpoint attached to the field. Elasticsearch automatically selects the search method matching the vector representation:

- If the endpoint generates sparse embeddings, semantic search uses sparse retrieval.
- If the endpoint generates dense embeddings, the match query executes kNN search over dense vectors.

As a result, applications can keep query DSL simple even if the underlying vector type changes. Options specific to lexical search, such as analyzer or fuzziness, do not carry the same meaning on semantic_text because this field is not a standard lexical field.

### 6.2. Using sparse_vector Query Directly on semantic_text

When needing to customize sparse retrieval, you can use a sparse_vector query directly on a semantic_text field backed by a sparse inference model:

```http
GET /semantic_text_006/_search
{
  "size": 5,
  "query": {
    "sparse_vector": {
      "field": "content",
      "query": "How can I reduce electricity use from air conditioning?",
      "prune": true
    }
  }
}
```

This example is only valid when the content field is configured with a compatible sparse inference endpoint. If the field uses dense embeddings such as E5, use match query or kNN as appropriate; do not send sparse_vector queries to a dense field.

When the target field is semantic_text and the inference endpoint is already configured, Elasticsearch can infer the inference endpoint for sparse_vector queries. For regular sparse_vector fields, you must specify inference_id or pass a precomputed query_vector.

### 6.3. Do Not Confuse the Legacy semantic Query with semantic_text

A query type named semantic was previously used to search semantic/semantic_text fields. Current documentation does not recommend the semantic query for new projects; use match query for semantic_text. Legacy deployments may retain semantic queries during compatibility phases, though version-based migration should be planned.

### 6.4. Combining Lexical and Semantic Search

Semantic retrieval helps find similar meaning; lexical retrieval retains advantages for product codes, serial numbers, proper names, exact phrases, or must-match terms. Many systems use hybrid search:

- BM25/Query DSL handles exact terms and lexical content.
- Sparse/dense semantic retrieval finds semantically close content.
- Retriever fusion such as Reciprocal Rank Fusion (RRF) merges branch rankings.

Illustrative example combining lexical and semantic_text using bool:

```http
GET /semantic_text_006/_search
{
  "size": 10,
  "query": {
    "bool": {
      "should": [
        {
          "match": {
            "title": {
              "query": "máy lạnh tiết kiệm điện",
              "boost": 2
            }
          }
        },
        {
          "match": {
            "content": {
              "query": "cách giảm lượng điện tiêu thụ khi làm mát căn phòng"
            }
          }
        }
      ],
      "minimum_should_match": 1
    }
  }
}
```

The boost in the example is an experimental starting point, not a universal ratio for all datasets. When lexical and semantic scores have different scales, RRF or retriever fusion can be more stable than directly adding scores. Evaluate using a representative query set and relevance judgments.

## 7. Choosing a Model Based on Language and Data

Not every semantic model fits every language equally well:

| Model/endpoint type | Representation | Usage guidance |
|---|---|---|
| ELSER v2 | Sparse vector | Recommended by Elastic for English text and queries. |
| Multilingual E5 | Dense vector | Recommended by Elastic for non-English text and queries. |
| Jina or third-party endpoints | Dense or endpoint-supported type | Check model list, modalities, license, and endpoint compatibility. |
| Custom sparse model | Sparse vector | Use only when model supports sparse_embedding and fits language/domain. |

For Vietnamese content, do not assume ELSER is the best choice simply because it generates sparse vectors. ELSER is optimized for English; multilingual E5 is a better starting point for non-English semantic search. Test with real Vietnamese queries, with/without diacritics, proper names, product codes, and short/long questions.

If the application needs both Vietnamese and English, you can use an evaluated multilingual model or separate fields/indexes by model. Do not mix embeddings from incompatible models in the same vector space.

## 8. Prerequisites by Elasticsearch Version

Vector and inference features were introduced across multiple releases. Distinguish **cluster version**, **index creation version**, **field type version**, and **GA/beta status**.

### 8.1. Key Version Matrix

| Feature | Version milestone | Conditions to remember |
|---|---|---|
| Sparse embedding inference API | Available from 8.11 | Endpoint executes sparse_embedding task. |
| Inference endpoint using service elasticsearch | Available from 8.13 | Can automatically download/deploy ELSER or E5 built-in models via inference API. |
| sparse_vector field | Unavailable on indexes created in 8.0–8.10 | Create a new index on a supported version (8.11+) and reindex if an old index needs this field. |
| semantic_text | Introduced in 8.15 as beta | Check beta status and migration guidelines if indexes were created on beta releases. |
| semantic_text GA | 8.18 | From this milestone the field type is GA; representation in `_source` changed compared to beta. |
| semantic_text on legacy indexes | Unsupported on indexes created before 8.11 | Cluster upgrades do not automatically make old indexes compatible; create a new index and reindex. |

If running across multiple versions, read the API/mapping documentation for the exact target version. Do not copy mappings or queries from 9.x docs to an 8.x cluster without confirming parameters and endpoints exist.

### 8.2. Default Inference Endpoint Changes

When semantic_text omits inference_id, Elasticsearch may select a default endpoint based on deployment type and version. For example, on Elastic Cloud Hosted:

| Version/deployment | Default endpoint stated in current docs |
|---|---|
| 9.0–9.2 | .elser-2-elasticsearch |
| 9.3 | .elser-2-elastic |
| 9.4+ | .jina-embeddings-v5-text-small |
| Serverless | .jina-embeddings-v5-text-small |

These are examples for deployment types listed in documentation; self-managed, EIS, and other deployments may have their own default endpoints. Do not infer endpoints solely from version numbers.

If two indexes created on different versions both omit inference_id, they may use different models. This can lead to:

- Scores and rankings cannot be compared directly.
- Inference may have to run multiple times at query time per endpoint.
- Aliases, data stream rollovers, multi-index searches, or cross-cluster searches return unpredictable rankings.

ELSER and Jina can have very different score scales. An alerting system based on fixed _score thresholds may also break after a model change.

**Safe practice:** declare inference_id explicitly for new indexes; keep models compatible between index time and search time; verify endpoints before upgrades or rollovers; plan reindexing when changing models.

### 8.3. Compatibility Between Index Time and Search Time

semantic_text supports two endpoints:

- inference_id: endpoint generating representations when indexing documents.
- search_inference_id: endpoint generating query representations when searching.

If search_inference_id is omitted, inference_id is used for both. When using two separate endpoints, they must produce compatible vectors: the same underlying model and aligned representation space. Do not pair two models merely because both return dense vectors or share a task type.

For inference running on ML nodes, separate endpoints for ingest and search can help prevent indexing workloads from starving search resources. With Elastic Inference Service, documentation may not require splitting endpoints this way.

### 8.4. License, Privileges, and Model Deployment Capability

Declaring a semantic_text mapping is not necessarily blocked by license, yet inference operations typically require an appropriate license/subscription. If the deployment lacks permission for the Inference API or the model cannot deploy, indexing/reindexing/searching may fail.

Before deploying, verify:

- Appropriate license/subscription or trial for inference.
- Model availability for the deployment type and hardware.
- Inference endpoint is in ready state.
- Users have permissions to call APIs and access endpoints.
- ML/EIS resources are sufficient for ingest and query throughput.
- Model supports the language and input length of real data.

### 8.5. Limitations of semantic_text

Per current documentation, note:

- Accepts text only; multimodal content requires the semantic field and compatible endpoints.
- Not supported as elements inside a nested field.
- Does not support dynamic templates.
- Does not support Cross-Cluster Replication (CCR).
- Automatic chunking can create hidden nested documents; `_cat/indices` docs.count may exceed the count of indexed root documents. Use `_count` to count top-level documents.
- Changing chunking settings does not update old documents until reindexing.

### 8.6. Limitations of sparse_vector

- Accepts only positive values.
- No standard analyzers, sorting, or aggregations.
- Vectors are not returned in `_source` by default; can request via fields or enable storing vectors in `_source`.
- When rehydrating vectors from internal representation, values may lose precision; if preserving exact input for audit/round-trip is needed, consider configuring vector storage in `_source` at index creation.
- Partial updates with doc may merge token maps instead of replacing the entire sparse vector. To replace the whole vector, use a script update or reindex the document with a complete payload.

## 9. Comparing Sparse Vector and Semantic Text

| Criterion | Direct sparse_vector | semantic_text |
|---|---|---|
| Abstraction level | Low; application manages inference, mapping, and pipeline | High; Elasticsearch generates vectors and handles chunking |
| Stored data | Feature/token-weight pairs | Original text and internal embeddings |
| Model | Usually learned sparse model such as ELSER | Sparse or dense depending on inference endpoint |
| Indexing | Needs inference processor or app calling inference | Write text to field; Elasticsearch calls inference |
| Query | sparse_vector query | Usually match query; can use sparse_vector/kNN where appropriate |
| Chunking | Application designs itself or via pipeline | Automatic and configurable chunking |
| Granular control | High | Simpler, customizable endpoint and chunking |
| Language | Depends on sparse model | Depends on endpoint; E5 supports multilingual |
| Use when | Need control over token/vector pipeline or integrating existing systems | Need text semantic search with minimal manual setup |

Choose direct sparse_vector when the system already has a token-weight pipeline, needs explicit control over inference outputs, or must stay compatible with an existing sparse data structure. Choose semantic_text when the goal is semantic search on text and you want Elasticsearch to manage most of the embedding lifecycle.

## 10. REST API Practice: ELSER Sparse and Multilingual Semantic Text

The lab demonstrates two independent flows:

1. Manually creating sparse_vector using an ELSER inference endpoint and ingest pipeline.
2. Creating semantic_text using multilingual E5 to search Vietnamese content.

The lab uses dedicated index names with suffix 006. Run HEAD requests first; only create indexes if the names do not exist yet. If a name is already taken, pick another name and substitute it consistently across all requests. Endpoints/models require an appropriate license, corresponding ML nodes or EIS, and sufficient resources to deploy.

### Step 1 — Check the Environment

Confirm cluster version and node status:

```http
GET /
GET _nodes
```

Verify the cluster version supports sparse_vector and semantic_text. For old indexes created on 8.0–8.10, create a new index on a compatible version rather than trying to add sparse_vector to that index. If using semantic_text, the index must be created on 8.11 or later, and the field type requires cluster version 8.15+.

### Step 2 — Create an ELSER Inference Endpoint

Example for deployments using the Elasticsearch inference service and ML nodes:

```http
PUT _inference/sparse_embedding/lab-elser-006
{
  "service": "elasticsearch",
  "service_settings": {
    "num_allocations": 1,
    "num_threads": 1,
    "model_id": ".elser_model_2"
  }
}
```

Wait for model deployment to finish before proceeding. If the deployment uses Elastic Inference Service, use the endpoint/service supported for EIS instead of copying this ML node configuration verbatim.

### Step 3 — Create Sparse Mapping and Ingest Pipeline

Verify the index does not exist yet:

```http
HEAD /lab_sparse_006
```

If the index does not exist, create the mapping:

```http
PUT /lab_sparse_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "text"
      },
      "content_tokens": {
        "type": "sparse_vector"
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

Create the pipeline:

```http
PUT _ingest/pipeline/lab-elser-pipeline-006
{
  "description": "Create sparse tokens for lab documents",
  "processors": [
    {
      "inference": {
        "model_id": "lab-elser-006",
        "input_output": [
          {
            "input_field": "content",
            "output_field": "content_tokens"
          }
        ]
      }
    }
  ]
}
```

### Step 4 — Index Three English Documents

ELSER is recommended by Elastic for English, so demo data uses English to make results easy to interpret:

```http
POST /lab_sparse_006/_doc/1?pipeline=lab-elser-pipeline-006&refresh=wait_for
{
  "title": "Vehicle brake maintenance",
  "content": "Inspect brake pads regularly and replace worn components to keep a vehicle safe.",
  "category": "automotive"
}

POST /lab_sparse_006/_doc/2?pipeline=lab-elser-pipeline-006&refresh=wait_for
{
  "title": "Reducing household electricity use",
  "content": "Improve home energy efficiency by insulating rooms, choosing efficient appliances, and managing air conditioning.",
  "category": "energy"
}

POST /lab_sparse_006/_doc/3?pipeline=lab-elser-pipeline-006&refresh=wait_for
{
  "title": "Healthy sleep habits",
  "content": "A consistent sleep schedule and a quiet dark bedroom can improve sleep quality.",
  "category": "health"
}
```

The pipeline generates content_tokens before saving the documents. If inference times out or the model is not ready, check endpoint status and the ingest response.

### Step 5 — Search Sparse by Meaning

Query using phrasing different from the indexed content:

```http
GET /lab_sparse_006/_search
{
  "size": 5,
  "query": {
    "sparse_vector": {
      "field": "content_tokens",
      "inference_id": "lab-elser-006",
      "query": "How do I make my car safer when driving?"
    }
  }
}
```

The document on brake maintenance should rank high even though the query does not contain the exact phrase “brake pads”. Inspect _score and original content to understand why the model judged the document relevant.

### Step 6 — Create a Multilingual E5 Inference Endpoint

For Vietnamese data, use multilingual E5:

```http
PUT _inference/text_embedding/lab-e5-006
{
  "service": "elasticsearch",
  "service_settings": {
    "num_allocations": 1,
    "num_threads": 1,
    "model_id": ".multilingual-e5-small"
  }
}
```

Wait for the endpoint to be ready. If the deployment does not support service elasticsearch or lacks a suitable ML node, pick another multilingual inference endpoint supported by your deployment.

### Step 7 — Create the semantic_text Index

Verify the index does not exist yet:

```http
HEAD /lab_semantic_text_006
```

If the index does not exist:

```http
PUT /lab_semantic_text_006
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "lab-e5-006",
        "chunking_settings": {
          "strategy": "sentence"
        }
      },
      "category": {
        "type": "keyword"
      }
    }
  }
}
```

This index uses an explicit E5 endpoint, avoiding reliance on a default inference endpoint that could change across versions/deployments.

### Step 8 — Index Vietnamese Documents

```http
POST /lab_semantic_text_006/_doc/1?refresh=wait_for
{
  "title": "Tiết kiệm điện khi sử dụng máy lạnh",
  "content": "Để giảm điện năng tiêu thụ, hãy đặt nhiệt độ hợp lý, vệ sinh lưới lọc định kỳ, đóng kín cửa và chọn máy có hiệu suất năng lượng cao.",
  "category": "gia-dung"
}

POST /lab_semantic_text_006/_doc/2?refresh=wait_for
{
  "title": "Bảo dưỡng hệ thống phanh ô tô",
  "content": "Kiểm tra má phanh, đĩa phanh và dầu phanh theo lịch bảo dưỡng. Thay thế linh kiện mòn để bảo đảm an toàn khi vận hành xe.",
  "category": "oto"
}

POST /lab_semantic_text_006/_doc/3?refresh=wait_for
{
  "title": "Cải thiện chất lượng giấc ngủ",
  "content": "Duy trì giờ ngủ ổn định, giảm ánh sáng trong phòng và hạn chế caffeine vào buổi tối để ngủ ngon hơn.",
  "category": "suc-khoe"
}
```

Elasticsearch calls the inference endpoint and generates embeddings at index time. If content is long, semantic_text can split it into multiple chunks according to chunking settings.

### Step 9 — Query semantic_text Using match

```http
GET /lab_semantic_text_006/_search
{
  "size": 5,
  "query": {
    "match": {
      "content": {
        "query": "Làm thế nào để hóa đơn tiền điện thấp hơn khi dùng điều hòa?"
      }
    }
  }
}
```

The query uses different wording from the document “Tiết kiệm điện khi sử dụng máy lạnh”. Inspect returned documents and rankings to evaluate semantic retrieval.

### Step 10 — Check Mapping and Document Counts

```http
GET /lab_sparse_006/_mapping
GET /lab_semantic_text_006/_mapping
GET /lab_sparse_006/_count
GET /lab_semantic_text_006/_count
```

With semantic_text, `_cat/indices` docs.count can be higher than the top-level document count because chunks are stored as hidden nested documents. Use `_count` to count root documents.

### Step 11 — Clean Up Lab Resources

Delete only after confirming the indexes and pipeline are lab resources:

```http
DELETE /lab_sparse_006
DELETE /lab_semantic_text_006
DELETE _ingest/pipeline/lab-elser-pipeline-006
```

After deleting indexes referencing the endpoints and confirming no shared workload uses them, you can delete the lab endpoints:

```http
DELETE _inference/sparse_embedding/lab-elser-006
DELETE _inference/text_embedding/lab-e5-006
```

Do not delete endpoints shared by other applications, do not use wildcards, and do not delete data directories/Docker volumes to clean up a lesson.

## 11. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| sparse_vector mapping rejected on old index | Index was created in version range 8.0–8.10 | Create a new index on a supported version and reindex documents. |
| Cannot create semantic_text | Cluster or index does not meet version requirements | Check cluster version, index creation version, and GA/beta status. |
| semantic_text indexing fails | Inference endpoint not ready or insufficient license | Check endpoint state, permissions, and subscription. |
| Inference returns model unavailable error | Model not downloaded/deployed or insufficient ML resources | Wait for deployment to finish, check ML nodes/EIS and capacity. |
| Sparse query returns 0 results | Query endpoint uses a different model than index time | Use the right inference_id or a compatible endpoint. |
| Poor Vietnamese results | Used a model optimized for English | Evaluate a multilingual model such as E5 on real Vietnamese queries. |
| Semantic scores across indexes cannot be compared | Indexes use different models or default endpoints | Declare inference_id explicitly, standardize models, and re-evaluate ranking. |
| Queries slow during concurrent indexing | Inference endpoint shares resources for ingest and search | Consider a separate search_inference_id or scale capacity; re-measure latency. |
| Long text misses important passages | Unsuitable chunking or truncated input | Check is_truncated, chunking settings, and reindex after changes. |
| `_source` lacks sparse vector | Vectors excluded from `_source` by default | Use `fields` to read or configure `index.mapping.exclude_source_vectors` at index creation if raw vectors must be kept. |
| Sparse vector has negative values | Payload incompatible with field type | Use positive feature weights produced by an inference model. |
| Partial update leaves stale tokens behind | Sparse vector merges objects on doc updates | Use a script to replace the entire vector or reindex the document. |
| `_cat/indices` reports more documents than expected | semantic_text creates hidden nested documents for chunks | Use `_count` to count root documents. |
| Field created yet query does not work | Incompatible query type or field representation | Use sparse_vector for sparse fields; match for semantic_text; kNN for dense vectors per use case. |

## 12. Implementation Checklist

### Model and Language

1. Does the model fit the language and domain of the documents?
2. Have ELSER and multilingual E5 been compared on real queries?
3. Do index-time and search-time endpoints share the same representation space?
4. Does the model have input limits, truncation, or chunking needing handling?
5. Is the model supported on your deployment and subscription?

### Mapping and Ingest

1. Was the index created on a version supporting the field type?
2. Is keeping original text fields needed for display, lexical search, or highlighting?
3. For sparse_vector, does the inference pipeline output to the right field with the right model?
4. Are inference errors, timeouts, retries, and is_truncated monitored?
5. Does chunking fit document length and passage structure?
6. Is storing raw vectors in `_source` needed for auditing or reindexing?

### Search and Relevance

1. Does the query use the right field type and query type?
2. Is match query used for semantic_text as recommended?
3. Does lexical search need to be combined with semantic retrieval?
4. Are recall, MRR/NDCG, and latency benchmarked on a representative query set?
5. Were score scales evaluated before merging results from multiple models?
6. Does token pruning hurt recall?

### Operations and Upgrades

1. Is inference_id explicitly declared to avoid default changes?
2. Are endpoints/models verified after upgrades or rollovers?
3. Is there a reindex plan when changing models or chunking?
4. Are CCR, nested fields, and dynamic templates compatibility checked if using semantic_text?
5. Is there capacity for concurrent inference during ingest and search?

## 13. Reinforcement Exercises

1. **Sparse representation:** create a mock sparse vector with five features and weights. Calculate the intuitive score when a query shares only three features with the document.
2. **ELSER pipeline:** create an inference endpoint, sparse_vector mapping, and inference ingest pipeline. Verify the tokens field is generated upon indexing.
3. **Model consistency:** index documents using one endpoint, then try querying with a different endpoint. Explain why models must remain compatible.
4. **Token pruning:** run queries with and without pruning. Compare token counts, latency, and ranking on the same query set.
5. **Semantic text:** create a semantic_text field using a multilingual E5 endpoint. Index several Vietnamese passages and query with different phrasing.
6. **Chunking:** index long documents with sentence chunking, then change chunking settings. Explain why reindexing is needed to apply the new configuration.
7. **Version compatibility:** simulate an upgrade plan for an index created on 8.10 to a newer cluster. Identify which indexes need reindexing before adding sparse_vector or semantic_text.
8. **Default endpoints:** compare a mapping without inference_id against one explicitly declaring the endpoint. Evaluate the risk when an alias points to indexes created across multiple versions.
9. **Hybrid search:** combine lexical match on title with semantic match on content. Adjust boosts or test RRF and record the differences.
10. **Language evaluation:** create Vietnamese queries with diacritics, without diacritics, abbreviations, and product codes. Compare ELSER and multilingual E5 on the same judgments set.

**Completion criteria:** learners distinguish sparse_vector and semantic_text, build an ELSER sparse pipeline independently, configure semantic_text with compatible inference endpoints, choose proper queries, explain version/model/license constraints, and establish a relevance evaluation plan prior to deployment.

## 14. Official References

- [Elastic — Sparse vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/sparse-vector)
- [Elastic — Sparse vector query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-sparse-vector-query)
- [Elastic — Semantic text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text)
- [Elastic — Semantic text field reference](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-reference)
- [Elastic — Set up and configure semantic_text](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-setup-configuration)
- [Elastic — Search and retrieve semantic_text fields](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-search-retrieval)
- [Elastic — Create an Elasticsearch inference endpoint](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-inference-put-elasticsearch)
- [Elastic — Create an ELSER inference endpoint](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-inference-put-elser)
- [Elastic — ELSER model](https://www.elastic.co/docs/explore-analyze/machine-learning/nlp/ml-nlp-elser)
- [Elastic — E5 model](https://www.elastic.co/docs/explore-analyze/machine-learning/nlp/ml-nlp-e5)
- [Elastic — Elasticsearch 8.18 release notes](https://www.elastic.co/guide/en/elasticsearch/reference/8.19/release-notes-8.18.0.html)

Limits and default endpoints may vary by version and deployment type. Always verify documentation matching your cluster version, use explicit inference_ids, check license/model availability, and benchmark on real data before taking semantic search to production.
