# Why Queries and Documents Must Use Compatible Embedding Spaces

In semantic search, the system converts documents and questions into vectors and compares them to find relevant content. That comparison is meaningful only when the question vector and document vectors belong to compatible embedding spaces. If documents are encoded with one model while questions are encoded with a different, incompatible model, results can be skewed even when both vectors have the same dimensionality and cosine or Euclidean calculations execute cleanly.

In Spring AI, this principle directly shapes how `EmbeddingModel` and `VectorStore` are configured. Both document ingestion and search must use the same embedding model or an encoder pair designed to work together. Whenever you change the model, revision, or preprocessing, you need to version your vector data and re-evaluate retrieval quality.

After this lesson, you will be able to:

- Explain what an embedding space is and why two vectors must be compatible to be compared.
- Distinguish between having the same dimensionality and sharing the same semantic space.
- Identify the factors that establish compatibility between document embeddings and query embeddings.
- Design a consistent ingestion and similarity search flow with Spring AI.
- Plan embedding model changes without mixing incompatible vectors.

## 1. What is an embedding space?

An embedding model is a function that transforms content into a numeric vector. An embedding model can be represented as a function:

    f(text) -> vector in R^d

Where d is the dimensionality of the vector. Each component is a coordinate in a high-dimensional space. The model learns to place semantically related content in appropriate positions according to its training objective.

For example, a model might place the two sentences "How to reset a password?" and "I forgot my password, I need to recover my account" closer together than "How to grow tomato plants?". The search system uses cosine similarity, dot product, or Euclidean distance to rank vectors.

An embedding space is more than just dimensionality. It also encompasses how the model assigns meaning to each coordinate and the geometric relationships among vectors. You can think of each model as creating its own coordinate system. Two vectors created within the same coordinate system can be compared using the chosen metric. Two vectors from independent coordinate systems do not naturally become compatible simply because they have the same number of coordinates.

### Intuitive example

Suppose model A produces 768-dimensional vectors and model B also produces 768-dimensional vectors. Both return an array of 768 floating-point numbers. However, models A and B were trained independently, so each dimension can represent different features. A question vector from B cannot simply be compared against a document vector from A.

A consistent geometric transformation applied across all vectors in a single set may preserve certain distance relationships. However, when one model is applied to documents and another to queries, there is no guarantee that the coordinates are aligned. Matching at 768 dimensions only shows that array sizes match; it does not prove that corresponding coordinates share meaning.

## 2. Why must documents and queries share compatible spaces?

The retrieval pipeline has two phases:

1. **Ingestion:** split documents into chunks, generate an embedding for each chunk, and store the vector together with content and metadata in `VectorStore`.
2. **Query:** generate an embedding for the question, compare the question vector against stored vectors, and retrieve the nearest chunks.

When both flows use compatible spaces, the metric can reflect the relevance learned by the model. When the two flows are incompatible, a similarity score is still computed, yet that number no longer has a reliable semantic basis.

    Documents -> Document chunks -> Document encoder ----+
                                                         |
                                                         v
                                                   VectorStore
                                                         ^
                                                         |
    Question -> Query encoder ---------------------------+
                                                         |
                                                         v
                                              Similarity search -> Top-k

What must be ensured is that the document encoder and query encoder generate vectors whose geometric relationship has been trained or configured for comparison with one another. For symmetric embedding models, the same model and configuration are typically used. For asymmetric retrieval models, the document encoder and query encoder may differ intentionally, provided they are a pair designed by the provider or training process to be compatible.

### Consequences of mixing two spaces

Suppose a vector store holds documents embedded with model A, while an application deploys a new version and embeds questions with model B. If the two models are incompatible:

- Relevant documents may receive low scores because the query vector does not lie in the matching coordinate system.
- Irrelevant documents may accidentally receive high scores.
- Top-k ordering shifts erratically across queries.
- Previously calibrated similarity thresholds are no longer reliable.
- RAG results may miss required evidence or feed wrong context into `ChatModel`.

This is a dangerous bug because queries still succeed technically. The database still returns rows, vectors still have valid dimensions, and no exception is necessarily thrown. Only retrieval quality metrics and content inspection reveal the issue.

## 3. Same dimensionality is not enough to guarantee compatibility

