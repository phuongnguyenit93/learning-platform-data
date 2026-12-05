# The VectorStore Contract and Component Responsibilities

In a semantic search application, multiple components participate in ingesting documents into a store and retrieving relevant content. The application reads documents and splits them into segments; `EmbeddingModel` converts content into vectors; the backend stores vectors alongside content and metadata; when a user asks a question, the application submits a search request and receives matching `Document` instances. Without clear separation of responsibilities, business code easily becomes coupled to a specific provider or duplicates work that Spring AI already handles.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, `VectorStore` is the central abstraction for storing and retrieving documents by vector. This contract lets the application work with multiple backends through a relatively uniform API, while each backend still has its own connection, indexing, filtering, and operational characteristics. Properly understanding the responsibilities of `VectorStore`, `EmbeddingModel`, `Document`, `SearchRequest`, the backend, and the business layer is the foundation for building a pipeline that is both replaceable and testable.

## 1. What is VectorStore?

`VectorStore` is the Spring AI interface describing common operations against a vector store. The application passes `Document` objects to store, requests data deletion, and searches for documents close to a query by similarity. Concrete implementations connect to backends such as PGvector, Redis, Elasticsearch, Milvus, or other vector services.

A vector store typically manages related pieces of information together:

- **ID:** the identifier of the document or chunk.
- **Content:** the text to return when search results are retrieved.
- **Embedding:** the numeric vector representing content in a multi-dimensional space.
- **Metadata:** attributes used for traceability, categorization, filtering, or presenting results.

During search, the system compares the query vector against stored vectors and returns the closest entries according to the backend's distance metric and configuration. `VectorStore` provides a common entry point; it does not decide which source content is trustworthy, how chunks should be split, or which documents a user is authorized to read.

## 2. Core API Contract

Common operations in `VectorStore` include:

| Operation | Purpose | Key Input/Output |
|---|---|---|
| `add(List<Document>)` | Add documents to the store and generate/store embeddings per integration | List of `Document`; typically returns no value |
| `delete(List<String>)` | Delete documents by a list of IDs | List of IDs |
| `delete(Filter.Expression)` | Delete documents matching a metadata condition if supported by the backend | Filter expression |
| `similaritySearch(SearchRequest)` | Find documents closest to a query | `SearchRequest` and resulting list of `Document` |

Some APIs provide convenience overloads such as `similaritySearch(String query)` to search with default settings. When you need control over result count, similarity threshold, or metadata filtering, construct an explicit `SearchRequest`.

The shared contract keeps the business layer from calling backend-specific SQL statements, index commands, or REST APIs directly. However, actual operation capabilities depend on the implementation. In particular, filter syntax, duplicate ID handling, update behavior, filter-based deletion support, and score information in results can vary. Verify these capabilities against the target backend being deployed.

## 3. Responsibilities of Each Component

A Spring AI pipeline typically includes the following components:

| Component | Primary Responsibility | What Should Not Be Misassigned |
|---|---|---|
| Business/ingestion layer | Select data sources, verify permissions, prepare documents, orchestrate updates and deletions | Should not depend on backend-specific APIs unnecessarily |
| Reader/parser | Read source formats and extract content along with position info | Should not dictate the entire retrieval policy |
| Chunker/transformer | Split documents, enrich context and metadata for each chunk | Should not independently guarantee access control or embedding quality |
| `Document` | Carry ID, text, and metadata through the pipeline | Not the storage repository itself |
| `EmbeddingModel` | Convert content into vectors | Does not manage document lifecycle in the backend |
| `VectorStore` | Provide add, delete, and vector search operations | Does not replace user authentication or data source governance |
| Backend | Store vectors/content/metadata, build indexes, and execute searches | Does not understand business policies unless the application expresses them in queries |

In many Spring AI integrations, `VectorStore` is configured with an `EmbeddingModel`. When `add` is called, the implementation uses the model to generate embeddings for documents; during search, it also generates an embedding for the query text before sending the request to the backend. The application usually only needs to interact through `VectorStore`. Certain backends or specialized architectures may generate embeddings elsewhere; in that case, ensure vectors are written and queried using the same convention.

## 4. Document as the Data Exchange Unit

