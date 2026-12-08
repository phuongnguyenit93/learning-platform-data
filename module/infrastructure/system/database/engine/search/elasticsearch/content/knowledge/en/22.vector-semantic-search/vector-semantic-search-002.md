# Embeddings, Inference Models, and Vector Compatibility

## 1. Context and Objectives

Keyword search works well when users enter words close to the stored content. In practice, however, the same intent can be expressed in many ways: “compact coffee maker”, “mini espresso machine”, or “coffee brewing device for a small kitchen”. Lexical search can miss results when the words differ; semantic search uses embeddings to represent content as vectors, then finds vectors that are close in numeric space.

Embeddings are only useful when vectors are generated and compared under a compatibility contract. A 768-dimensional vector from model A cannot automatically be meaningfully compared with a 768-dimensional vector from model B just because they have the same number of dimensions. The model, revision, tokenizer, preprocessing, input role, chunking method, and similarity metric can all affect the results.

This lesson focuses on three interconnected parts:

- **Embeddings:** how text or content is converted into a sequence of numbers, and how dense vectors and sparse vectors differ.
- **Inference models:** where the model is deployed, how an endpoint receives input and returns embeddings, and whether inference runs at ingest or search time.
- **Compatibility:** the conditions for document vectors and query vectors to reside in the same representation space, and how to manage versioning and migration when changing models.

This lesson belongs to the **Vector and Semantic Search** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module guides indexing, full-text search, and document analysis, from mapping, analyzers, Query DSL, and relevance scoring to aggregations and vector search; while practicing shard administration, query optimization, security, backup, and Java/Spring Data Elasticsearch integration.

After this lesson, you can:

1. Explain embeddings, vector space, dimensions, and similarity.
2. Distinguish dense embeddings, sparse embeddings, and multimodal embeddings.
3. Describe the tokenization, encoder, pooling, and normalization steps at a conceptual level.
4. Distinguish between a model, a model deployment, and an inference endpoint.
5. Choose where to run inference: in the application, in an ingest pipeline, or at query time.
6. Define the compatibility contract between document embeddings and query embeddings.
7. Configure dense_vector, semantic_text, or semantic fields according to Elasticsearch and model capabilities.
8. Plan model version upgrades without mixing vectors from different spaces.
9. Evaluate semantic retrieval quality using an appropriate query set and metrics.

> **Scope:** Examples use the Elasticsearch REST API and Kibana Dev Tools Console. Specific endpoints and models depend on the Elastic Stack version, license, deployment, and provider. The lab uses an illustrative endpoint with version conditions; if your environment does not support that model, substitute a compatible inference endpoint configured by your administrator.

## 2. What Is an Embedding?

### 2.1. From Content to Vector

An embedding model takes an input such as a sentence, paragraph, image, or multimodal content and converts it into a numeric vector with a fixed number of dimensions. Illustrative example:

~~~json
{
  "text": "Máy pha cà phê nhỏ gọn cho căn bếp",
  "embedding": [0.12, -0.08, 0.31, 0.44, -0.17]
}
~~~

The 5-dimensional vector in the example is solely to illustrate structure. Real models typically produce vectors with hundreds or thousands of dimensions. Each dimension is not a directly readable label such as “coffee”, “size”, or “price”; meaning is distributed across the entire learned vector.

Two pieces of content that are semantically close tend to produce vectors that are close under the metric the model was trained to support. For instance, the query “small espresso brewer” might be close to the description “mini coffee maker” even though the two sentences do not use the exact same words.

An embedding is not a translation of text into a unique identifier. It is a numeric representation serving a specific task, influenced by training data, architecture, tokenizer, input instructions, and how the model is used.

### 2.2. Vector Space and Dimensions

A vector with dims = 5 is a point in a 5-dimensional space. Each document is represented as a point; the query is also converted into a point. Vector search ranks documents by similarity or distance between two points.

Several principles:

- All vectors in the same dense_vector field must have the same number of dimensions.
- The query vector must have dimensions matching the field being searched.
- Coordinate order is meaningful; vectors must not be arbitrarily permuted or truncated.
- A vector space is defined by the model and how the model receives input, not merely by the number of dimensions.
- Two vectors with the same dimensions can still belong to two different spaces and cannot be directly compared semantically.

A larger number of dimensions does not automatically mean better quality. It can increase storage size, inference cost, RAM, index build cost, and latency. Choose the model/dimensions based on retrieval quality measured on real data.

### 2.3. Dense Embeddings and Sparse Embeddings

| Characteristic | Dense embedding | Sparse embedding |
|---|---|---|
| Representation | Fixed-length numeric array | Set of token/feature and weight pairs, usually most positions are 0 |
| Focus | Semantic relationships distributed across the vector | Weights on activated tokens or features |
| Querying | kNN, vector similarity | Sparse retrieval or inverted-index style scoring |
| Common fields | dense_vector | sparse_vector or self-managed semantic field |
| Example model | Dense text embedding model | Learned sparse model such as ELSER |

Dense vectors typically use nearest-neighbor search to retrieve points close to the query. Sparse embeddings assign weights to tokens/features, allowing matching of related expressions even when tokens differ thanks to semantic expansion learned by the model.

Do not assume every semantic model produces dense vectors. The inference endpoint determines the representation type and appropriate field. With semantic_text, Elasticsearch can choose to store dense or sparse vectors depending on the endpoint and configuration.

### 2.4. Text Embeddings and Multimodal Embeddings

Text embeddings represent text. Multimodal embeddings can map text, images, audio, video, or documents into a shared representation space if the model is trained to support those modalities.

Examples:

