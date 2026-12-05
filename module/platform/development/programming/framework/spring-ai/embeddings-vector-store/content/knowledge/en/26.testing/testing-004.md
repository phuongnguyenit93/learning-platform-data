# Testing Add, Search, Filter, and Delete with SimpleVectorStore

In Spring AI, `VectorStore` provides a unified interface for adding documents, searching by semantic similarity, and managing the lifecycle of indexed documents. `SimpleVectorStore` is a lightweight in-memory implementation suited for learning the workflow, prototyping, and writing tests. This topic belongs to the **Spring AI Embeddings & Vector Store** module: embeddings convert text into vectors, and the vector store holds vectors alongside content and metadata for semantic retrieval.

This lesson focuses on four verifiable operations: adding a `Document`, searching by query, filtering results with metadata, and deleting documents by ID. The examples use the `VectorStore` API so that when migrating to another vector store, most business code stays unchanged.

## 1. The Data Flow to Test

A document inserted into a vector store typically has three parts:

- **ID**: a stable identifier to recognize and delete the right document.
- **Text**: the text content used to generate an embedding and returned in search results.
- **Metadata**: structured attributes such as tenant, document type, publication status, or data source; metadata supports result filtering.

When `add` is called, Spring AI uses `EmbeddingModel` to generate embeddings for the content and stores each document with its vector. During search, the query is also converted into an embedding. The vector store compares the query vector against stored vectors and returns up to `topK` documents satisfying the similarity condition and filters.

```mermaid
flowchart TD
    A["Document source"] --> B["Document: ID, text, metadata"]
    B --> C["EmbeddingModel"]
    C --> D["SimpleVectorStore"]
    E["Query"] --> F["EmbeddingModel"]
    F --> G["Vector search"]
    D --> G
    G --> H["Metadata filtering and ranking"]
    H --> I["List of Documents"]
    J["List of IDs to delete"] --> K["VectorStore.delete"]
    K --> D
```

An important distinction: semantic search answers "which content is close in meaning to the query," whereas metadata filtering narrows the document set by structured attributes. Both mechanisms are commonly combined in a single search.

## 2. Initializing SimpleVectorStore

You can declare a `VectorStore` bean and let Spring inject the `EmbeddingModel` configured in the application:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class VectorStoreConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
```

Using the `VectorStore` type at consumption sites decouples service code from a specific implementation. `SimpleVectorStore` can still be selected in application or test configuration.

This implementation holds data in process memory and is generally suitable for small datasets, illustrative examples, or tests. Across application restarts, do not assume in-memory data persists. For data that needs durable persistence, multi-process access, or large-scale operation, choose a vector store with appropriate storage capabilities, such as PGvector in the Spring AI ecosystem.

## 3. Adding Documents with add

Create `Document` instances with explicit IDs and consistent metadata types:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeIndexer {

    private final VectorStore vectorStore;

    KnowledgeIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexGuides() {
        List<Document> documents = List.of(
            new Document(
                "kb-001",
                "Spring AI supports generating embeddings and storing vectors for semantic search.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "guide",
                    "status", "PUBLISHED"
                )
            ),
            new Document(
                "kb-002",
                "PGvector stores vectors in PostgreSQL and supports similarity queries.",
                Map.of(
                    "tenantId", "tenant-a",
                    "category", "database",
                    "status", "PUBLISHED"
                )
            ),
            new Document(
                "kb-003",
                "Internal document of another tenant about operating procedures.",
                Map.of(
                    "tenantId", "tenant-b",
                    "category", "guide",
                    "status", "PUBLISHED"
                )
            )
        );

        vectorStore.add(documents);
    }
}
```

`add` takes a list of documents. Spring AI generates embeddings for the content before the implementation stores them. Consequently, failures when calling the embedding model, misconfigured credentials, or rate limits from the embedding service can also cause adding documents to fail; integration tests should observe these failures as well.

Maintain stable IDs for the same source document. IDs help reconcile records between the content management system and the vector store, enabling accurate updates or deletions. If re-indexing generates random IDs each time, stale data can coexist alongside new data and produce duplicate search results.

Design metadata intentionally. Field names and value types must be consistent between adding documents and constructing filters. For instance, if `tenantId` is a string, filter expressions must compare against a string; the `status` field should also use a consistent set of values such as `DRAFT` and `PUBLISHED`.

## 4. Searching by Similarity

