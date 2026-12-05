# The Role of SimpleVectorStore in Learning and Testing

`SimpleVectorStore` is an implementation that stores vectors directly in the memory of the Java process. It implements Spring AI's `VectorStore` contract, so you can add `Document` instances, perform similarity search, and delete data using familiar APIs without setting up PostgreSQL, PGvector, or a separate vector database service.

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, `SimpleVectorStore` is suitable for learning the vector data lifecycle, experimenting with `EmbeddingModel`, verifying metadata filters, and writing tests for services that depend on `VectorStore`. It is a learning and testing tool; the Spring AI documentation explicitly states that this implementation is intended only for testing or demonstration and is not designed for production operation.

## 1. What is SimpleVectorStore?

`SimpleVectorStore` is a simple vector store running inside the same JVM as the application. The current implementation uses a `ConcurrentHashMap` to hold data keyed by `Document` ID. Each entry stores the text content, metadata, and corresponding embedding vector.

When the application calls `add`, the store uses the `EmbeddingModel` passed into the builder to generate vectors for the document content and stores the results in the map. When calling `similaritySearch`, the store creates an embedding for the query and compares it against the stored vectors. Search uses cosine similarity across all currently stored vectors; metadata filters are evaluated using `SimpleVectorStoreFilterExpressionEvaluator`.

Key characteristics:

| Characteristic | Meaning |
|---|---|
| In-memory storage | Data resides in the memory of the Java process. |
| Storage structure | `ConcurrentHashMap`, keyed by Document ID. |
| Embedding | Uses the `EmbeddingModel` provided when creating the store. |
| Search | Cosine similarity across all vectors in the store. |
| Metadata filter | Supports filtering by `Document` metadata. |
| Save/restore | Provides `save(File)` and `load(File)` or `load(Resource)` APIs using JSON. |
| Purpose | Learning, demos, and testing. |

Using `ConcurrentHashMap` enables the map structure to support concurrent operations at the collection level. That does not turn `SimpleVectorStore` into a database with transactions, replication, backup, durability, or the ability to share data across multiple instances.

## 2. Where Does SimpleVectorStore Fit in Spring AI Architecture?

The application works against the `VectorStore` interface, while `SimpleVectorStore` is a concrete implementation. `EmbeddingModel` is responsible for turning text into vectors; the vector store holds the vectors along with content and metadata, and performs search.

```mermaid
flowchart TD
    A["Document / text"] --> B["VectorStore.add()"]
    B --> C["EmbeddingModel"]
    C --> D["Embedding vector"]
    D --> E["SimpleVectorStore"]
    E --> F["ConcurrentHashMap in JVM"]

    Q["Query"] --> R["similaritySearch()"]
    R --> C
    C --> V["Query embedding"]
    V --> S["Cosine similarity over vectors"]
    F --> S
    S --> H["Top K Documents"]
```

From a business service's perspective, you can inject `VectorStore` without depending directly on a concrete class. This makes it possible to switch from an in-memory store to PGvector or another backend via bean configuration, while most of the logic calling `add`, `similaritySearch`, and `delete` can remain unchanged.

However, different backends do not necessarily share the same limits, score interpretation, filtering capabilities, or behavior on duplicate IDs. When swapping implementations, you must re-test the behaviors that the application relies on.

## 3. Creating a SimpleVectorStore

To create a store, provide an `EmbeddingModel` to the builder:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;

SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel)
    .build();