- A user enters the description “blue chair with wooden legs”; the system finds corresponding product images.
- A user provides an image; the system finds similar images or descriptions.
- A user searches inside a PDF document that has been converted into an input supported by the model.

A text-only model does not automatically understand images or audio. You must verify the input modalities supported by the endpoint and how data is packaged before sending inference requests.

## 3. Embedding Models and the Input Path

### 3.1. Conceptual Steps

A text embedding model typically processes content through the following steps:

1. **Input preparation:** clean or normalize content according to chosen rules.
2. **Tokenization:** convert the string into token IDs understood by the model.
3. **Encoder:** a neural network, usually Transformer-based, produces hidden representations for tokens.
4. **Pooling or projection:** combine representations into a sentence/passage-level vector; the method depends on the model.
5. **Normalization or quantization:** normalize vector length or convert to another representation type if required by the model/pipeline.
6. **Return result:** the endpoint returns the embedding along with metadata or an inference error.

This is a general description. Not all models use the same pooling, normalization, or output format. Applications should not apply additional processing steps on their own if the model already specifies that behavior.

### 3.2. Tokenizer, Input Limits, and Truncation

Models typically limit input by tokens, not character count. Two passages with the same number of characters can have different token counts, especially with source code, URLs, accented Vietnamese, compound words, symbols, or multilingual content.

When input exceeds the limit:

- The provider may reject the request.
- The model or endpoint may truncate the excess portion (truncation).
- The system can split the content into multiple chunks and generate embeddings for each part.

Silent truncation can drop the end of a document, where conclusions or critical details reside. Check token limits, endpoint responses, and truncation policies. For long documents, design intentional chunking and maintain links back to the parent document.

### 3.3. Pooling and a Single Vector Representing a Passage

An encoder can return representations for each token. Pooling turns that sequence of representations into a single vector representing the sentence or passage. Some models use a special token, while others use mean pooling or a dedicated projection head.

Therefore, do not take arbitrary hidden states from a language model and treat them as equivalent to embeddings specialized for retrieval. Use the proper embedding model and vector generation method published by the model/provider.

### 3.4. Normalization and Metrics

Some models output vectors already normalized to length 1; others do not. The similarity calculation must align with how the model produces vectors:

- **Cosine similarity:** compares the angle between two vectors; less dependent on vector magnitude. Elasticsearch normalizes vectors when indexing a dense vector field with cosine similarity.
- **Dot product:** scalar product. For float dense vectors, this configuration requires both document vectors and query vectors to be normalized to unit length.
- **L2 norm:** based on Euclidean distance; closer points have smaller distances.
- **Max inner product:** preserves the influence of vector magnitude; suitable when the model is designed to use inner product.

Do not normalize vectors or change similarity on your own just because you saw an example online. Follow the model's guidelines and the mapping. In particular, a zero vector has no defined cosine similarity.

### 3.5. Asymmetric Retrieval: Query and Document Can Have Different Roles

Some embedding models are trained for asymmetric retrieval: document and query have different roles. The model may support task-specific adapters, prefixes, or distinct input types for each role.

For example, a text embedding endpoint may accept:

~~~http
POST /_inference/text_embedding/my-text-embedding-endpoint
{
  "input": "Máy pha cà phê nhỏ gọn cho gia đình",
  "input_type": "INGEST"
}
~~~

When generating a vector for a search query, the model may require input_type SEARCH:

~~~http
POST /_inference/text_embedding/my-text-embedding-endpoint
{
  "input": "Thiết bị espresso mini cho căn bếp nhỏ",
  "input_type": "SEARCH"
}
~~~

These two input types still use the same endpoint/model, yet represent two roles supported by the model. Not every service supports every input type; check the provider documentation. If the model requires prefixes such as query: and passage:, apply them accurately and consistently with the model's instructions.

### 3.6. Vietnamese and Multilingual Data

A multilingual model does not imply equal quality across all languages or all business domains. You must test on Vietnamese queries with diacritics, without diacritics, abbreviations, proper names, product codes, and mixed Vietnamese-English sentences.

A good test set should include variations:

- Same meaning with different words: “máy pha cà phê” and “máy pha espresso”.
- With/without diacritics: “ca phe” and “cà phê”.
- Short keyword queries and long phrasing.
- Product names, model numbers, SKU codes.
- Negation or constraints: “không dùng viên nén”, “dưới 2 triệu”.

Embeddings may be strong on semantics yet weak on exact identifiers. It is often best to combine lexical search for codes, proper names, or exact phrases with semantic retrieval for intent and natural phrasing.

## 4. Inference Models and Inference Endpoints

### 4.1. Distinguishing Model, Deployment, and Endpoint

These three concepts are related but not identical:

- **Model:** the trained artifact and configuration, including architecture, weights, tokenizer, dimensions, task, and input limits.
- **Deployment/runtime:** the compute resources running the model, such as Elasticsearch ML nodes, a provider's GPU service, or a self-hosted server.
- **Inference endpoint:** an interface with an ID and task type for the application/Elasticsearch to send input and receive embeddings or inference results.

An endpoint is not the model weights. It routes requests to a specific model/runtime and carries configurations such as service, model ID, task settings, and provider credentials.

### 4.2. Ways to Operate Inference

| Approach | Where embeddings are generated | Advantages | What needs to be managed |
|---|---|---|---|
| Application calls model directly | Application backend or worker | Full pipeline control, easy integration across multiple systems | SDK, batching, retries, versioning, and model synchronization |
| Elasticsearch Inference API with model on ML node | Cluster's ML deployment | Managed close to the index, no need to call provider from the app | ML nodes, model deployment, resources, and permissions |
| Elastic Inference Service or managed endpoint | Managed inference infrastructure | Reduces model operations work | License, version, quota, cost, and network |
| External inference endpoint | External provider or dedicated server | Flexibility in choosing models and infrastructure | API keys, network latency, outbound data, and SLAs |