The simplest approach is calling `similaritySearch` with a `SearchRequest`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeSearchService {

    private final VectorStore vectorStore;

    KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.65)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

Two parameters directly influence results:

- `topK(5)` caps the maximum number of returned documents at five.
- `similarityThreshold(0.65)` sets the minimum similarity threshold according to how the implementation scores similarity.

The threshold value in this example is illustrative only. No single threshold fits every embedding model and data domain. Too low a threshold lets in weakly relevant documents; too high a threshold may filter out useful documents. Select a threshold using a representative set of test queries, then evaluate precision, recall, or result usefulness against application criteria.

When testing results, do not merely assert that the list is non-empty. Check expected document IDs, verify the count does not exceed `topK`, check content relevance, and verify behavior when no documents match the query. If result ordering matters, verify the most relevant document appears first in a test dataset with deterministic embeddings.

## 5. Filtering Results with Metadata

Semantic queries can be combined with a metadata filter expression in `SearchRequest`. The following example searches only documents belonging to `tenant-a`:

```java
List<Document> searchTenantGuides(String question) {
    SearchRequest request = SearchRequest.builder()
        .query(question)
        .topK(10)
        .similarityThreshold(0.60)
        .filterExpression("tenantId == 'tenant-a'")
        .build();

    return vectorStore.similaritySearch(request);
}
```

You can filter on multiple fields, such as fetching only published documents in a specific content category:

```java
SearchRequest request = SearchRequest.builder()
    .query("How to search documents with embeddings")
    .topK(5)
    .filterExpression(
        "tenantId == 'tenant-a' && status == 'PUBLISHED'"
    )
    .build();
```

Expressions must reference the exact stored metadata field names. Strings are enclosed in single quotes; numeric values follow the filter's numeric syntax. Test cases where metadata is missing, wrong-typed, or outside the expected set of values, as those conditions can prevent documents from matching the filter.

In multi-tenant applications, tenant filters must be applied at the service layer based on authenticated identity. Never take raw filter expressions from browser requests and never allow callers to pick arbitrary tenants. Metadata filtering narrows search results, but by itself does not replace authorization controls. If another call path can query the vector store while bypassing the filter, data remains at risk of exposure.

When filter values come from dynamic input, avoid concatenating request strings directly into expressions. Validate values against allowed domains or use the typed filter expression API provided by your Spring AI version. This prevents syntax errors and stops input data from altering filter semantics.

## 6. Deleting Documents by ID

When source documents are removed or need re-indexing, corresponding IDs can be deleted from the vector store:

```java
void removeDocuments(List<String> documentIds) {
    if (documentIds == null || documentIds.isEmpty()) {
        return;
    }

    vectorStore.delete(documentIds);
}
```

Example deleting a single document:

```java
vectorStore.delete(List.of("kb-001"));
```

The API accepts a list of IDs, enabling batch deletion. At the business layer, clearly establish where the ID list comes from and verify the requester's permissions before invoking deletion. If the vector store returns a deletion status in an optional result type in your version, handle that result per the API contract instead of assuming every call succeeds.

Deleting from the vector store does not automatically delete records from the source database, file storage, or content management system. If the source data remains and a sync process continues running, the document may be re-added. A complete removal workflow updates the source data, deletes or marks the record in the index, and verifies that queries no longer return that document.

## 7. Testing Add, Search, Filter, and Delete

Test behavior through the `VectorStore` interface while creating a fresh `SimpleVectorStore` instance per test so data from one test does not leak into another. For unit tests, supply a fake `EmbeddingModel` with deterministic outputs and no external service calls. Fake embeddings must return vectors with matching dimensions for documents and queries while producing near/far relationships suited to the scenario under test.