`Document` is the Spring AI data type used to pass content and metadata between readers, transformers, embedding models, and vector stores. For example:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document chunk = Document.builder()
    .id("leave-policy-0007")
    .text("Employees submit leave requests to their direct manager.")
    .metadata("source_id", "leave-policy")
    .metadata("department", "hr")
    .metadata("page", 7)
    .metadata("chunk_id", "leave-policy-0007")
    .build();
```

The ID allows the application to reference the same chunk across ingestion, update, or deletion runs. If no ID is specified, the framework may generate one automatically; this is convenient for transient data but not always suitable for pipelines that require synchronization and versioned deletion. Choose stable IDs based on source and chunk, and clearly define how to handle changes in source content.

Metadata typically contains `source_id`, `source_revision`, `chunk_id`, `heading_path`, `tenant_id`, document type, or page/line location. Store only necessary fields and ensure data types are compatible with the backend. Metadata used for filtering must come from a trusted source and must not be treated as proof of caller authorization.

## 5. Adding Documents with VectorStore

The example below illustrates a service class adding chunks prepared by a reader and chunker:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexChunks(List<Document> chunks) {
        if (chunks == null || chunks.isEmpty()) {
            return;
        }

        vectorStore.add(chunks);
    }
}
```

The service receives `Document` objects that already have content, IDs, and metadata. When `vectorStore.add(chunks)` is called, the integration typically coordinates with the configured `EmbeddingModel` to generate vectors and write data to the backend.

Before calling `add`, the ingestion layer must ensure:

- Content has been properly extracted and is non-empty.
- Chunks fit within model and backend size limits.
- Metadata has clear provenance, valid data types, and sufficient traceability info.
- IDs are generated according to the application's stability policy.
- The embedding model and vector dimensions are compatible with the target index.

Do not assume `add` behaves identically across all backends when encountering an existing ID. Some implementations support upsert or record replacement; others may throw an error or follow their own rules. If documents need to be re-synchronized, verify the backend semantics and design an explicit delete/re-ingest or upsert workflow.

## 6. Searching with SearchRequest

`SearchRequest` describes a retrieval request. Commonly used fields include:

- `query`: the question or text to find relevant content for.
- `topK`: the maximum desired number of results.
- `similarityThreshold`: the minimum similarity threshold as interpreted by the implementation.
- `filterExpression`: metadata filtering criteria.

Example:

```java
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

    public List<Document> searchHrPolicies(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("department == 'hr'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

In this example, `topK(5)` caps the maximum number of results at five. `similarityThreshold(0.70)` illustrates setting a threshold; the actual value must be calibrated using an evaluation dataset and the distance metric the backend uses. Do not treat `0.70` as a universal threshold for every provider or metric. The filter restricts results to documents whose `department` metadata equals `hr`.

If a filter contains user-supplied values, do not concatenate arbitrary strings directly into the expression. Validate values, map from allowed choices to filter conditions, or use a typed expression API if supported by the integration. Preferably, tenant and access control conditions should be constructed server-side from an authenticated principal.

`similaritySearch` returns a list of `Document` objects. The application can call `getText()` for content and `getMetadata()` to read source, location, or descriptive fields. How backends represent similarity/distance scores in results can differ; if scores are needed for ranking or display, inspect the specific implementation's contract.

## 7. Deleting and Updating Data

Data in the vector store must stay in sync with the source document lifecycle. When a document is deleted, expires, or is replaced by a new version, the application needs to update the corresponding vectors. `VectorStore` provides deletion by ID; some implementations also support deletion by metadata expression.

Example of deleting chunks by managed IDs:

```java
import java.util.List;