The Elasticsearch Inference API provides a unified endpoint for multiple tasks such as text_embedding, sparse_embedding, embedding, rerank, or completion depending on version and service. The endpoint task type must match the field/query being used.

### 4.3. Ingest-Time Inference

At ingest time, the system generates embeddings when documents enter the index:

1. Backend sends a document or a pipeline receives a document.
2. Inference endpoint generates the embedding.
3. Elasticsearch stores the text along with the vector, or stores via a semantic field.
4. Search time only needs to generate an embedding for the query and find nearest vectors.

The advantage is that a document only needs to be embedded upon creation or update, fitting datasets that change infrequently and are queried heavily. Inference cost shifts to ingestion, so bulk indexing can be slower and requires controlling batching, concurrency, and retries.

### 4.4. Search-Time Inference

At search time, the query is converted into an embedding right when the user searches. This vector must be compatible with stored document vectors. If using semantic_text or a semantic field, a semantic query can invoke the inference endpoint declared in the mapping.

Search-time inference relieves the application from manually generating query vectors, but increases latency and introduces endpoint dependency. If the endpoint is unavailable, semantic queries may fail even though document vectors are already indexed.

### 4.5. Same Endpoint or Separate Ingest/Search Endpoints?

By default, one inference endpoint can be used for both ingest and search. Some models or deployments require separate endpoints for the two roles, for example to configure different input_types or inference resources.

If separating endpoints, the two endpoints must produce compatible embeddings. Matching dimensions alone is not enough; they need the same underlying model or a model/task pair designed by the vendor to be compatible, along with the same metric, normalization, element type, and preprocessing rules.

### 4.6. Access Permissions and Data Sent to Inference Providers

An inference endpoint can run inside the cluster or send content to an external service. Before choosing a provider, confirm where data is processed, data residency, retention, encryption, SLAs, and terms of use. Do not send fields containing personal or confidential information without proper authorization and safeguards.

- Store API keys in secure settings/secret managers or Elasticsearch-supported credential mechanisms.
- Grant permissions to create/manage endpoints and invoke inference following least privilege.
- Do not place API keys in mappings, documents, Git, or logs.
- Restrict which fields are sent to the model; exclude data unnecessary for retrieval.
- Log model ID, endpoint ID, latency, and errors; avoid logging sensitive raw text.
- Apply tenant/ACL filters at the search layer. Embeddings do not replace authorization.

## 5. Vector Compatibility Contract

### 5.1. Same Dimensions Are Not Enough

Suppose model A and model B both output 768-dimensional vectors. That only proves the two outputs have the same length. It does not prove:

- That the same coordinates carry the same meaning.
- The same tokenization and pooling.
- The same training data or retrieval objective.
- The same normalization or scale.
- The same handling of queries and documents.
- The same modality or content chunking method.

A query vector from model B compared against a document vector from model A may produce mathematically valid scores, yet the ranking has no semantic meaning. Elasticsearch cannot automatically infer which model generated a manually indexed numeric array.

### 5.2. Components of the Compatibility Contract

| Component | What must match or be compatible | Consequence if mismatched |
|---|---|---|
| Underlying model | Same model or vendor-verified compatible model pair | Vectors belong to different spaces |
| Model revision | Same weights/tokenizer version or a version guaranteed compatible | Ranking shifts after an update |
| Dimensions | Same number of dimensions | Queries may be rejected or cannot be assigned to the field |
| Task/input type | Same ingest/search rules required by the model | Query and document are encoded for different objectives |
| Tokenizer and preprocessing | Consistent normalization, language, prefix, and character rules | Same content may produce different representations |
| Pooling and normalization | Follows the same model specification | Similarity scores and ranking are skewed |
| Similarity metric | Metric suitable for the model and vector encoding | Ranking does not reflect training objective |
| Element type/quantization | Supported storage configuration with evaluated quality | Precision loss or wrong data type |
| Chunking | Compatible strategy, size, and overlap | Vectors represent different spans of content |
| Modality | Same modality or shared multimodal space designed by the model | Text/image/audio cannot be arbitrarily compared |

Record this contract in deployment configurations or a model registry document. At a minimum, track model ID, revision, inference endpoint ID, task type, dimensions, similarity, element type, preprocessing/chunking version, and effective date.

### 5.3. Same Model with Different Input Roles Can Still Be Compatible

Some retrieval models are designed to encode queries and passages via two different branches or task adapters. In that case, query and document vectors do not necessarily come from identical request settings; they are compatible because the model was trained to compare these two roles.

Do not arbitrarily switch SEARCH to INGEST or drop a prefix just to make a request run. Follow the model's convention. If the model requires separate endpoints for query and document, configure both endpoints within the same contract and verify they belong to the same compatible model set.

### 5.4. Do Not Mix Different Models in One Field or Alias

Suppose an old index uses model A and a new index uses model B, yet both have 768 dimensions. If an alias points to both indexes and queries are embedded with model B, Elasticsearch can compare query vectors against document vectors from A and B. Results can be skewed without the request throwing an error.

This issue can also occur when:

- Data stream rollover creates a new backing index after a version upgrade.
- An alias points to indexes created at different times.
- Multi-index search or cross-cluster search.
- The default inference endpoint changes across versions/deployments.
- The query-time endpoint differs from the ingest-time endpoint without compatibility guarantees.

The prevention is to explicitly declare inference endpoints, track model settings per index, and avoid merging results from incompatible embedding spaces. Do not treat field names or dimension counts as sufficient proof.

### 5.5. Changing Models Requires Regenerating Document Embeddings

