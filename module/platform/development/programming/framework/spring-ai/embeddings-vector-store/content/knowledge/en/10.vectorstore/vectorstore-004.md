# When VectorStore Calls EmbeddingModel During Write and Search

In a Spring AI application, `EmbeddingModel` converts text into numeric vectors, while `VectorStore` manages storing and searching those vectors. The two abstractions collaborate at two main points: when adding documents to the store and when searching with a query. Understanding exactly when calls happen avoids double embedding, controls costs, and ensures document vectors remain compatible with query vectors.

In a typical Spring AI `VectorStore` integration, the application passes `Document` objects or a text query to the vector store. The vector store uses its configured `EmbeddingModel` to generate vectors before writing or searching. Consequently, business services normally only need to call `vectorStore.add(...)` and `vectorStore.similaritySearch(...)`; they do not need to call the embedding model manually before each operation.

## 1. Roles of the Two Components

`EmbeddingModel` is responsible for representing text as vectors. The output is a sequence of floating-point numbers encoding features learned by the model. Texts with similar meaning tend to produce vectors that are close under the space and metric the model was trained for.

`VectorStore` is responsible for managing documents together with embeddings and metadata. Depending on the implementation, it persists content, vectors, IDs, and metadata in PGvector, Redis, Elasticsearch, another vector database, or a compatible storage service.

| Component | Typical Input | Output or Effect |
|---|---|---|
| `EmbeddingModel` | Text or list of texts | One or more embedding vectors |
| `VectorStore.add(...)` | List of `Document` | Generates embeddings for content then stores document/vector/metadata |
| `VectorStore.similaritySearch(...)` | `SearchRequest` containing query text and search options | Generates query embedding then finds nearest vectors |
| `VectorStore.delete(...)` | Document IDs or deletion criteria per implementation | Deletes records; normally does not generate embeddings |

In the standard model, the vector store holds a reference to `EmbeddingModel` via constructor or builder. The application configures this relationship once when defining the bean. Creating the bean does not mean the model has already embedded any documents; embedding calls typically occur only when the write or search pipeline executes.

## 2. When Writing Documents: VectorStore Calls EmbeddingModel

When the application calls `VectorStore.add(List<Document>)`, the vector store needs a vector for each document's content before writing it to the vector index. In standard Spring AI integrations, the vector store forwards the document text to `EmbeddingModel`, receives the vector, and writes the required data to the backend.

High-level processing flow:

```mermaid
sequenceDiagram
    participant App as Ingestion service
    participant VS as VectorStore
    participant EM as EmbeddingModel
    participant DB as Vector database
    App->>VS: add(documents)
    VS->>EM: embed(document text)
    EM-->>VS: embedding vector(s)
    VS->>DB: store ID, text, vector, metadata
    DB-->>VS: write result
    VS-->>App: complete or report error
```

Example:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexGuide() {
        Document document = new Document(
                "Spring Boot configures a datasource using a JDBC URL and credentials.",
                Map.of(
                        "sourceId", "spring-datasource-guide",
                        "section", "configuration",
                        "language", "en"));

        vectorStore.add(List.of(document));
    }
}
```

In this example, `KnowledgeIngestionService` does not call `embeddingModel.embed(...)`. Calling `add` initiates the write workflow; the vector store uses its configured model to generate embeddings for the document content. Then the backend stores the vector alongside text and metadata according to the implementation's capabilities.

If the pipeline has split a document into multiple chunks, each chunk is typically represented as a `Document` and passed to `add`. The number of generated vectors corresponds to the number of indexed documents/chunks, unless the implementation performs custom filtering, merging, or handling.

## 3. When Searching by Question: VectorStore Continues Calling EmbeddingModel

When the application calls `VectorStore.similaritySearch(SearchRequest)`, the request typically holds a text question. The vector store must convert that question into a vector to compare against stored vectors. It invokes `EmbeddingModel` to generate a query embedding, then sends that vector to the backend to run nearest-neighbor search.

Processing flow:

```mermaid
sequenceDiagram
    participant App as Search service
    participant VS as VectorStore
    participant EM as EmbeddingModel
    participant DB as Vector database
    App->>VS: similaritySearch(SearchRequest)
    VS->>EM: embed(query text)
    EM-->>VS: query vector
    VS->>DB: nearest-neighbor search + filters
    DB-->>VS: top-k document/vector matches
    VS-->>App: List<Document>