Dimensionality is an important technical constraint. If the vector store schema requires vectors of d dimensions, incoming vectors must have exactly d components. However, this condition only ensures that storage and arithmetic operations can run; it does not prove two vectors represent content in the same semantic space.

| Check | What it guarantees | What it does not guarantee |
|---|---|---|
| Same dimensionality | Vector array size matches the schema | Dimensions share the same meaning |
| Same numeric type | Can be stored and computed in the chosen data type | Models are aligned |
| Same metric | Vectors are compared using the same formula | Two vectors belong to compatible spaces |
| Same L2 normalization | Norms are brought to the same length convention | Two embedding spaces are aligned |
| Same model and compatible revision | Strong basis that vectors share a coordinate system | All preprocessing differences have been eliminated |

For example, two models may both return 1,536-dimensional vectors while having been trained independently. PostgreSQL and pgvector can store them in the same `vector(1536)` column type, but a cosine query between a vector from model A and one from model B does not gain semantic meaning from that.

L2 normalization does not solve alignment either. It adjusts vector magnitude; it does not learn a transformation to map two different spaces into the same coordinate system. Switching from cosine to Euclidean or inner product cannot fix that incompatibility either.

## 4. Factors that determine compatibility

When designing a pipeline, manage multiple factors rather than recording only the model name.

### 4.1. Model, weights, and revision

Record the exact provider, model name, revision, or weight version. A display name might point to a model version that changes over time. If a provider updates weights, tokenization, or pooling, generated vectors can change.

Do not assume two models from the same family, same provider, or with the same dimensionality are compatible. Share a vector store only when model documentation guarantees compatibility or evaluation results confirm it.

### 4.2. Document encoder and query encoder roles

Some models use the same encoder for both documents and queries. Some asymmetric retrieval models are trained with two distinct roles:

- A document encoder optimized for indexed content passages.
- A query encoder optimized for short questions or search queries.

These two encoders may have different names or configurations, yet were trained within the same system so their output vectors can be compared. In that case, using the same encoding function for both sides can degrade quality. Always follow the usage specified by the model.

### 4.3. Prompt, instruction, and task type

Some embedding services allow adding task-specific instructions or prefixes, such as instructions for document passages and instructions for queries. These instructions can be part of the model contract.

Illustrative example:

- Document content is passed through the configuration intended for passage/document.
- Questions are passed through the configuration intended for query/search.

This difference is intentional if the model was trained for that task pair. If a model requires the same configuration for both sides, arbitrarily adding different prefixes can shift the vector distribution. Therefore, record the prompt, instruction, and task type used for each role.

### 4.4. Preprocessing and input construction

Steps performed before calling the model also affect the vector:

- Unicode normalization, casing, and whitespace handling.
- Stripping HTML, control characters, or duplicate content.
- How titles are concatenated with the document body.
- Token limits and truncation strategies.
- Tokenizer, pooling, and output parameters provided by the model.
- Chunking: chunk size, overlap, and context preservation rules.

Chunking does not necessarily create a new embedding space, but it determines what content enters the encoder. If chunking changes, the system is indexing different units of content than before. Version your chunking strategy and re-evaluate retrieval.

### 4.5. Dimensionality and post-embedding transformations

Record the output dimensionality, data type, and any transformations such as L2 normalization, dimension truncation, or vector projection. If using Matryoshka embeddings or model-supported dimension reduction, configure them consistently and in the exact order specified by documentation.

Two vectors sharing the same dimensionality after truncation can still be incompatible if truncated from different models or configurations. Similarly, if one side is normalized and the other is not, dot product and Euclidean results can change substantially.

### 4.6. Metric and index

Once vector compatibility is confirmed, select a metric matching the model and objective:

- Cosine similarity or cosine distance focuses on the angle between two vectors.
- Dot product/inner product is affected by both direction and magnitude if vectors are unnormalized.
- Euclidean distance measures distance in coordinate space.

The metric must align with how `VectorStore` queries and how the index is configured. The right metric cannot compensate for incompatible embeddings; the metric only defines how input vectors are compared.

## 5. Designing a consistent flow with Spring AI

Spring AI provides `EmbeddingModel` to turn text into vectors and `VectorStore` to manage storing and searching documents with embeddings. In a typical flow, `VectorStore` uses its configured embedding model when adding documents and when receiving a query for similarity search.

