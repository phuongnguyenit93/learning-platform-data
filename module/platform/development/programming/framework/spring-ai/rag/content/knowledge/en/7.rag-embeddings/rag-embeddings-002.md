# Using Consistent Embedding Models and Configurations Between Indexing and Querying

In a RAG system, documents are converted into embedding vectors during indexing. When a user asks a question, the question is also converted into a vector to find semantically close document passages. Two vectors can only be compared meaningfully when they belong to the same compatible embedding space.

This sounds simple: use the same embedding model for both documents and questions. In real applications, however, configuration also includes the model version, output dimensions, vector normalization, text preprocessing, specific instructions for queries and documents, token limits, and search metrics. A change in any of these parts can degrade retrieval results.

Spring AI provides the `EmbeddingModel` and `VectorStore` abstractions to connect embedding models with vector stores. When building a pipeline, you must ensure that adding Documents and searching with questions use compatible configurations. This lesson explains that principle, how to organize configurations, how to change models safely, and how to evaluate retrieval quality.

## Learning Objectives

After this lesson, you will be able to:

- Explain why document vectors and query vectors need to belong to the same embedding space.
- Distinguish vector dimensions from semantic compatibility between two models.
- Identify the configurations that must be kept consistent between indexing and querying.
- Recognize when a retrieval model uses separate encoding modes for queries and documents.
- Organize `EmbeddingModel` and `VectorStore` in a Spring AI application.
- Plan re-embedding when changing models or configurations.
- Evaluate retrieval quality and monitor embedding configurations in production.

## Two Sides of Vector Search

### Document Indexing

During the data ingestion phase, the application reads documents, normalizes them, splits them into chunks, and generates embeddings for each chunk. The vectors, along with the content and metadata, are stored in the vector store.

For example, a document contains the passage:

~~~text
Expense reimbursement requests over 5,000,000 VND require department head
approval before being forwarded to the finance department.
~~~

The application sends the prepared passage to the embedding model. The result is a vector whose dimensions are determined by the model and output configuration. The vector store saves this vector along with the Document or a reference to the content, as well as metadata such as document name, section, page, and version.

### Querying with a Question

When a user asks:

~~~text
Who needs to approve reimbursement requests over 5 million VND?
~~~

The application converts the question into a query vector. The vector store compares the query vector against document vectors, ranks the records according to the configured metric, and returns matching Documents.

~~~mermaid
flowchart TD
    A["Source documents"] --> B["Read, normalize, and chunk"]
    B --> C["EmbeddingModel: document input"]
    C --> D[("VectorStore: document vectors")]

    Q["User question"] --> E["Normalize query"]
    E --> F["EmbeddingModel: query input"]
    F --> G["Query vector"]
    D --> H["Compare in the same vector space"]
    G --> H
    H --> I["Top-k Documents"]
    I --> J["Augment context for LLM"]
    J --> K["Answer"]
~~~

Search relies on distance or similarity between vectors. If document vectors are created by one model and query vectors are created by another incompatible model, the comparison may still run technically, but the rankings will no longer be reliable.

## Same Dimension Is Not Enough to Guarantee Compatibility

A vector's dimension is the number of elements in its numeric array. For example, one model might produce 768-dimensional vectors, and another model might also produce 768-dimensional vectors. Because both vectors have the same length, they can be fed into a cosine similarity or dot product calculation, but that does not mean they represent meaning in the same coordinate system.

Imagine two maps that both have 100 marker points but use different coordinate systems and scales. Two points with the same pair of numbers do not necessarily refer to the same physical location. Similarly, vectors from two embedding models with the same dimensionality can still reside in two completely different semantic spaces.

| Scenario | Directly Comparable? | How to Handle |
| --- | --- | --- |
| Same model, same version, and same configuration | Usually yes, if metric and preprocessing align | Share configuration between indexing and querying |
| Same model family but different version | Should not be assumed compatible | Check compatibility guarantees; usually requires evaluation and re-indexing |
| Two different models with the same dimensions | Cannot conclude compatibility | Do not mix vectors; create separate indexes and test |
| Same model but one side changed output dimensions | Incompatible with current vector schema | Create a new collection or index with matching dimensions |
| Same model but changed preprocessing or task instructions | Can skew vector distribution | Evaluate impact; if document side changed, re-generate embeddings |
| Model with separate encoders for query and document | Compatible if designed that way by the model | Use the two encoding modes strictly per the model guide |

Dimension count is a technical requirement that must satisfy the vector store schema. It should not be used as the sole proof of compatibility. More importantly, document vectors and query vectors must be generated in the same space defined by the retrieval model.

## Configurations That Must Be Managed Consistently

### Provider and Model Identifier