public void removeChunks(List<String> chunkIds) {
    if (chunkIds == null || chunkIds.isEmpty()) {
        return;
    }

    vectorStore.delete(chunkIds);
}
```

An update workflow typically involves these steps:

1. Identify the new source revision and the chunks that changed.
2. Create new chunks with IDs and metadata following the chosen convention.
3. Delete or replace old chunks according to backend semantics.
4. Add embeddings for the new chunks.
5. Verify record counts, filters, and representative queries.

Do not assume delete and add operations participate in a single atomic transaction with the business database. If the vector backend and source database are separate systems, design error handling, retries, and reconciliation mechanisms to avoid states where one side is updated while the other has not completed.

## 8. Metadata Filtering and Security Boundaries

Metadata filters help narrow the search set by attributes such as `department`, `tenant_id`, `document_type`, or `status`. They can reduce noise and support data isolation. For instance, when searching HR guidelines, the application queries only documents with `department = hr`.

Filters do not authenticate users on their own. If a client sends `tenant_id` or a department name directly, the application must not treat that value as trustworthy by default. Instead:

- Authenticate the caller before searching.
- Obtain tenant/role/department from the verified identity or a trusted authorization source.
- Construct filters server-side and combine mandatory conditions.
- Prevent clients from bypassing or overriding authorization filters.
- Verify that the backend enforces filters before or during nearest-neighbor search in a manner aligned with security requirements.

For sensitive or multi-tenant data, verify the backend's filtering capabilities, behavior when a filter is unsupported, and how the index handles compound conditions. Do not rely on similarity search results as the final authorization boundary.

## 9. VectorStore and Concrete Backends

`VectorStore` creates an API boundary between the application and the storage system. The backend still determines critical operational characteristics:

| Aspect | Questions to Verify Against the Backend |
|---|---|
| Connectivity | Does it use JDBC, HTTP, SDK, or a managed service? |
| Storage | Are content and metadata stored alongside vectors or separately? |
| Vector dimensions | Are there dimension limits? Does the schema fix dimensions? |
| Indexing | Does it support HNSW, IVF, or other index types? Can indexes be rebuilt? |
| Distance metric | Does it support cosine, inner product, Euclidean, or other metrics? |
| Filtering | Which data types, operators, and compound expressions are supported? |
| Update/delete | Does `add` with duplicate IDs upsert? Is filter-based deletion supported? |
| Operations | What backup/restore, replication, partitioning, batch limits, and monitoring exist? |

An application can migrate from one backend to another with minimal changes in the service layer if it relies only on the common API. However, you still need to migrate data, rebuild indexes, verify metadata filters, recalibrate metrics, and re-evaluate retrieval quality. The abstraction reduces coupling in calling code; it does not automatically make data and configurations compatible across backends.

## 10. Testing the Contract and Actual Behavior

To test a `VectorStore` integration, build a test suite using the same small document set and run it against the target backend. Basic scenarios include:

1. Add a `Document` with ID, text, and metadata.
2. Search with a semantically related question and confirm expected content appears in results.
3. Search with varying `topK` values and verify the result count limit.
4. Apply metadata filters and confirm out-of-scope documents do not appear.
5. Delete by ID and verify the document is no longer retrieved.
6. Test duplicate IDs to observe upsert, replacement, or error behavior.
7. Test metadata with the exact data types and operators the application actually uses.
8. Check behavior when the embedding provider or backend is temporarily unavailable.

Beyond functional testing, evaluate Recall@k, Precision@k, MRR/nDCG, latency, and cost. A backend may return valid results while differing in ranking or retrieval quality from a previous backend due to different metrics, indexes, or filtering mechanisms.

## 11. Common Design Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Letting controllers call backend-specific SDKs | Hard to swap backends and test business logic | Inject `VectorStore` through services |
| Lacking stable IDs | Difficult to update and delete exact chunks | Define IDs from source and chunk revision |
| Assuming `add` is always an upsert | May create duplicate records or errors | Verify backend semantics |
| Using default thresholds without evaluation | May drop good results or return excessive noise | Calibrate per metric and real query sets |
| Trusting client-supplied filters | Risk of cross-tenant data access | Build filter conditions from authenticated identity |
| Not syncing when source data changes | Results contain stale or deleted data | Manage chunk lifecycle and reconciliation |
| Assuming all backends share identical filter syntax | Query errors or filters silently not working as expected | Test and constrain to a verified common feature subset |

## 12. Conclusion

`VectorStore` is the Spring AI contract for adding, deleting, and searching documents by vector. `Document` carries the ID, content, and metadata; `EmbeddingModel` generates vectors; `SearchRequest` describes the query; and the backend stores, indexes, and executes searches. The business layer is responsible for data sources, chunking, IDs, access control, synchronization, and evaluation. Clear separation of responsibilities lets an application use a consistent abstraction while keeping control over important differences across backends.

## Official References

- [Spring AI Vector Database / VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI VectorStore API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI SearchRequest API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI Document API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