When changing models, you generally need to regenerate embeddings for all documents using the new model. You cannot turn vector A into vector B by changing the mapping or renaming an endpoint.

Safe procedure:

1. Create the new endpoint/model revision and record the contract.
2. Create a target field or index dedicated to the new vectors.
3. Re-embed all documents using the new model, preserving source IDs and metadata.
4. Generate query embeddings using the new endpoint.
5. Evaluate retrieval on a fixed test set and compare against the old model.
6. Run shadow queries or dual-read to inspect real-world results.
7. Switch the alias or traffic to the new index once criteria are met.
8. Keep a rollback path during the observation period; only clean up the old index per operational procedures.

If the new model only changes quantization or storage type while the underlying embeddings remain compatible, there may be options to update mappings/re-read data depending on field type and version. However, you must check official documentation, test on a staging index, and benchmark; never infer compatibility solely from dimensions.

### 5.6. Chunking and Storing Embeddings

### 5.6.1. Why Is Chunking Needed?

Embedding models have input limits, and a single vector for an overly long document can lose local details. For example, a product manual contains specifications, maintenance instructions, warranty, and usage conditions. A single representative vector can blur the specific piece of information the query is asking about.

Chunking splits a document into smaller passages, generates embeddings for each passage, and preserves links to the parent document. At search time, the system finds matching chunks and then displays the passage or parent document.

### 5.6.2. Chunk Size and Overlap

Chunks that are too large may contain multiple unrelated topics; chunks that are too small may lose context. Overlap helps preserve sentences or ideas bridging two chunks, but increases vector count, storage, and inference cost.

| Decision | If too low/small | If too high/large |
|---|---|---|
| Chunk size | Lacks context, fragmented pieces | Mixes multiple topics, increases latency |
| Overlap | May sever relationships between two passages | Duplicates content and increases vector count |
| Chunks/document | Insufficient coverage of the document | Increases indexing and search cost |
| Token limit | Truncates important content | Wastes resources and inference time |

Do not choose chunk size solely by character count. Tokenization varies across models; check the endpoint's token limits and chunking guidelines. With semantic_text, Elasticsearch can automatically chunk according to endpoint configuration or chunking_settings. With self-managed dense_vector, the application must split chunks itself and store metadata.

### 5.6.3. Metadata to Keep with Chunks

Each chunk should be traceable back to the source document. Commonly needed fields:

- Parent document ID and chunk ID.
- Chunk order or start/end offsets.
- Tenant, access permissions, source, and update timestamp.
- Content/preprocessing/chunking version.
- Inference model contract used to generate the embedding.

When the parent document changes, determine which chunks are regenerated and delete old chunks. If you only index new chunks without cleaning up stale ones, search results may contain outdated content.

### 5.6.4. Chunking Is Part of the Model Contract

Two pipelines using the same model yet splitting content differently can produce different vector sets. One embeds the entire document; the other embeds 200-token passages with a 30-token overlap. Search results are no longer equivalent.

Therefore, version the chunking strategy alongside the model, tokenizer, and preprocessing. When changing chunking, re-evaluate retrieval and plan a re-index similar to changing models.

### 5.7. Model Versioning and Migration

### 5.7.1. Why Is Model Version Part of the Data?

Vectors are derived data from source documents. When the model or preprocessing changes, old vectors do not update automatically. The index can continue searching normally, yet ranking changes when query vectors are generated by a new model.

Changes that must be treated as migrations:

- Changing model ID or revision.
- Changing tokenizer, pooling, or task adapter.
- Changing input_type/prefix for query or document.
- Changing normalization or similarity metric.
- Changing dimensions or element type.
- Changing chunking/preprocessing.
- Default endpoint changing after an Elastic Stack upgrade.

Specifically, the default endpoint of semantic_text can change by version or deployment. Declaring inference_id explicitly prevents a new index from silently using a different model than an old index.

### 5.7.2. Blue-Green Re-Embedding

A safe strategy is creating a new index for the new model:

~~~text
products-v1  -- model A --> alias products-search
       |
       | re-embed source documents
       v
products-v2  -- model B --> validation
       |
       | switch alias after evaluation
       v
alias products-search --> products-v2
~~~

Steps:

1. Record the current model contract and snapshot source data.
2. Create a new inference endpoint with the selected model revision.
3. Create a new index with the corresponding mapping and semantic fields.
4. Re-index/re-embed all source documents into the new index.
5. Compare document count, vector count, missing rate, and inference errors.
6. Run a standard query set on both indexes, evaluating relevance and latency.
7. Switch the alias once criteria are met; monitor errors and ranking after cutover.
8. Keep the old index for rollback for a defined period.

If using semantic_text, create the new index with an explicit inference_id so the new model is pinned. If using dense_vector, ensure the application generates both document and query vectors using the same contract.

### 5.7.3. Do Not Change inference_id Without Checking Compatibility

Some semantic fields allow changing the inference endpoint in the mapping when the field has no data yet or the new endpoint produces compatible outputs. Compatibility conditions typically include the same underlying model, dimensions, similarity, and element type. With semantic_text, update rules may depend on Stack version and field state.

If the new endpoint is incompatible, create a new index/field and re-embed. Do not force new vectors into an old field just because the mapping still accepts the dimensions.

### 5.7.4. Multiple Indexes Under One Alias

When an alias points to multiple indexes, all simultaneously queried indexes must use compatible embedding spaces for the semantic field being searched. If old and new indexes use different models:

- The query may undergo inference multiple times per endpoint.
- Latency and inference cost increase.
- Ranking may become inconsistent across indexes.
- Score thresholds or alerts based on raw _score may no longer be valid.