Example filter test with JUnit and AssertJ, assuming fixtures have added documents for two tenants to the vector store:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class SimpleVectorStoreFilterTest {

    @Autowired
    private EmbeddingModel embeddingModel;

    private VectorStore vectorStore;

    @BeforeEach
    void setUp() {
        vectorStore = SimpleVectorStore.builder(embeddingModel).build();
        vectorStore.add(List.of(
            new Document(
                "kb-001",
                "Spring AI supports vector search.",
                Map.of("tenantId", "tenant-a")
            ),
            new Document(
                "kb-003",
                "Operating document of another tenant.",
                Map.of("tenantId", "tenant-b")
            )
        ));
    }

    @Test
    void returnsOnlyDocumentsForRequestedTenant() {
        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("Spring AI and vectors")
                .topK(10)
                .similarityThreshold(0.0)
                .filterExpression("tenantId == 'tenant-a'")
                .build()
        );

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
            assertThat(document.getMetadata().get("tenantId"))
                .isEqualTo("tenant-a")
        );
    }
}
```

In the test profile, register a fake `EmbeddingModel` with deterministic results so the example makes no external calls. Each `setUp` execution creates a fresh store and adds at least one document for `tenant-a` and one for `tenant-b`. Checking every returned item ensures the filter genuinely constrains the data, rather than merely checking that the query returns some document.

Deletion tests should verify state after the operation:

```java
@Test
void removesDocumentById() {
    vectorStore.delete(List.of("kb-001"));

    List<Document> remaining = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query("Spring AI embedding vector store")
            .topK(10)
            .similarityThreshold(0.0)
            .build()
    );

    assertThat(remaining)
        .noneMatch(document -> document.getId().equals("kb-001"));
}
```

To test the full lifecycle, add the following scenarios:

| Scenario | How to Test | Expected Result |
|---|---|---|
| Add a single document | Call `add` with one `Document` having a known ID | Search can return that document |
| Add multiple documents | Call `add` with a multi-element list | All valid documents are indexed |
| Search | Query content semantically close to added documents | Matching documents appear within the `topK` limit |
| Similarity threshold | Compare relevant and unrelated queries | Documents below threshold are excluded |
| Metadata filtering | Filter by tenant or status | Every result satisfies the filter predicate |
| Delete by ID | Delete one ID then search again | Deleted ID no longer appears in results |
| Batch delete | Delete multiple IDs in a single call | No documents with deleted IDs remain |
| Invalid metadata | Test missing fields or wrong data types | Behavior is defined and handled clearly |

In integration tests, you can use a real embedding model to verify that Spring configuration, embedding provider connectivity, and indexing work together. However, tests depending on network access or billable services should be separated from frequently run unit tests. Test suites using fake embeddings validate add, search, filter, and delete logic quickly and reliably; integration tests confirm connectivity with live infrastructure.

## 8. Common Issues and How to Handle Them

**Document added but not found.** Check whether the embedding model was injected properly, whether content was added successfully, whether the similarity threshold is too high, and whether the query shares language/context with the document. In tests, use deterministic fake embeddings to separate logic errors from real-model variance.

**Filter always returns an empty list.** Cross-check exact metadata field names, data types, casing, and actual values stored when adding documents. Verify filter expression syntax with a simple single-field case before combining multiple predicates.

**Results include documents from another tenant.** Verify the filter is attached to every search path, the tenant comes from authenticated context, and no API bypasses the service layer enforcing authorization. Write tests asserting every returned item belongs to the current tenant.

**Deleted document reappears.** Check sync processes, the original data source, and scheduled indexing jobs. Deleting vectors only removes the copy in the vector store; if the source still exists, it can be re-indexed.

**Results change after switching embedding models.** Document vectors and query vectors must be generated in the same embedding space, compatible in model and dimensionality. When changing models, re-index the data with the new model instead of comparing vectors produced from different spaces.

**Memory grows over time.** `SimpleVectorStore` keeps data in memory and suits small datasets. If document volume grows continuously, measure memory usage and search latency; once operational limits are exceeded, switch to a dedicated vector store with appropriate persistence and scaling capabilities.

## 9. Suggested Hands-On Workflow

You can complete this exercise in the following order:

1. Configure `EmbeddingModel` and declare a `SimpleVectorStore` bean.
2. Create at least three `Document` instances with distinct IDs, including two tenants and multiple `category` values.
3. Call `add`, then search using a question that paraphrases the document content.
4. Vary `topK` and `similarityThreshold` to observe result counts and relevance.
5. Add a filter on `tenantId`, then verify all results belong to the requested tenant.
6. Delete one ID and search again; then test deleting multiple IDs in a single call.
7. Re-run tests with a fresh store to ensure results do not depend on state from previous runs.

Upon completion, learners should be able to explain the roles of ID, text, and metadata in `Document`; describe how `add` and `similaritySearch` interact with `EmbeddingModel`; distinguish `topK`, similarity threshold, and metadata filtering; and verify deletion by searching again. This forms the foundation for moving from `SimpleVectorStore` to durable vector stores like PGvector and continuing to evaluate retrieval quality in Spring AI applications.