```

Example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class KnowledgeSearchService {

    private final VectorStore vectorStore;

    KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

In this flow, `EmbeddingModel` is called to produce a vector for `question`. The backend does not match wording literally; it compares the query vector against indexed vectors using the configured distance metric and returns matching documents.

This also explains why the models used at write time and search time must be compatible. If documents are embedded with model A while questions are embedded with model B, the two vectors may occupy different representation spaces. Even if they share the same dimensionality, distance comparisons can become meaningless.

## 4. Configuring VectorStore with EmbeddingModel

A vector store needs to know which model to use for generating document and query vectors. With PGvector, configuration typically passes `EmbeddingModel` into the `PgVectorStore` builder:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
class VectorStoreConfiguration {

    @Bean
    VectorStore knowledgeVectorStore(
            JdbcTemplate jdbcTemplate,
            EmbeddingModel embeddingModel) {

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .dimensions(768)
                .build();
    }
}
```

This example assumes an embedding model producing 768-dimensional vectors. That number is illustrative; you must configure the actual dimensionality of your model and PGvector schema. Builder methods, packages, and schema initialization options depend on the Spring AI release in use. Align dependencies via the BOM and verify the API for your exact version.

Once the bean is configured, services can inject `VectorStore`. If the application defines multiple embedding models or vector stores, use `@Qualifier` to pair them properly. Never let a search service accidentally use a store wired to a mismatched domain model.

## 5. Which Operations Invoke EmbeddingModel?

Not every `VectorStore` operation generates embeddings. Distinguish operations that process new content from operations that manage existing data.

| Operation | Calls EmbeddingModel? | Explanation |
|---|---|---|
| `add(documents)` | Yes, in standard VectorStore flows | Generates vectors for document text before storing |
| `similaritySearch(request)` with query text | Yes | Generates query vector before similarity search |
| `delete(ids)` | No | Deletes records with known IDs; no new vector needed |
| Delete by metadata/filter | Usually no | Backend filters and deletes matching records |
| Reading or listing stored data | No | Reads existing stored data only |
| Inspecting metadata/schema | No | No need to vectorize text |
| Keyword-only search | No, unless running a semantic branch | Text search over keyword indexes |

Implementations may offer additional APIs, such as searching with pre-computed vectors or relying on provider-side server embedding mechanisms. Those cases depend on the specific vector store and provider contract. The table above describes the standard `VectorStore` flow taking text-bearing `Document` and `SearchRequest` objects.

## 6. Why Avoid Manual Embedding Before Calling VectorStore.add?

A common mistake is calling `EmbeddingModel` directly in a service and then calling `VectorStore.add(document)` as if the newly created vector will be reused. In standard integrations, `VectorStore.add` generates embeddings from text itself. If the application calls `embed` beforehand without routing that vector into a specialized raw-vector write API, the system ends up embedding twice.

Unnecessary example:

```java
float[] vector = embeddingModel.embed(document.getText());

// With a standard VectorStore, calling add still generates embeddings.
vectorStore.add(List.of(document));
```

In this snippet, the `vector` variable is never passed to `vectorStore.add`. The initial `embed` call only adds extra processing, latency, and potentially provider cost.

Recommended standard usage:

```java
vectorStore.add(List.of(document));
```

Only call `EmbeddingModel` directly when the application genuinely needs the vector outside the `VectorStore` flow, such as for calculations, dimension checks, experimental comparisons, or sending to a vector database API that accepts pre-computed vectors. If you need to manage and persist pre-computed vectors manually, use the backend's raw-vector API or a dedicated repository; do not assume `VectorStore.add(Document)` will accept and reuse an application-computed vector.

## 7. Batch Embedding When Writing Many Documents

A single ingestion run may produce hundreds or thousands of chunks. Calling `add` one document at a time can generate many small requests and high overhead. Many embedding providers and vector stores support batch processing, though batch sizes, token limits, and request chunking depend on the implementation.

Example sending multiple chunks at once:

```java
List<Document> chunks = textSplitter.split(sourceDocument);

// VectorStore is responsible for generating embeddings and writing chunks.
vectorStore.add(chunks);
```

Logically, each chunk needs an embedding. An implementation may group multiple texts into a single batch embedding request, split them into smaller batches, or process sequentially. Therefore, do not assume a single `add` call always corresponds to exactly one HTTP request to the embedding provider.

When choosing batch sizes, consider:

- Provider input count and total token limits.
- Maximum request size and timeout windows.
- Memory footprint when holding intermediate text lists and vectors.
- Vector database batch write throughput.
- Retry strategy when a batch fails.
- Idempotency guarantees when re-running ingestion.

If a large batch fails, know whether the implementation can retry the whole batch or must split into smaller pieces to isolate a failing document. For large datasets, pipelines should process in bounded batches, checkpoint progress, and use stable IDs to prevent duplicate records.