If you need to keep two models side by side for comparison, query each index/field separately, evaluate independently, or use a result combination layer with clear calibration. Do not mix raw scores from two models assuming they share the same scale.

### 5.8. Evaluating Embedding and Semantic Retrieval Quality

### 5.8.1. Building a Query Set with Ground Truth

Select a set of queries representative of real users. For each query, record the documents or chunks judged relevant, optionally using graded relevance levels:

- 0: not relevant.
- 1: partially relevant.
- 2: relevant.
- 3: highly relevant, directly answers intent.

The test set should include Vietnamese with and without diacritics, synonyms, long/short phrasing, typos, proper names, SKUs, queries with negation, and multilingual queries if the product supports them.

Do not evaluate a model using only a few examples that “look right”. Keep a fixed test set to compare models, chunking, and preprocessing.

### 5.8.2. Retrieval Metrics

| Metric | Question | Interpretation |
|---|---|---|
| Recall@k | How many relevant documents are in the top k? | Measures ability not to miss results |
| Precision@k | How many of the top k results are relevant? | Measures cleanliness of top results |
| MRR | At what position does the first relevant result appear? | Prioritizes finding a good result early |
| nDCG@k | Are relevant results ordered by relevance grade? | Evaluates ranking with graded relevance |
| Latency p50/p95 | How long does the user wait? | Evaluates user experience and tail latency |

Recall@k and precision@k use appropriate relevance labels. MRR focuses on the rank of the first relevant result. nDCG is useful when relevance has multiple levels rather than just relevant/not relevant.

### 5.8.3. Fair Model Comparison

When benchmarking models A and B:

- Use the same source snapshot and the same query set.
- Apply the same ACL/filters and document exclusion rules.
- Use equivalent chunking or explicitly note differences.
- Ensure query vectors are generated by the model corresponding to the document vectors.
- Measure quality, indexing throughput, inference latency, search latency, storage, and memory.
- Run enough queries to reduce the impact of a few random cases.

If you change the model, chunk size, similarity, and query template simultaneously, it will be hard to tell which factor caused the change.

### 5.8.4. Semantic and Lexical Search Can Complement Each Other

Semantic search excels at meaning and phrasing; lexical search is useful for exact phrases, SKUs, proper names, model numbers, and rare words. A practical system often combines both branches:

1. Run lexical retrieval to capture term matches.
2. Run semantic retrieval to capture semantically close results.
3. Merge candidates with an appropriate strategy, such as reciprocal rank fusion or a calibrated ranking model.
4. Evaluate top results using Recall@k, nDCG, and user evaluation.

Do not directly add BM25 scores and cosine similarities without normalization/calibration. The two scores have different scales and semantics.

### 5.9. Storing Model Metadata

Metadata helps trace why two indexes might rank differently. It can be stored in index settings, mapping _meta, deployment catalogs, or a model registry:

~~~json
{
  "embedding_contract": {
    "model_id": "jina-embeddings-v5-text-small",
    "model_revision": "deployment-approved-revision",
    "inference_id": "products-text-v1",
    "task_type": "text_embedding",
    "document_input_type": "INGEST",
    "query_input_type": "SEARCH",
    "dimensions": 1024,
    "similarity": "cosine",
    "element_type": "float",
    "chunking": "sentence-v1",
    "preprocessing": "product-text-v2"
  }
}
~~~

The values in the example are illustrative metadata. Model revision and preprocessing version should come from the actual deployment. Do not store API keys or secrets in mapping metadata.

## 6. Related Fields and APIs in Elasticsearch

### 6.1. dense_vector: Self-Managed Embeddings

The dense_vector field stores a numeric array and can be indexed for kNN search:

~~~http
PUT /products_dense_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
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

This example uses 3 dimensions to illustrate mapping; real embeddings must have the exact dimensions of the model. When indexing:

~~~http
POST /products_dense_demo/_doc/1
{
  "title": "Máy pha cà phê mini",
  "embedding": [0.12, 0.31, -0.08]
}
~~~

The application or an inference pipeline must generate the vector before writing the document. At query time, the application must also generate the query vector from a compatible model and pass it in the kNN request.

### 6.2. semantic_text: Elasticsearch-Managed Text Embeddings

For text semantic search, semantic_text can automatically generate embeddings at index and query time. This field automatically configures vector type, dimensions, similarity, and chunking based on the inference endpoint:

~~~http
PUT /products_semantic_demo
{
  "mappings": {
    "properties": {
      "title": {
        "type": "text"
      },
      "content": {
        "type": "semantic_text",
        "inference_id": "products-text-v1",
        "search_inference_id": "products-text-v1"
      }
    }
  }
}
~~~

Declaring inference_id explicitly ensures indexes use the intended model endpoint. search_inference_id allows specifying a separate query-time endpoint; that endpoint must produce vectors compatible with indexed vectors. If there is no need to separate roles, the same endpoint can be used for both.

semantic_text accepts text and can automatically chunk long content. It reduces the code needed to manage vectors manually, though it still requires a valid endpoint, appropriate license, and a clear model contract.

### 6.3. semantic: Inference Field for Multimodal Content

The semantic field is intended for the embedding inference task and can accept modalities supported by the endpoint. Unlike semantic_text, semantic requires an explicit inference_id and stores dense vectors:

~~~http
PUT /catalog_multimodal_demo
{
  "mappings": {
    "properties": {
      "content": {
        "type": "semantic",
        "inference_id": "catalog-multimodal-v1"
      }
    }
  }
}
~~~

Only pass input modalities supported by the endpoint/model. Do not send images, audio, or PDFs to a text-only endpoint expecting Elasticsearch to convert them automatically. Multimodal configuration and support per modality depend on Elastic Stack version, task type, and provider.