```

`EmbeddingModel` must be compatible with the model used to generate query vectors and data vectors. If you ingest documents with model A but search with model B, the vectors may lie in different embedding spaces and cosine results will no longer carry semantic meaning.

### 3.1. Registering a Bean by Spring Profile

In a Spring Boot application, you can register `SimpleVectorStore` only under the `local` or `test` profile:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile({"local", "test"})
public class LocalVectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

When running the corresponding profile, Spring injects this `VectorStore` bean into the indexing service and query service. In the production profile, configure an implementation suited to your storage and operational requirements, such as `PgVectorStore`.

Ensure that each application context has only one default `VectorStore` bean, or explicitly configure which bean gets injected. If you accidentally register both the local store and the production store at the same time, Spring may fail with a multiple matching beans error or the application may use the wrong implementation.

### 3.2. Dependencies and Versions

`SimpleVectorStore` belongs to the `org.springframework.ai.vectorstore` package. Use the module/starter containing the vector-store API from the exact Spring AI line managed by your project's BOM. Do not mix artifacts across different Spring AI versions.

Some test helpers were added in newer versions. Before using a test helper class or new API, verify that it is present in your project's current BOM version.

## 4. Adding Documents to the Store

A `Document` contains an ID, text, and metadata. Example:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> documents = List.of(
    new Document(
        "guide-pgvector-001",
        "PGvector adds the vector data type and distance operators to PostgreSQL.",
        Map.of(
            "category", "database",
            "sourceId", "postgres-guide",
            "section", "pgvector"
        )
    ),
    new Document(
        "guide-embedding-002",
        "EmbeddingModel converts text into numeric vectors for semantic comparison.",
        Map.of(
            "category", "ai",
            "sourceId", "spring-ai-guide",
            "section", "embedding"
        )
    )
);

vectorStore.add(documents);
```

When `add` is called, `SimpleVectorStore` uses the configured `EmbeddingModel` to generate embeddings from the `Document` content, then stores the text, metadata, and vector. Therefore, your code does not need to call `embeddingModel.embed(...)` first and then call `add`; doing both may generate embeddings twice.

IDs should be stable and unique within the scope of the store. Metadata should include fields needed for retrieval such as `sourceId`, `category`, `tenantId`, `page`, or `revision`. Do not store secrets or unnecessary sensitive data in text/metadata, especially if you use the JSON export feature.

## 5. Similarity Search

After adding data, use `similaritySearch` to find `Document` instances close to a query:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("How to store and search vectors in PostgreSQL?")
    .topK(5)
    .similarityThreshold(0.65)
    .build();

List<Document> results = vectorStore.similaritySearch(request);