## 8. Batching and Caching at Search Time

In a typical search request, one text question yields one query embedding. If an application runs many independent queries, embedding call volume scales with query count. Some providers support batch embedding, though standard `similaritySearch` normally represents a single search per `SearchRequest`.

When identical requests recur frequently, caching query embeddings can reduce model calls. However, the cache key must include at least the model ID/revision, normalized query text, and any preprocessing parameters affecting the embedding. When changing models or preprocessing, invalidate old cache entries.

Use caching only when permitted by data policies. Queries may contain sensitive information or depend on user/tenant context. Never share caches if doing so could leak query text or bypass access scopes. Even when a query embedding is cached, the backend must still enforce filters and authorization on every request.

## 9. Does Metadata Filtering Call EmbeddingModel?

Metadata filters restrict which documents the vector database evaluates, such as searching only documents belonging to the current tenant, `PUBLISHED` status, or `manual` type. Filter predicates themselves do not require generating embeddings.

For semantic search, the flow typically has two parts:

1. `EmbeddingModel` converts the question into a vector.
2. The vector store sends the vector along with metadata filters to the backend to search within matching records.

Example:

```java
SearchRequest request = SearchRequest.builder()
        .query("How to configure a PostgreSQL connection?")
        .topK(5)
        .filterExpression("tenantId == 'tenant-a' && status == 'PUBLISHED'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Here, the question still needs embedding because this is a semantic search. `filterExpression` narrows records at the backend; it is not sent through `EmbeddingModel` for vectorization. Supported filter syntax and operators depend on the vector store implementation. Verify expressions, metadata data types, and backend filtering capabilities before deployment.

Filters do not replace authorization. Tenant or access permissions must be resolved from an authenticated context, never blindly trusting values sent by the client.

## 10. What Happens If EmbeddingModel or the Vector Database Fails?

At write time, failures can happen if the provider is unresponsive, the model rejects inputs, rate limits are exceeded, or the vector database fails to persist data. At search time, an embedding failure leaves the vector store without a query vector; a backend failure prevents nearest-neighbor search from completing.

| Failure Point | Possible Symptoms | Resolution |
|---|---|---|
| Embedding provider on write | Cannot generate vectors for one or more chunks | Check model, credentials, input limits, timeouts, and rate limits; retry with bounds |
| Vector database on write | Embeddings succeed but records fail to save | Check connectivity, schema, dimensions, indexes, and transactions; retry with stable IDs |
| Embedding provider on search | Cannot generate query vector | Surface an observable error; do not return an empty list as if nothing matched |
| Vector database on search | Query vector exists but backend fails to return results | Inspect backend, indexes, filter expressions, and timeouts |
| Dimension mismatch | Backend rejects inserts or searches | Reconcile model dimensions against vector schema |

Do not swallow embedding errors and return empty results. Users must be able to distinguish "no matching documents found" from "the system could not execute the search." Logs should capture error category, model, batch number, and correlation ID; avoid logging full document bodies or sensitive queries.

## 11. Dimensionality and Embedding Model Consistency

Vector databases usually require columns or collections with a fixed dimensionality. This dimension must match the vectors returned by `EmbeddingModel`. If the model emits 768-dimensional vectors while the table declares 1536 dimensions, writes or searches will fail.

Beyond dimensionality, document vectors and query vectors must be produced by a compatible model and configuration. Attributes to keep consistent include:

- Provider and model ID.
- Specific model revision or version.
- Output dimensionality and vector truncation options, if any.
- Preprocessing rules, normalization, and task prefixes if required by the model.
- Input language and content handling.

You cannot assume two embedding models are compatible simply because they emit vectors of the same dimensionality. When switching models, re-embed documents, build appropriate indexes, evaluate retrieval, and cut queries over to the new index. Never mix old and new vectors in the same search space without verified compatibility.

## 12. Distinguishing Injected EmbeddingModel from Invoked Calls

When Spring initializes the application, dependency injection instantiates or supplies the `EmbeddingModel` bean and wires it into the `VectorStore` configuration. This is the wiring step. It does not necessarily send text to the provider.

Actual calls normally happen when:

- The pipeline calls `vectorStore.add(...)` to index documents.
- A search service calls `vectorStore.similaritySearch(...)` with a text query.
- A service explicitly calls `embeddingModel.embed(...)` for its own needs.

Steps like schema initialization, database index creation, deletion by ID, or reading metadata do not generate embeddings simply because an `EmbeddingModel` bean is injected. However, a specific implementation might perform its own startup behavior; inspect provider docs and logs if it runs warm-up or health checks.

This distinction is helpful when analyzing startup costs, first-request latency, and provider connection errors. If an application merely starts up without ingesting or searching, do not assume embeddings already exist for your data.

## 13. Measuring Call Volume and Optimizing Costs

Embedding costs depend on text volume, total tokens, model choice, batch size, and provider pricing rules. In ingestion pipelines, total embedded text typically tracks chunk count and chunk length. For queries, each new question can trigger an additional query embedding.

Track the following metrics:

- Number of documents and chunks sent to `VectorStore.add`.
- Total embedding input tokens per batch if exposed by the provider.
- Request count and retry count to the embedding provider.
- Embedding latency separated from database query latency.
- Query embedding volume by tenant or business workflow.
- Query cache hit rate, if caching is enabled.
- Periodic ingestion cost and search cost under real traffic.

Ways to reduce costs:

1. Ingest only new or changed documents, using content hashes to skip re-embedding unchanged content.
2. Choose reasonable chunk sizes to avoid generating excessive tiny vectors or overly long segments.
3. Batch within provider limits to minimize per-request overhead.
4. Cache embeddings for immutable content if data policies allow.
5. Choose a model that meets retrieval quality targets at an appropriate cost.
6. Monitor retries and failures so a broken batch does not repeatedly trigger calls.

Do not optimize by skipping query embedding generation during semantic search, because the vector store needs to represent the query in the same space as documents. If you want embedding-free search, choose keyword/full-text search or an explicitly designed hybrid branch.

## 14. Integration Verification Checklist

When integrating `EmbeddingModel` with `VectorStore`, verify in sequence:

1. Confirm the Spring context creates the expected `EmbeddingModel` and `VectorStore` beans.
2. Write a sample `Document` via `vectorStore.add(...)` and verify the record and vector appear in the backend.
3. Send a matching query via `similaritySearch(...)` and confirm the document is retrieved.
4. Try an unrelated query to check ranking and similarity thresholds if supported by the implementation.
5. Test metadata filters to verify the backend restricts the search scope accurately.
6. Verify vector dimensions in both the schema and model output.
7. Disable or misconfigure the embedding endpoint in a test environment to confirm errors surface clearly.
8. Inspect logs/metrics to separate embedding duration from database query duration.

Minimal integration test example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class VectorStoreEmbeddingIntegrationTest {

    @Autowired
    VectorStore vectorStore;

    @Test
    void shouldIndexAndRetrieveDocument() {
        Document document = new Document(
                "Spring AI VectorStore uses EmbeddingModel to generate vectors for documents.");

        vectorStore.add(List.of(document));

        List<Document> results = vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query("Which component generates embeddings for documents?")
                        .topK(3)
                        .build());

        assertThat(results).isNotEmpty();
    }
}
```