Record the provider, model name, and specific version or revision if the provider supports it. A deployment name or alias may be pointed by the provider to a newer version over time. If the application silently picks up a new version while old vectors remain in the store, retrieval quality can shift without any code changes.

For production environments, pin a controllable version or deployment identifier. When a provider does not publish immutable revisions, monitor the model information returned, run an evaluation question set periodically, and treat provider-side model updates as changes requiring verification.

### Embedding Dimensions

Some providers allow selecting the output dimension count. Reducing dimensions can save storage space and computation cost, but it may affect the ability to distinguish closely related meanings.

The dimension count must match the vector store schema. If a collection was created for 1,536-dimensional vectors, you cannot write 768-dimensional vectors into it as if they were equivalent. Create a new index or collection when changing dimensions, then re-embed all documents.

### Vector Normalization and Search Metrics

Some models or services return length-normalized vectors; some configurations may require the application or vector store to normalize them. Common metrics include:

- **Cosine similarity:** compares the angle between two vectors, commonly used to measure directional similarity.
- **Dot product:** computes the scalar product; vector magnitude can affect results if vectors are not normalized.
- **Euclidean distance:** measures the geometric distance between two vectors.

The metric and normalization strategy must match the output characteristics of the model and the index configuration. Do not arbitrarily change the metric after indexing without re-evaluating. For normalized vectors, dot product is related to cosine similarity; for unnormalized vectors, results can differ significantly.

### Text Preprocessing

Content used to generate embeddings must be processed consistently regarding cleaning rules, Unicode normalization, whitespace, how headings and metadata are concatenated into text, as well as how content is truncated or stripped.

Query text does not necessarily undergo the exact same detailed transformations as documents. Some models are trained on query-document pairs and have distinct instructions for each input type. However, every difference must be intentional and follow how the model was trained.

For example, if the application prepends a heading path before each chunk at indexing time, it does not need to prepend a document path to the user's question at query time. What must be ensured is that both input types are still encoded into the same space according to the rules expected by the model.

### Task Instructions and Asymmetric Retrieval Models

Some embedding models are optimized for asymmetric retrieval: document text is typically long, whereas questions are typically short. The model may require different prefixes or task instructions for documents and queries, or provide dedicated methods for the two input types.

Illustrative example:

~~~text
document:passage: Refund policy clause content...

query:query: Who approves refund requests?
~~~

The prefixes above are purely conceptual examples; use the exact instructions of the model being deployed. Using different prefixes is not an inconsistency if the model was trained to map both input types into the same retrieval space. Conversely, adding unsupported prefixes on your own can degrade quality.

The rule to follow is: **use the same retrieval model and the exact document/query modes specified by the model**. Do not assume on your own that queries and documents must have identical input string formats.

### Tokenizer, Input Limits, and Truncation

Embedding models have input token limits. If a chunk exceeds the limit, the provider or library may reject the request, truncate the tail, or apply other handling. Silent truncation can drop conditions or concluding clauses in a document.

Chunking rules should be based on the tokenizer and limits of the actual embedding model. Monitor the rate of truncated inputs, errors caused by exceeding limits, and chunk token distributions. Queries must also have controlled lengths; for very long questions, you can normalize or summarize the query in a controlled manner, while preserving intent and critical constraints.

## Organizing Consistent Embeddings in Spring AI

Spring AI provides the `EmbeddingModel` abstraction to convert text or Documents into vectors. `VectorStore` implementations integrate with an embedding model to add documents and search by query content. Specific configuration details depend on the vector store and embedding provider being used.

Architecturally, the application should manage a shared embedding configuration across both flows:

| Flow | Input | Executing Component | Output |
| --- | --- | --- | --- |
| Indexing | Normalized and chunked Document text | `EmbeddingModel` configured for the index | Document vector stored in `VectorStore` |
| Querying | Question normalized per query rules | Same embedding space, proper query mode if required by the model | Query vector used to find Documents |

### Example Using the Same VectorStore for Both Flows

The example below illustrates separating indexing and retrieval responsibilities in an application. `VectorStore` is configured with the chosen embedding model; bean creation and database connection details depend on the provider.

~~~java
@Service
class KnowledgeIndexer {

    private final VectorStore vectorStore;

    KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void index(List<Document> chunks) {
        vectorStore.add(chunks);
    }
}

@Service
class KnowledgeRetriever {

    private final VectorStore vectorStore;

    KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> retrieve(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

In a typical integrated setup, `VectorStore` uses the embedding model supplied to it to generate vectors when adding Documents and when searching with a query string. Inspect the configuration of your specific implementation to verify that both paths use the same model, revision, and embedding options.

Do not create a separate embedding model for the query flow just to separate services or beans. If two beans are needed for different purposes, you must prove they produce compatible vectors and follow the model's exact query/document modes. The simpler, more controllable approach is to share one configuration and let `VectorStore` manage embeddings for both operations.

### Managing Configuration Across Environments

Do not scatter model names, dimensions, or task prefixes across multiple service classes. Centralize them in managed configuration while recording the configuration version associated with the collection or index.

A configuration descriptor might look like:

~~~yaml
embedding:
  provider: chosen-provider
  model: chosen-embedding-model
  revision: pinned-revision
  dimensions: 1536
  document-input: passage-mode
  query-input: query-mode
  normalization: provider-defined
  preprocessing-version: document-text-v2
  distance-metric: cosine
~~~

This is an illustrative structure for configuration management, not standard Spring Boot or Spring AI property names. Actual property names must follow the chosen starter and provider. What matters is that these values are centrally managed, traceable, and linked to the created index.

## What Happens When You Change the Embedding Model?

When changing the model, revision, dimensions, or document embedding rules, old vectors may no longer be compatible with new vectors. Simply updating the application configuration to query with the new model while keeping the old index is a common operational mistake.

For example:

- The existing index was created by Model A, 1,536 dimensions.
- The application switches queries to Model B, also 1,536 dimensions.
- The vector store still accepts the query vector and computes cosine similarity.
- Results may return irrelevant passages because the two models do not share the same vector space.

This cannot be fixed by changing dimensions, re-normalizing old vectors, or transforming elements with a simple scaling factor. New embeddings must be generated from the original content using the new model and configuration.

### Safe Migration Process

1. **Record the current configuration:** model, revision, dimensions, preprocessing, task instructions, metric, and vector store schema.
2. **Select the new configuration:** specify the model, revision, and options; check token limits, language support, and data requirements.
3. **Create a new collection or index:** use a schema with the right dimensions and matching metric. Tag the embedding version so data is never mixed.
4. **Re-generate embeddings:** re-read original documents or a reproducible normalized version, chunk according to the pipeline version, and ingest into the new index.
5. **Evaluate side-by-side:** run the same test query set against both the old and new indexes; compare retrieval metrics, latency, and cost.
6. **Switch query traffic:** only switch to the new index once results meet criteria; retain the ability to fall back to the old index during a controlled window.
7. **Controlled cleanup:** only after confirming migration success and passing the rollback period, delete the old index per retention policies.

~~~mermaid
flowchart TD
    A["Current index: Model A"] --> B["Choose Model B and new configuration"]
    B --> C["Create new collection"]
    C --> D["Re-read documents and chunk"]
    D --> E["Generate embeddings with Model B"]
    E --> F["Ingest into new collection"]
    F --> G["Evaluate with same query set"]
    G --> H{"Meets criteria?"}
    H -->|No| I["Adjust or keep old index"]
    H -->|Yes| J["Switch queries to new index"]
    J --> K["Monitor and keep fallback path"]
    K --> L["Clean up old index per policy"]
~~~

Do not write vectors from Model A and Model B into the same collection just because they have the same number of dimensions. If multiple model versions must be served in parallel, use separate collections, namespaces, or routing fields to guarantee each query only compares against compatible vectors.

### Document Updates Also Require the Right Configuration

When new documents are added or an old document is modified, new embeddings must be generated with the exact configuration tied to the target index. If a background worker or job continues using an old model after the system has switched models, the collection can end up mixing vectors from two different spaces.

Therefore, ingestion jobs should read the index configuration version and verify the model and preprocessing before writing. When configurations do not match, the job should stop and raise an alert rather than continuing to write data.

## Embedding Caching and Cost Control

Document embedding can represent a significant portion of initial costs, especially for large document repositories. You can batch requests, deduplicate content, and cache embedding results to avoid repeated model calls. However, the cache must fully identify the configuration that produced the vector.

The cache key should be based on at least:

- Hash of the input content after preprocessing.
- Provider, model, and revision.
- Output dimensions.
- Query or document mode and related task instructions.
- Preprocessing version.

If only a text hash is used as the key, the same passage could mistakenly receive a vector generated by an old model or configuration. That causes the index to silently accumulate inconsistent data.

Other optimization approaches:

- Send batches sized within the provider's limits.
- Avoid re-embedding unchanged chunks.
- Use content hashes and pipeline versions to detect changes.
- Limit retry counts and handle rate limits with backoff.
- Evaluate trade-offs between dimensions, storage size, latency, and retrieval quality.
- Track costs separately for document ingestion and online querying.

Do not reduce dimensions just to save storage without testing search quality on real data. Any change that alters vectors should be treated as a new index version and evaluated before rollout.

## Evaluating Consistency and Retrieval Quality

A pipeline can run without errors and still retrieve poorly. Both configuration and actual quality must be checked.

### Configuration Verification

Before ingesting or querying, you can verify:

- Provider and model identifier of both flows.
- Revision or deployment version.
- Returned vector dimensions and collection dimensions.
- Task instructions or prefixes used for documents and queries.
- Normalization rules, preprocessing, and token limits.
- Search metric and vector normalization approach.
- Index configuration version that the job writes to or the query reads from.

Checking dimensions helps catch schema mismatches, but it cannot detect cases where two vectors share the same dimensions yet lie in different semantic spaces. Configuration checks must therefore be combined with a benchmark query set.

### Using a Query Set with Expected Evidence

Create a set of questions representative of how real users search. Each question should be linked to one or more Documents containing the expected evidence. The test set should include:

- Questions using exact terminology from the documents.
- Questions using synonyms or natural phrasing.
- Vietnamese questions containing abbreviations and technical terms.
- Questions requiring synthesis across multiple passages.
- Questions about identifiers, numbers, or exact names.
- Questions with no answer in the knowledge base.

### Retrieval Metrics

| Metric | Meaning | What to Observe |
| --- | --- | --- |
| Recall@k | Proportion of relevant evidence appearing in top-k | Whether the system finds the needed passages |
| Precision@k | Proportion of results in top-k that are actually relevant | Whether results contain excessive noise |
| MRR | Reciprocal rank of the first relevant result | Whether strong evidence appears near the top |
| nDCG | Ranking quality accounting for relevance grades | Whether result order aligns with relevance levels |

When comparing two models, use the same query set, filtering rules, top-k policy, and evaluation method. If model, chunking, filters, and reranker are changed simultaneously, it is hard to tell which factor improved or degraded quality.

## Observing the Pipeline in Production

Record the embedding configuration version alongside every ingestion run and query. Useful details include:

- Embedding model identifier and revision.
- Preprocessing and chunking version.
- Dimensions and collection/index version.
- Counts of Documents added, updated, skipped, or failed.
- Input token count, embedding call latency, and retry count.
- Query latency, top-k, and zero-result rate.
- Error rates from rate limits, timeouts, or dimension mismatches.

Do not log full sensitive text or vectors unless there is a clear need and appropriate authorization. You can use document IDs, hashes, redacted metadata, and trace IDs to correlate pipeline steps. Embedding vectors should also be treated as data that can reveal information about source content and must be protected under the system's data policies.

## Common Mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Index uses Model A, query uses Model B | The two vectors belong to different spaces | Use compatible configurations and re-index when changing models |
| Checking dimensions only | Same dimension count mistaken for same space | Manage model, revision, and pipeline version |
| Provider silently updates an alias | Underlying model changes without re-indexing | Pin revisions where possible, monitor, and run periodic evaluations |
| Ingestion job uses an outdated configuration | New vectors get mixed into the current collection | Tag index version and validate configuration before writing |
| Changing preprocessing without re-indexing | Queries and documents are represented differently than expected | Version preprocessing and regenerate document vectors when needed |
| Using wrong query/document prefix | Asymmetric retrieval model receives wrong input type | Use exact task instructions per model documentation |
| Changing metric without evaluating | Result ranking changes | Pick the appropriate metric and test on a benchmark query set |
| Caching by content only | Old vectors get reused for a new model | Include model, revision, and preprocessing in cache keys |
| Unmonitored truncation | Important content gets cut off before embedding | Measure tokens and chunk within real limits |

## Pre-Deployment Checklist

- [ ] Provider, model, and revision for embeddings are specified.
- [ ] Documents and queries are encoded in the same compatible retrieval space.
- [ ] If the model uses separate encoders or prefixes, document and query modes are properly configured.
- [ ] Vector dimensions match the collection schema.
- [ ] Metrics and normalization rules match the model.
- [ ] Preprocessing, chunking, and tokenizer are versioned.
- [ ] Ingestion jobs and queries use the right index configuration version.
- [ ] Vectors from incompatible models or revisions are never mixed.
- [ ] Cache keys include model, revision, and preprocessing version.
- [ ] A benchmark query set and retrieval metrics are in place to compare changes.
- [ ] A plan exists for re-embedding, index cutover, and rollback when changing models.
- [ ] Logs and vectors are protected in accordance with data policies.

## Key Takeaways

Indexing and querying are two sides of the same vector search operation. Document vectors and question vectors must belong to the same compatible embedding space. Having the same dimensions only ensures compatible data shape; it does not prove two models share the same semantic coordinate system.

Manage provider, model, revision, dimensions, preprocessing, task instructions, normalization, and metric as a versioned configuration tied to the index. In Spring AI, use consistently configured `EmbeddingModel` and `VectorStore` for both adding Documents and searching. When changing a model or configuration that alters document vectors, create a new index, re-embed the data, and evaluate before switching query traffic. This approach keeps retrieval results verifiable, reproducible, and operationally stable.