for (Document result : results) {
    System.out.println(result.getId());
    System.out.println(result.getScore());
    System.out.println(result.getText());
}
```

`topK` limits the maximum number of results. `similarityThreshold` filters out results with similarity below the threshold according to the API semantics. In `SimpleVectorStore`, comparison is based on cosine similarity.

Returned results typically carry an ID, text, metadata, and score. The score is not the probability that an answer is correct. It reflects how close two vectors are under the metric being used. When switching embedding models or backends, recalibrate the threshold rather than keeping the same number and assuming its meaning is unchanged.

## 6. Trying Metadata Filters

`SimpleVectorStore` supports filter expressions over metadata. For example, searching only within the database document group:

```java
SearchRequest request = SearchRequest.builder()
    .query("How to store vectors in PostgreSQL")
    .topK(5)
    .similarityThresholdAll()
    .filterExpression("category == 'database'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Filters help hands-on labs verify metadata storage and narrow result scope. For multi-tenant data, filter values must be constructed from the server-authenticated identity; never accept raw filter expressions sent directly by the client.

`SimpleVectorStore`'s filter evaluator is useful for learning syntax and testing basic logic. However, do not treat a working filter here as proof that every production backend shares the same syntax, data types, or semantics. Run contract/integration tests against the actual vector store your application deploys.

## 7. Deleting Data

You can delete one or more documents by ID:

```java
vectorStore.delete(List.of(
    "guide-pgvector-001",
    "guide-embedding-002"
));
```

Or delete by metadata filter if the implementation supports the corresponding expression:

```java
vectorStore.delete("category == 'database'");
```

In your lab exercises, try adding data, searching, deleting by ID, and searching again to observe the document lifecycle. When building a real application, manage revisions and chunk IDs carefully so you do not accidentally delete data belonging to another source or version.

## 8. Saving and Restoring with JSON

Although the store primarily keeps data in memory, `SimpleVectorStore` provides APIs to save a snapshot to a JSON file and reload data back into memory:

- `save(File)`: serializes the store contents to JSON.
- `load(File)`: reads JSON from a file and reloads it into the store.
- `load(Resource)`: loads from a Spring `Resource`.

Example:

```java
import java.io.File;

import org.springframework.ai.vectorstore.SimpleVectorStore;

// save/load are APIs specific to SimpleVectorStore, not part of the VectorStore interface.
// Assume embeddingModel is already injected or configured in the application.
SimpleVectorStore vectorStore = SimpleVectorStore.builder(embeddingModel).build();
File snapshot = new File("./data/simple-vector-store.json");

// Save the current Documents, metadata, and vectors.
vectorStore.save(snapshot);

// Create a new store using the same embedding model.
SimpleVectorStore restoredStore = SimpleVectorStore.builder(embeddingModel)
    .build();

// Restore snapshot contents into memory.
restoredStore.load(snapshot);
```

The `./data` directory must exist and the Java process must have write permissions. On restart, the application must explicitly call `load` if it wants to reload the snapshot. When data changes, the application must also explicitly call `save` at an appropriate point; do not assume every change is automatically persisted to the file.

JSON snapshots are useful for demos or lab exercises that need to preserve data across runs. They do not replace a database with transactions, backup/restore mechanisms, access control, multi-replica synchronization, or crash recovery if the process stops mid-write. If the snapshot contains sensitive text and metadata, you must control file permissions, storage location, backups, and retention period.

## 9. What Can You Learn Using SimpleVectorStore?

Because you do not need to spin up a separate vector database, you can focus on the core concepts of Spring AI.

### 9.1. Understanding the Document Lifecycle

Try the following in order:

1. Create a `Document` with an ID, text, and metadata.
2. Call `add` to generate embeddings and store it.
3. Call `similaritySearch` with various queries.
4. Vary `topK`, threshold, and metadata filters.
5. Delete a document by ID and verify the results.
6. Save a snapshot, create a new store, and restore it with `load`.

Observe the ID, text, metadata, and score in each result. This exercise helps clarify that a vector store holds both the content to return and the vectors used for searching.

### 9.2. Experimenting with Chunking

Take a long document and create two chunk sets with different sizes. Ingest each set into separate stores and compare:

- The number of vectors generated.
- The length and context of each chunk.
- The results returned for the same set of queries.
- The impact of overlap and heading metadata.

SimpleVectorStore is well suited for observing chunking effects at a small scale. It does not replace performance or quality benchmarks on a large corpus.

### 9.3. Experimenting with Metadata Filters

Create Documents belonging to groups `database`, `ai`, and `security`. Run the same query with different filters to verify:

- Whether metadata is preserved after adding.
- Whether the filter selects the expected group.
- Whether results can be fewer than `topK` when the filter condition excludes most of the data.
- How missing fields or mismatched types behave.

This is a fast way to understand filtering before moving to PGvector or another backend.

## 10. Using SimpleVectorStore in Unit Tests

A major benefit is that service tests can run without spinning up PostgreSQL/PGvector or calling an external vector database. You can create a store directly in the test, load a few sample Documents, and assert the results.

Example using the `FixedDimensionEmbeddingModel` helper available in Spring AI 2.1:

```java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.test.vectorstore.FixedDimensionEmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;

import static org.assertj.core.api.Assertions.assertThat;

class SimpleVectorStoreTest {

    @Test
    void addsFiltersAndDeletesDocuments() {
        var embeddingModel = new FixedDimensionEmbeddingModel(3);
        var store = SimpleVectorStore.builder(embeddingModel).build();

        store.add(List.of(
            new Document(
                "doc-db",
                "PGvector stores vectors in PostgreSQL.",
                Map.of("category", "database")
            ),
            new Document(
                "doc-ai",
                "EmbeddingModel generates vectors from text.",
                Map.of("category", "ai")
            )
        ));

        var request = SearchRequest.builder()
            .query("Explore vector stores")
            .topK(10)
            .similarityThresholdAll()
            .filterExpression("category == 'database'")
            .build();

        var results = store.similaritySearch(request);

        assertThat(results)
            .extracting(Document::getId)
            .containsExactly("doc-db");

        store.delete(List.of("doc-db"));

        var remaining = store.similaritySearch(
            SearchRequest.builder()
                .query("Explore vector stores")
                .topK(10)
                .similarityThresholdAll()
                .build()
        );

        assertThat(remaining)
            .extracting(Document::getId)
            .containsExactly("doc-ai");
    }
}
```

`FixedDimensionEmbeddingModel` generates constant vectors with a fixed number of dimensions. It is useful for testing API call flows, storage, filtering, and deletion without needing an API key. Because the vectors do not represent semantic differences between texts, this helper is **not suitable for testing ranking or similarity search quality**. To test ranking, use a deterministic embedding model with output vectors tailored to your test data, or use a real model in an integration test.

If the Spring AI version you are using does not yet include `FixedDimensionEmbeddingModel`, you can create a test double for `EmbeddingModel` or mock the model according to that version's API. Keep unit tests independent of external providers and avoid calling external endpoints in unit tests.

## 11. Testing Save and Restore

You can use JUnit `@TempDir` to test JSON snapshots without writing persistent files into the repository:

```java
import java.util.List;

import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.ai.document.Document;
import org.springframework.ai.test.vectorstore.FixedDimensionEmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;

import static org.assertj.core.api.Assertions.assertThat;

class SimpleVectorStorePersistenceTest {

    @TempDir
    Path tempDir;

    @Test
    void savesAndRestoresSnapshot() {
        var embeddingModel = new FixedDimensionEmbeddingModel(3);
        var original = SimpleVectorStore.builder(embeddingModel).build();

        original.add(List.of(
            new Document("doc-1", "Vector store test document.")
        ));

        var file = tempDir.resolve("vector-store.json").toFile();
        original.save(file);

        var restored = SimpleVectorStore.builder(embeddingModel).build();
        restored.load(file);

        var results = restored.similaritySearch(
            SearchRequest.builder()
                .query("vector store")
                .topK(5)
                .similarityThresholdAll()
                .build()
        );

        assertThat(results)
            .extracting(Document::getId)
            .containsExactly("doc-1");
    }
}
```

This test illustrates how to verify the save/load API. It tests the implementation's serialization/deserialization capability, not data durability like a production database.

## 12. When Should You Use a Real Store in Integration Tests?

`SimpleVectorStore` can test general application logic, but it cannot simulate every characteristic of PGvector, Redis, Qdrant, or other backends. Split tests by scope:

| Test Type | Appropriate Store | What to Verify |
|---|---|---|
| Service unit test | `SimpleVectorStore` or mock `VectorStoreRetriever` | Document mapping, result handling, metadata, and business flow. |
| Basic filter test | `SimpleVectorStore` | General metadata filter syntax and logic. |
| JSON persistence test | `SimpleVectorStore` | The implementation's `save`/`load` behavior. |
| Real embedding test | Local store with configured model or deterministic test model | How the model generates vectors and affects ranking. |
| PGvector integration test | PostgreSQL with PGvector extension | Actual schema, dimensions, metrics, indexes, filters, SQL, and queries. |
| Performance/load test | Production-like backend | Latency, throughput, memory, concurrency, recall, and cost. |

Do not use `SimpleVectorStore` search times to predict PGvector or ANN performance. The simple store scans all vectors in memory; production backends may use indexes, database queries, networking, and other optimization mechanisms.

## 13. Limitations to Understand Before Choosing SimpleVectorStore

### 13.1. Data Is Lost on Process Exit Without Explicit Snapshot Saving

The store keeps data in memory. If the application restarts and does not call `load` from a saved snapshot, previous data will no longer exist in the new instance. Having `save`/`load` does not make it an automatically durable storage engine.

### 13.2. Full-Scan Search Over All Vectors

The API documentation states that similarity search uses cosine similarity across all stored vectors. As the number of vectors grows, each query must inspect more elements. This store is not an example of ANN indexes such as PGvector's HNSW or IVFFlat.

### 13.3. All Data Consumes JVM Memory

In addition to float vectors, each entry holds text, metadata, an ID, and Java object overhead. A large corpus can quickly grow the heap or cause garbage collection pressure. Vector size scales with embedding dimensions and document count.

### 13.4. No State Sharing Across Multiple Instances

Two replicas of the same application have two independent `SimpleVectorStore` instances in two separate JVMs. Adding a document in one instance does not automatically make it visible to the other instance. JSON snapshots also do not provide multi-writer synchronization.

### 13.5. Does Not Replace Database Operational Capabilities

Do not expect this store to provide business transactions, HA, replication, backup policies, database access control, connection pooling, or index administration like a dedicated vector database.

Because of these limitations, the Spring AI documentation recommends using `SimpleVectorStore` only for testing or demonstration.

## 14. Migrating from SimpleVectorStore to PGvector

One benefit of learning with `SimpleVectorStore` is that services can depend on the `VectorStore` interface instead of a concrete class:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeIndexService {

    private final VectorStore vectorStore;

    public KnowledgeIndexService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(List<Document> documents) {
        vectorStore.add(documents);
    }
}
```

In the local/test profile, Spring can inject `SimpleVectorStore`; in the production profile, configuration can inject `PgVectorStore`. The service still calls the same common methods.

Before switching over, check the following:

- Vector dimensions in the PGvector table match the embedding model.
- The distance metric and operator class match how retrieval is evaluated.
- Metadata filters are supported by the backend according to actual data types.
- IDs and behavior when adding documents with duplicate IDs.
- How ANN indexes are created and which parameters need tuning.
- Migration/re-embedding workflows if the model or chunking changes.
- Integration tests confirming ranking, thresholds, filters, deletion, and updates.

Do not rely on `SimpleVectorStore` JSON snapshots as the default production migration mechanism. For a real corpus, build an ingestion/reindexing pipeline from the canonical data source so vectors and metadata can be regenerated according to the chosen model and version.

## 15. Common Pitfalls

- **Using SimpleVectorStore in production:** data lives only in the JVM, search scans all vectors, and database operational capabilities are missing. Choose a durable backend for production workloads.
- **Forgetting to provide an EmbeddingModel:** the builder needs a model to generate embeddings during add and query. Configure a compatible model bean.
- **Using different models for indexing and querying:** vectors are no longer in the same embedding space. Keep the same model/version or regenerate all embeddings.
- **Assuming save/load is automatic:** snapshots are written or loaded only when the application calls the corresponding APIs. Build an explicit lifecycle if you need snapshots for demos.
- **Using FixedDimensionEmbeddingModel to test ranking:** the helper generates constant vectors, so it cannot prove semantic ordering is correct. Use a deterministic model with distinct vectors or a real model.
- **Benchmarking performance with small datasets:** results do not reflect full-scan costs as the corpus grows. Use a production-like backend and scale for performance tests.
- **Assuming ConcurrentHashMap guarantees durability:** the map structure supports concurrent access but does not replace transactions or persistent storage.
- **Leaving multiple VectorStore beans active without disambiguation:** Spring may inject the wrong one or fail with multiple matching beans. Use profiles/qualifiers and explicit bean configuration.
- **Saving sensitive data into JSON snapshots:** the file contains content, metadata, and vectors. Control file access permissions and lifecycle.
- **Assuming filters behave identically across all backends:** production implementations may have differences. Test filters against the actual backend.

## 16. Learning and Testing Checklist

- [ ] Explain that `SimpleVectorStore` is an in-memory implementation of `VectorStore`.
- [ ] Create a store using `SimpleVectorStore.builder(EmbeddingModel).build()`.
- [ ] Add `Document` instances and understand that `EmbeddingModel` is called to generate vectors.
- [ ] Run `similaritySearch` with `topK`, threshold, and metadata filters.
- [ ] Inspect the ID, text, metadata, and score of results.
- [ ] Delete documents by ID and re-verify search results.
- [ ] Save a JSON snapshot with `save(File)` and restore it with `load(File)`.
- [ ] Use the store in unit tests without an external vector database.
- [ ] Distinguish plumbing/filter tests from semantic ranking quality tests.
- [ ] Understand full-scan vector search and JVM memory overhead.
- [ ] Avoid using `SimpleVectorStore` as a production backend or for performance benchmarks.
- [ ] Know how to switch a service to a production implementation via the `VectorStore` interface and re-test backend differences.

## References

- [Spring AI API: SimpleVectorStore 2.1](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SimpleVectorStore.html)
- [Spring AI API: VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI API: SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI API: FixedDimensionEmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/FixedDimensionEmbeddingModel.html)