The test requires a configured embedding provider and vector database, or an appropriate testcontainer/test double. In CI, a local model or mock embedding model can verify wiring; complement this with integration tests against a real provider to confirm request/response behavior and dimensions.

## 15. Common Pitfalls

- **Embedding manually before calling `add`:** produces an unused embedding, then the vector store embeds it again.
- **Using two different models for write and search:** query vectors lie in a different space from document vectors.
- **Confusing wiring with actual calls:** an injected bean does not mean the model processed data at startup.
- **Treating metadata filters as embedding inputs:** filters are evaluated as query predicates, not vectorized text.
- **Assuming delete requires embeddings:** deletion by ID or condition typically acts solely on stored records.
- **Unbounded batching:** a single huge `add` call can exceed provider limits or cause timeouts.
- **Conflating embedding errors with database errors:** returning empty results masks outages as missing data.
- **Checking dimensions only:** matching dimensionality does not guarantee compatibility between two models.
- **Measuring total latency without breakdown:** makes it hard to tell if slowness comes from embedding generation or vector search.

## 16. Rules of Thumb When Using VectorStore

With standard Spring AI integrations, keep three rules in mind:

1. **Writing documents:** call `vectorStore.add(documents)`; the vector store uses `EmbeddingModel` to generate embeddings for content before persisting.
2. **Searching by question:** call `vectorStore.similaritySearch(request)`; the vector store uses the same `EmbeddingModel` to generate the query embedding before searching.
3. **Managing records:** operations like deleting by ID, reading metadata, or applying filters do not require generating new embeddings.

If the application needs to produce vectors itself, call `EmbeddingModel` directly only for a clear purpose and use an API that accepts pre-computed vectors. When configuring multiple providers or vector stores, pair models and stores accurately, keep model IDs and dimensions consistent, and measure call counts to manage costs. This provides a clear, efficient pattern for `EmbeddingModel` and `VectorStore` across Spring AI ingestion and semantic search pipelines.