### 6.4. Inference API: Testing Embeddings Before Indexing

A text embedding inference endpoint can accept a single input or an array of inputs. Example:

~~~http
POST /_inference/text_embedding/products-text-v1
{
  "input": [
    "Máy pha cà phê nhỏ gọn cho gia đình",
    "Thiết bị espresso mini cho căn bếp"
  ],
  "input_type": "INGEST"
}
~~~

The response may contain a text_embedding array where each item has an embedding field. Check the actual dimension count, element type, and model settings metadata before mapping to dense_vector. Exact response structure depends on task type and service.

### 6.5. semantic Query and kNN Query

With a semantic_text or semantic field, the semantic query accepts text and invokes inference per the mapping:

~~~http
GET /products_semantic_demo/_search
{
  "size": 10,
  "query": {
    "semantic": {
      "field": "content",
      "query": "Máy pha espresso nhỏ cho căn hộ"
    }
  }
}
~~~

With self-managed dense_vector, a kNN query requires a query vector generated by a compatible model:

~~~http
GET /products_dense_demo/_search
{
  "size": 10,
  "knn": {
    "field": "embedding",
    "query_vector": [0.10, 0.29, -0.11],
    "k": 10,
    "num_candidates": 100
  }
}
~~~

The three-dimensional vector in the example only illustrates structure, not a real embedding of the Vietnamese sentence above. In real applications, fetch the vector from a compatible inference endpoint rather than filling in random numbers.

### 6.6. Choosing an Implementation Approach

| Need | Good starting approach |
|---|---|
| Full control over vectors and pipeline | dense_vector + inference in app/pipeline |
| Semantic search on text, letting Elasticsearch handle chunking and embedding | semantic_text |
| Using text/image/audio/video/PDF inputs with multimodal models | semantic field and an embedding endpoint supporting the modality |
| Using learned sparse retrieval | semantic_text with a sparse embedding endpoint or corresponding sparse_vector integration |
| Already have vectors generated by another system | dense_vector; record full model contract and generate query vectors from the same space |

There is no single field suited for every system. Choose based on model type, desired automation level, Elasticsearch version capabilities, and inference operational permissions.

## 7. REST API Lab: Creating an Endpoint, Indexing semantic_text, and Searching

The lab uses an Elastic Inference Service (EIS) text embedding endpoint and a semantic_text field. The specific model in the example is Jina Embeddings v5 Text Small; Elastic documentation currently lists this model as Preview for Elastic Stack 9.4+ and Serverless. If your deployment does not support it, use a supported text embedding model/provider endpoint and substitute the inference ID consistently across steps. Do not assume all versions share the same default endpoint.

### 7.1. Step 1 — Create an Inference Endpoint (if supported by deployment)

~~~http
PUT /_inference/text_embedding/eis-jina-embeddings-v5-text-small
{
  "service": "elastic",
  "service_settings": {
    "model_id": "jina-embeddings-v5-text-small"
  }
}
~~~

The endpoint has task type text_embedding. The inference ID name is chosen by the deployer. For external providers, service settings will differ and require configuring authentication per provider documentation. Do not put API keys directly into lesson files, source control, or mappings.

If the endpoint has already been created by an administrator, use the provided inference ID and skip the creation step. The model/endpoint may require an appropriate subscription or license.

### 7.2. Step 2 — Invoke Inference to Verify the Endpoint

~~~http
POST /_inference/text_embedding/eis-jina-embeddings-v5-text-small
{
  "input": [
    "Máy pha cà phê nhỏ gọn cho gia đình",
    "Thiết bị espresso mini cho căn bếp"
  ],
  "input_type": "INGEST"
}
~~~

A successful response has a text_embedding field containing one embedding per input. Verify:

- The request succeeds and the result count matches the input count.
- Each embedding has the same number of dimensions.
- Check endpoint configuration to confirm the right model/service; the inference response must return all embeddings.
- The input type is accepted by the service.
- Do not log or share vectors if the source content contains sensitive data.

The Jina v5 Text Small model in the example generates 1024-dimensional vectors. Other models may return different dimensions; obtain the value from actual metadata/responses rather than hard-coding dimensions based on this example.

### 7.3. Step 3 — Create an Index with semantic_text

~~~http
PUT /products_semantic_lab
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
      "content": {
        "type": "semantic_text",
        "inference_id": "eis-jina-embeddings-v5-text-small",
        "search_inference_id": "eis-jina-embeddings-v5-text-small"
      }
    }
  }
}
~~~

The mapping explicitly declares endpoints for both ingest and search. If your environment does not yet support semantic_text or the corresponding endpoint, use dense_vector and generate vectors in the application according to the contract described.

### 7.4. Step 4 — Index Source Documents

~~~http
POST /products_semantic_lab/_bulk?refresh=wait_for
{ "index": { "_id": "P-201" } }
{ "product_id": "P-201", "title": "Máy pha cà phê mini", "category": "coffee-machine", "content": "Máy pha cà phê nhỏ gọn dành cho căn hộ. Bình chứa nước tháo rời, phù hợp một đến hai người." }
{ "index": { "_id": "P-202" } }
{ "product_id": "P-202", "title": "Máy espresso bán tự động", "category": "coffee-machine", "content": "Máy pha espresso có vòi đánh sữa, áp suất ổn định, phù hợp người muốn tự điều chỉnh quá trình pha." }
{ "index": { "_id": "P-203" } }
{ "product_id": "P-203", "title": "Máy xay cà phê cầm tay", "category": "coffee-grinder", "content": "Dụng cụ xay hạt cà phê thủ công, kích thước nhỏ, dễ mang theo khi đi du lịch." }
{ "index": { "_id": "P-204" } }
{ "product_id": "P-204", "title": "Ấm đun nước điện", "category": "kitchen-appliance", "content": "Ấm đun nước dung tích 1.5 lít, tự ngắt khi nước sôi, dùng cho căn bếp gia đình." }
{ "index": { "_id": "P-205" } }
{ "product_id": "P-205", "title": "Máy pha cà phê viên nén", "category": "coffee-machine", "content": "Máy pha đồ uống bằng viên nén, thao tác nhanh, thiết kế nhỏ gọn cho gia đình." }
~~~