An application service can keep the same `VectorStore` for both operations:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexDocuments(List<Document> documents) {
        // VectorStore uses the injected EmbeddingModel configuration.
        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        // Query is embedded using the same VectorStore configuration.
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
~~~

The key point of this example is that both operations pass through the same `VectorStore` configuration. When creating `VectorStore`, the application wires it with the `EmbeddingModel` and metric configuration matching the backend. Exact initialization details depend on the Spring AI version and `VectorStore` implementation in use.

If an application calls `EmbeddingModel` directly and stores vectors via a low-level backend API, it must ensure both the document embedding path and the query embedding path use the right model/role configuration. Never let one component use an application default model while another component uses a separately configured model without strict coordination.

### Two-flow diagram

~~~mermaid
flowchart TD
    A[Source documents] --> B[Chunking and preprocessing]
    B --> C[Document embedding configuration]
    C --> D[VectorStore: store vectors and metadata]
    E[User question] --> F[Query preprocessing]
    F --> G[Query embedding configuration]
    G --> H[Similarity search]
    D --> H
    H --> I[Top-k Documents]
    I --> J[Context for RAG]
~~~

In a symmetric model, C and G typically use the same model and configuration. In an asymmetric model, they may use two role-specific configurations, provided they belong to a compatible encoder pair designed for retrieval.

## 6. Managing embedding versions in the system

A long-running system needs to track how vectors were generated. You can manage configurations at the collection/index level and also store metadata on individual records for traceability.

Example configuration manifest:

~~~yaml
embeddingProfile:
  profileId: support-search-v2
  provider: example-provider
  model: example-embedding-model
  modelRevision: revision-2026-01
  documentTask: passage
  queryTask: search_query
  dimensions: 1536
  normalization: l2
  metric: cosine
  preprocessingVersion: text-cleaning-v3
  chunkingVersion: support-chunks-v2
~~~

This is an illustrative structure for configuration management; model name, tasks, and dimensions must be replaced with actual values from your active provider. Do not deploy this illustrative manifest to production without verifying model parameters.

Information to manage includes:

| Attribute | Purpose |
|---|---|
| Profile ID | Identifies a reproducible embedding configuration |
| Provider, model, revision | Identifies the exact model that generated the vectors |
| Document/query task | Records the encoder role and corresponding instruction |
| Dimensions | Cross-checks against the vector schema |
| Normalization and metric | Ensures consistent comparison logic |
| Preprocessing version | Traces text cleaning and input construction |
| Chunking version | Traces chunk sizes and splitting rules |
| Created time | Tracks when data was embedded |

Per-document metadata can hold the profile ID, data source, document version, and other business attributes. However, metadata filters only separate or select records; they do not make vectors from two different spaces compatible.

## 7. Safely changing embedding models

When upgrading a model or changing an embedding configuration, treat it as a data change affecting the entire index.

A controlled migration workflow:

1. **Define the new profile:** specify model/revision, query/document roles, dimensionality, preprocessing, normalization, and metric.
2. **Create a new storage space:** create a separate collection, table, or namespace for the new profile. With PostgreSQL/pgvector, verify the vector type, dimensionality, and matching operator class/index.
3. **Re-embed documents:** run ingestion with the new profile's document encoder. Retain document IDs, sources, and metadata needed for cross-checking.
4. **Verify completeness:** count documents and chunks, and check for null vectors, dimensionality, norms, and profile IDs.
5. **Evaluate retrieval:** run the same set of questions and relevance labels against the old and new profiles; compare quality, latency, and cost.
6. **Shift traffic:** route queries to the new profile only after both document data and the query encoder are ready.
7. **Keep rollback capability:** retain the old index during a monitoring window before scheduling deletion per your retention policy.

Never switch only the query encoder to a new model while the store still holds old document vectors, unless the provider explicitly confirms the two versions are compatible. If running in parallel, each profile needs its own query path and vector store—or a partitioning mechanism ensuring queries only compare compatible vectors.

### Example with PostgreSQL and pgvector

pgvector stores vectors in a column with a defined dimensionality. For instance, a table using 1,536-dimensional vectors can be dedicated to a single profile:

~~~sql
CREATE TABLE support_chunks_v2 (
    id BIGSERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL,
    embedding_profile VARCHAR(100) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
~~~

The `VECTOR` data type in this example represents pgvector's vector type. Choose dimensionality based on the actual model. Create an index matching the chosen metric, such as HNSW for cosine distance:

~~~sql
CREATE INDEX support_chunks_v2_embedding_hnsw
ON support_chunks_v2
USING hnsw (embedding vector_cosine_ops);
~~~

When querying, use query embeddings from the profile corresponding to this table. Filtering on `embedding_profile` can assist data governance, but the safest approach remains designing storage boundaries and application configuration so incompatible profiles can never be accidentally cross-compared.

## 8. Testing and evaluating compatibility

Do not rely merely on the application starting up without errors. Verify from vector creation all the way through result quality.

### Vector structure checks

- Document vector dimensionality matches the schema.
- Query vector dimensionality matches the active search profile.
- Every component is a finite number, free of NaN or infinity.
- Norm adheres to the chosen convention if the pipeline requires normalization.
- Model ID, revision, and profile ID are recorded accurately.
- Document encoder and query encoder are the same model or an encoder pair designed to be compatible.

### Retrieval behavior checks

Build an evaluation set consisting of real-world questions, labeled relevant documents, and easily confused distractors. For each profile:

1. Run the same query set.
2. Check whether relevant documents appear in the top-k.
3. Check the ranking order of relevant documents.
4. Inspect some of the highest-similarity results to catch anomalous content.
5. Measure latency and embedding/search cost.

Common metrics:

| Metric | Meaning |
|---|---|
| Recall@k | Proportion of relevant documents found in top-k |
| Precision@k | Proportion of top-k documents that are actually relevant |
| MRR | Position of the first relevant result |
| nDCG@k | Ranking order quality when relevance has multiple graded levels |
| Latency | Query response time |

If a new profile yields higher similarity scores yet Recall@k or nDCG drops, do not conclude the new model is better based on raw scores alone. Cosine scores from two different models do not necessarily share the same distribution or threshold semantics.

### Canary checks and operational logging

During rollout, logs should capture profile ID, model revision, dimensionality, metric, top-k, and query latency. Avoid logging full sensitive contents of questions or documents unnecessarily. Track:

- Query failure rate caused by dimension or configuration mismatches.
- Rate of queries finding no results meeting business thresholds.
- Distribution of similarity/distance scores per profile.
- Embedding duration, query duration, and cost per call.
- Downstream response quality on controlled evaluation suites.

Score thresholds must be calibrated per profile. Never copy a threshold verbatim from an old model to a new model without evaluating it first.

## 9. Common mistakes

| Mistake | Why it happens | Prevention |
|---|---|---|
| Using a new model for queries while keeping old document vectors | The two sides may reside in different spaces | Re-embed documents or use versions confirmed compatible |
| Assuming same dimensionality is enough | Dimensionality only describes array length | Manage model/revision and profiles |
| Normalizing to try to reconcile two different models | Normalization only adjusts magnitude, not coordinate alignment | Use compatible encoders or build a separately evaluated alignment process |
| Using wrong query/document instructions | Ignoring asymmetric retrieval design | Apply the proper task type to each side |
| Changing chunking without evaluating | The indexed content unit has changed | Version chunking and re-run retrieval evaluation |
| Mixing multiple profiles in one index | Similarity search compares vectors across spaces | Separate collections/indexes or partition cleanly |
| Reusing old similarity thresholds | Score distributions can differ across models | Calibrate thresholds per profile |
| Only checking whether the application runs | Compatibility bugs rarely throw exceptions | Track retrieval metrics and inspect sample results |

## Key takeaways

- An embedding space encompasses both dimensionality and how a model assigns geometric meaning to coordinates.
- Same dimensionality is a storage requirement, not proof that two models are compatible.
- Documents and queries must use the same model/configuration or a document-query encoder pair designed to work together.
- Prompts, task types, preprocessing, dimensionality, normalization, and metrics must all be explicitly managed.
- In Spring AI, `VectorStore` configuration must ensure ingestion and similarity search use the proper embedding profile.
- When changing models or pipelines, create a new profile/index, re-embed documents, evaluate, and shift traffic in a controlled manner.
- Monitor top-k quality, latency, and cost instead of relying only on similarity scores or whether queries execute without errors.