With semantic_text, Elasticsearch invokes the inference endpoint to generate embeddings during indexing and stores the necessary representation. Bulk indexing may be slower due to the added inference step. In production, control batch size, concurrency, retries, and per-item errors in the Bulk response.

### 7.5. Step 5 — Check Mapping and Model Settings

~~~http
GET /products_semantic_lab/_mapping
~~~

Verify that the content field is semantic_text and inference_id points to the intended endpoint. If the response includes model_settings, cross-check service, task type, dimensions, similarity, and element type. If the field was created with a default endpoint, verify the actual endpoint instead of assuming from the field name.

You can check existing endpoints via the corresponding inference API or Kibana's Inference endpoints UI. Do not delete an endpoint currently referenced by an index.

### 7.6. Step 6 — Run a Semantic Query

~~~http
GET /products_semantic_lab/_search
{
  "size": 5,
  "_source": [
    "product_id",
    "title",
    "category",
    "content"
  ],
  "query": {
    "semantic": {
      "field": "content",
      "query": "Tôi cần một thiết bị pha espresso nhỏ để sử dụng trong căn hộ"
    }
  }
}
~~~

Observe the fields:

- hits.hits: ranked documents.
- _score: relevance score produced by semantic retrieval.
- _source: returned source content.

Do not expect a fixed order across models or versions. Check whether P-201, P-202, or P-205 are retrieved according to the appropriate intent, then test different queries and record results in your test suite.

### 7.7. Step 7 — Compare with a Lexical Query

~~~http
GET /products_semantic_lab/_search
{
  "size": 5,
  "query": {
    "match": {
      "title": "thiết bị pha espresso nhỏ căn hộ"
    }
  }
}
~~~

Compare lexical and semantic results. Lexical may prioritize documents containing exact words in the title; semantic can find content close to the intent despite different wording. A real-world query can combine both branches and merge rankings after evaluation.

### 7.8. Step 8 — Check Consistency Between Ingest and Search

Create an input with the same meaning and invoke the inference endpoint with input_type SEARCH:

~~~http
POST /_inference/text_embedding/eis-jina-embeddings-v5-text-small
{
  "input": "Tôi cần thiết bị pha espresso nhỏ cho căn hộ",
  "input_type": "SEARCH"
}
~~~

Compare the endpoint ID, model settings, dimensions, and task input against the endpoint/settings used at ingest. With asymmetric models, SEARCH and INGEST may use different adapters yet must be a pair supported by the model. With semantic_text, the semantic query automatically handles calling inference per the mapping; calling the API directly helps understand and diagnose the pipeline.

### 7.9. Step 9 — Try a Self-Managed dense_vector Mapping

If you want the application to invoke inference itself and write vectors, create a test index with dimensions matching the model:

~~~http
PUT /products_dense_lab
{
  "mappings": {
    "properties": {
      "product_id": {
        "type": "keyword"
      },
      "content": {
        "type": "text"
      },
      "embedding": {
        "type": "dense_vector",
        "dims": 1024,
        "index": true,
        "similarity": "cosine"
      }
    }
  }
}
~~~

1024 is only accurate for the Jina v5 Text Small model used in the example. If the inference endpoint returns a different dimension count, replace dims with the actual value before creating the index. When writing documents, the application must pass the full embedding array from the inference response; do not use the three-dimensional illustrative vectors from earlier sections.

### 7.10. Step 10 — Record Lab Results

After running the lab, record:

- Stack version and deployment type.
- Inference ID, model ID, revision, and task type.
- Dimensions, similarity, element type, and chunking.
- Count of successfully indexed documents and inference errors.
- Test queries, top result rankings, and response times.
- Cases with accented Vietnamese, unaccented Vietnamese, and product codes.

If the endpoint is unavailable or the model is not included in your license/deployment, the lab stops at endpoint preparation; use an already provisioned endpoint to continue, and do not switch models without updating the contract.

## 8. Common Errors and Troubleshooting

### 8.1. Dimension Mismatch Error

**Symptom:** index or kNN query request is rejected because vector dimensions do not match field mapping.

**Possible causes:**

- New model returns different dimensions than the old model.
- Query vector was generated from a different endpoint than the one generating document vectors.
- Application truncated or appended elements to the vector.
- Mapping dims were hard-coded from an example instead of taken from model settings.

**Resolution:** read mapping and inference metadata; check document and query vector lengths. If dimensions have changed, create a new field/index and re-embed instead of forcing writes into the old field.

### 8.2. Search Returns Results, but Ranking Is Unreasonable

**Possible causes:**

- Query vectors and document vectors belong to different models or revisions.
- Wrong input_type, prefix, or task adapter used.
- Model is unsuitable for the language or domain.
- Chunking breaks apart meaning or merges multiple topics.
- Similarity metric does not match model requirements.
- Query needs exact codes/SKUs while only semantic retrieval is used.

**Resolution:** verify compatibility contract; run direct inference on a query/document pair; check the Vietnamese test set; add lexical retrieval for codes and exact phrases; evaluate Recall@k, MRR, or nDCG.

### 8.3. Inference Endpoint Unavailable

**Possible causes:** endpoint not yet created, model deployment not ready, provider rate limits, expired credentials, network error, or insufficient license.

**Resolution:** check endpoint status, cluster/Kibana privileges, deployment, and provider quota. With semantic fields, the endpoint referenced by the mapping must exist at both index and query time. Design bounded retries, timeouts, dead-letter queues, or queues to handle ingestion failures.

### 8.4. semantic_text Fails to Index Documents

**Possible causes:** invalid inference endpoint, insufficient license, model does not support input, input too long, or service error.

**Resolution:** check per-item Bulk responses; invoke the inference endpoint directly with a short input; verify task type and model settings; test on one small document before running a large bulk job. Do not look only at the HTTP status of the Bulk request because individual items can have separate errors.

### 8.5. Old Index and New Index Return Inconsistent Rankings

**Cause:** two indexes were created using different default inference endpoints across Stack versions or deployments, or one index has not been re-embedded after a model change.

**Resolution:** check inference_id and model settings on each index; avoid searching simultaneously across incompatible embedding spaces; re-embed into a new index and switch the alias after evaluation.

### 8.6. Vector Search Consumes Excessive Resources

**Cause:** large dimensions, high vector/chunk counts, oversized inference batches, excessive concurrency, or unsuitable index_options/quantization.

**Resolution:** benchmark smaller dimensions/models, reasonable chunking, batch sizes, and concurrency; measure ingest throughput, heap, native memory, storage, p95 latency, and recall. Quantization can reduce memory, yet ranking impact must be evaluated on a test set.

### 8.7. Vietnamese Queries Return Poor Results

**Cause:** insufficient model quality for Vietnamese/domain, preprocessing strips diacritics or codes, wrong task adapter, or noisy indexed data.

**Resolution:** build a representative Vietnamese query set; test accented/unaccented variants; check tokenizers and text normalization; compare multilingual models; combine BM25 and semantic retrieval; only change models after measuring on the test set.

### 8.8. Unable to Change Mapping or Endpoint as Desired

**Cause:** field already has indexed values, incompatible dimensions or vector type, or the Stack version does not support that mapping operation.

**Resolution:** read the API/mapping reference for the exact version. When a change alters the vector space, create a new field/index, re-embed, and switch the alias. Do not delete fields or endpoints currently used by applications/indexes without a migration plan.

## 9. Embedding and Inference Implementation Checklist

- [ ] Retrieval goal and input types (text, image, audio, video, or PDF) are defined.
- [ ] Model supports required languages, domain, and modalities.
- [ ] Model ID, revision, provider, and inference endpoint ID are recorded.
- [ ] Task type and input_type for documents/queries are defined.
- [ ] Query embeddings and document embeddings belong to the same compatibility contract.
- [ ] Dimensions are taken from model metadata, not inferred from examples.
- [ ] Similarity metric matches model and normalization.
- [ ] Element type/quantization is benchmarked for quality and resources.
- [ ] Token limits, truncation, and chunking strategy have been tested.
- [ ] Chunk metadata links back to parent document and tenant/ACL.
- [ ] Inference endpoint has appropriate license, permissions, quota, and network access.
- [ ] Inference errors are tracked per item in Bulk responses.
- [ ] Vectors from incompatible models are never mixed in the same field or alias.
- [ ] Re-embedding, backfill, shadow evaluation, and rollback processes exist for model changes.
- [ ] Test set includes Vietnamese queries, with/without diacritics, synonyms, SKUs, and exact phrases.
- [ ] Recall@k, Precision@k, MRR/nDCG, indexing throughput, and latency are measured.
- [ ] Hybrid search is considered when lexical and semantic complement each other.
- [ ] Secrets/provider API keys are managed securely, not stored in mappings or source control.

## 10. Key Takeaways

Embeddings are numeric representations produced by a specific model and inference pipeline. Vectors can only be meaningfully compared when query and document reside in the same embedding space or use a model/task pair designed to be compatible. Having the same number of dimensions does not prove two vectors are compatible.

An inference endpoint connects the application or Elasticsearch to the model runtime. Embeddings can be generated in the application, at ingest time, or at search time. Dense_vector allows self-managing vectors; semantic_text automates text embedding and chunking; the semantic field serves multimodal embedding endpoints when supported by version and model.

Model revision, input_type, preprocessing, normalization, similarity, element type, and chunking are all part of the compatibility contract. When an incompatible change occurs, re-embed into a new index, evaluate on a fixed query set, and then switch the alias. Evaluate semantic retrieval with relevance ground truth, measure both quality and operational cost, and combine with lexical search when exact matching is needed.

## Official References

- [Elasticsearch — Text embedding inference API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-inference-text-embedding): sending inputs and receiving text embeddings; input_type and response.
- [Elasticsearch — Dense vector field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/dense-vector): dimensions, element_type, similarity, and kNN indexing.
- [Elasticsearch — Semantic text field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text): semantic_text, inference, vector type, and chunking.
- [Elasticsearch — Set up and configure semantic_text](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-text-setup-configuration): inference endpoints, model configuration, and dedicated ingest/search endpoints.
- [Elasticsearch — Semantic field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/semantic-field): multimodal semantic field and inference_id.
- [Elasticsearch — Semantic query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-semantic-query): querying semantic_text or semantic fields with text.
- [Elastic — Jina models](https://www.elastic.co/docs/explore-analyze/machine-learning/nlp/ml-nlp-jina): text/multimodal embedding models, dimensions, and deployment options.
- [Elastic — Resolve missing or unexpected kNN search results](https://www.elastic.co/docs/solutions/search/vector/knn/troubleshoot-knn-search): checking mappings, model settings, and vector compatibility.
