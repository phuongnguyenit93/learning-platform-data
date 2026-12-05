# Performing Add, Search, Filter, and Delete on a Small Dataset

Spring AI provides SimpleVectorStore as a lightweight VectorStore implementation that stores Documents and embedding vectors in the process's memory. This component is well suited for learning how to work with vectors, building demos, testing pipelines, or experimenting with retrieval on a small dataset.

With SimpleVectorStore, an application can add Documents, search by similarity, filter by metadata, and delete records by ID through the VectorStore abstraction. These operations form the foundation of the retrieval flow: data is prepared as Documents, vectors are generated using EmbeddingModel, and VectorStore finds the content matching a query.

This article walks through initializing SimpleVectorStore, adding data, running similarity search, combining top-k and similarity threshold, filtering metadata, deleting data, verifying results, and handling the limitations of an in-memory vector store.

## 1. What is SimpleVectorStore?

SimpleVectorStore is a simple implementation of the VectorStore interface in Spring AI. It stores Documents together with embedding vectors in application memory and provides basic operations:

- Adding one or more Documents.
- Generating embeddings for content via the configured EmbeddingModel.
- Finding Documents close to a query by vector similarity.
- Filtering results by metadata.
- Deleting Documents by ID.

Basic data flow:

~~~text
                 Document
          content + metadata + ID
                     |
                     v
               EmbeddingModel
                     |
                     v
               Embedding vector
                     |
                     v
               SimpleVectorStore
                     |
          +----------+----------+
          |          |          |
          v          v          v
        Add       Search      Delete
                     |
                     v
              Query embedding
                     |
                     v
             Similarity ranking
                     |
                     v
                Top-k results
~~~

SimpleVectorStore lets you focus on using the API and understanding retrieval concepts without spinning up a separate vector database. It is typically suited for:

- Demos or prototypes with a small number of Documents.
- Unit tests and integration tests for the retrieval layer.
- Teaching examples for EmbeddingModel and VectorStore.
- Quickly testing metadata filters and ranking behavior.
- Experimental applications running in a single process.

When data grows, multiple application instances need concurrent access, or you require durable storage, scalability, and production operations, evaluate a database-backed VectorStore or a dedicated service such as PGvector.

## 2. SimpleVectorStore Works Together with EmbeddingModel

EmbeddingModel converts text into a numeric vector. VectorStore uses that vector to compare document content against a query.

For example, a user asks:

~~~text
How can I find documents by the meaning of the question?
~~~

The application creates a query embedding for the question, then compares it against the vectors of stored Documents. A document discussing semantic search can be found even if it does not repeat the exact wording of the question.

SimpleVectorStore does not define text semantics by itself. Result quality depends on:

- The EmbeddingModel and model version.
- The language, domain, and content included in the embedding.
- How documents are chunked and normalized.
- The metadata and filters used.
- The implementation's search metric and configuration.

Document embeddings and query embeddings must be generated in the same compatible vector space. Do not add vectors from one model and search with vectors from another model simply because both have the same dimensions.

## 3. Initializing SimpleVectorStore

In a Spring AI application, you can initialize SimpleVectorStore from an EmbeddingModel.

Example bean configuration:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class VectorStoreConfiguration {

    @Bean
    SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
~~~

Spring manages EmbeddingModel through the configured provider integration. SimpleVectorStore receives this model to generate vectors when adding documents and process query vectors when searching.

In the business layer, you can inject the VectorStore abstraction to reduce coupling to a concrete implementation:

~~~java
@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }
}
~~~

If the application declares multiple VectorStore beans, use qualifiers or appropriate bean configuration so Spring knows which implementation to inject.

Verify package names, builders, and provider configuration against the Spring AI version managed by your project. Examples in this article reflect common APIs; some details may vary across releases.

## 4. Preparing Documents Before Adding

VectorStore operates on Documents. A Document typically contains:

- Text content for generating embeddings.
- Metadata describing the source, document type, or context.
- An ID for referencing and deleting records.

Example of creating a Document:

~~~java
import java.util.Map;
import org.springframework.ai.document.Document;

Document guide = new Document(
    "Spring AI provides EmbeddingModel to convert text into vectors.",
    Map.of(
        "source", "spring-ai-guide.md",
        "category", "embedding",
        "language", "vi"
    )
);
~~~

Documents can be created from TextReader, MarkdownDocumentReader, a PDF reader, or another data source. In this example, content is constructed inline to focus on SimpleVectorStore operations.

### 4.1. What Role Does Metadata Play?

Metadata is not necessarily the primary content embedded in every case. It describes the Document and can be used to filter results.

Examples:

| Metadata | Value | Purpose |
|---|---|---|
| source | spring-ai-guide.md | Trace source file |
| category | embedding | Categorize content |
| language | vi | Filter by language |
| version | 1.x | Select document version |
| tenantId | tenant-01 | Scope data |
| status | active | Exclude obsolete documents |

Include only necessary metadata in a Document. Fields used for filtering must have consistent data types and naming conventions.

If metadata affects access control, never trust values supplied directly by users. The application must assign or verify access control attributes from a trusted source and enforce authorization checks at the query layer.

## 5. Adding Documents to SimpleVectorStore

Adding data typically uses the add method with a list of Documents:

~~~java
List<Document> documents = List.of(
    new Document(
        "EmbeddingModel converts text into numeric vectors.",
        Map.of("category", "embedding", "language", "vi")
    ),
    new Document(
        "VectorStore stores Documents and supports similarity search.",
        Map.of("category", "vector-store", "language", "vi")
    ),
    new Document(
        "PGvector stores embeddings in PostgreSQL and supports vector queries.",
        Map.of("category", "database", "language", "vi")
    )
);

vectorStore.add(documents);
~~~

During add, VectorStore uses the configured EmbeddingModel to create embeddings for the Documents and stores them along with metadata and IDs.

A few notes:

- Pass moderately sized lists instead of loading a huge corpus in a single call.
- Empty content or content containing only useless characters should be checked before adding.
- Ensure Documents retain the source metadata required for citation and management.
- Do not mix Documents generated by incompatible embedding models into the same search space.
- Handle exceptions from the provider or storage layer to identify which operation failed.

### 5.1. Adding a Single Document

If you only have one Document, you can pass a single-element list:

~~~java
Document document = new Document(
    "SimpleVectorStore is suitable for small datasets and demos.",
    Map.of(
        "category", "simple-vector-store",
        "language", "vi"
    )
);

vectorStore.add(List.of(document));
~~~

The VectorStore API accepts a list of Documents to stay uniform across implementations. Even when adding a single document, you can call add with a List containing one element.

### 5.2. Recording the ID After Adding

Every Document has an ID. If the application needs to delete a record later, keep the Document's ID or store that ID in a source management table.

Example:

~~~java
Document document = new Document(
    "Guide to searching with vector similarity.",
    Map.of("category", "search")
);

String documentId = document.getId();

vectorStore.add(List.of(document));

// Save documentId along with sourceId in the ingestion management system.
~~~

Check the ID API of the version you are using. If the application assigns IDs itself, use stable IDs based on source/version/chunk to support retries and synchronization. Do not assume that calling add again with identical content automatically overwrites the old entry.

### 5.3. Adding Data in Small Batches

Even though SimpleVectorStore is intended for small datasets, organize data into moderate groups:

~~~java
for (List<Document> batch : batches) {
    vectorStore.add(batch);
}
~~~

Batching helps control memory usage and simplifies error handling. However, SimpleVectorStore still keeps data in process memory; batching does not turn it into an infinitely scalable store.

## 6. Similarity Search with similaritySearch

After adding Documents, you can find relevant content using similarity search.

Simple example:

~~~java
List<Document> results =
    vectorStore.similaritySearch("How do I create embeddings?");
~~~

VectorStore creates a query embedding using EmbeddingModel, compares it against stored vectors, and returns matching Documents in the implementation's ranking order.

The result is a list of Documents whose content and metadata help the application display results or feed RAG context.

### 6.1. Searching with SearchRequest

To control result count and search conditions, use SearchRequest:

~~~java
import org.springframework.ai.vectorstore.SearchRequest;

SearchRequest request = SearchRequest.builder()
    .query("How to find documents by question meaning")
    .topK(5)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Common options:

| Option | Meaning |
|---|---|
| query | Query text string |
| topK | Maximum number of results to retrieve |
| similarityThreshold | Minimum similarity threshold |
| filterExpression | Metadata filter condition |

Exact configuration depends on the Spring AI version's API and VectorStore implementation.

### 6.2. Displaying Results

You can iterate over results and read both content and metadata:

~~~java
for (Document result : results) {
    System.out.println("ID: " + result.getId());
    System.out.println("Text: " + result.getText());
    System.out.println("Metadata: " + result.getMetadata());
}
~~~

In a real application, map results to an API-layer DTO instead of returning raw internal objects directly. You can display title, snippet, source, page, or section depending on stored data.

Avoid logging full sensitive content when debugging search results.

## 7. Tuning top-k

Top-k determines the maximum number of results returned. Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Configuring VectorStore in Spring AI")
    .topK(3)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

If top-k is 3, the system retrieves at most three results. The actual count may be fewer if there are not enough matching records or if filters/thresholds exclude the rest.

### 7.1. Small Top-k

Advantages:

- Shorter context.
- Less redundant content.
- Less data to process in downstream steps.
- Suitable for narrow questions or UIs showing only a few results.

Risks:

- May miss supporting evidence.
- Multi-faceted questions may require multiple documents.
- An incorrect result at the top position can strongly skew the answer.

### 7.2. Large Top-k

Advantages:

- Higher chance of capturing multiple relevant passages.
- More context for complex questions.
- Useful when paired with reranking or application-level filtering.

Risks:

- Many results may be irrelevant.
- Longer RAG context and higher token cost.
- May include near-duplicate chunks or chunks from the same document.
- Increased post-retrieval processing time.

Do not pick a single fixed top-k for every query. Measure Recall@k, Precision@k, and answer quality on a representative query set.

## 8. Using Similarity Threshold

Top-k caps the number of results; similarity threshold sets a minimum relevance floor.

Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Documents about creating embeddings")
    .topK(10)
    .similarityThreshold(0.75)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

The threshold 0.75 is purely illustrative. No single threshold fits every embedding model, metric, corpus, or VectorStore.

If the threshold is too high:

- It may return no results even when useful documents exist.
- Recall drops.
- Queries phrased differently from the documents are easily missed.

If the threshold is too low:

- It may return many noisy results.
- Precision drops.
- Context becomes filled with irrelevant content.

### 8.1. Distinguishing top-k and Threshold

| Configuration | Effect |
|---|---|
| topK = 5, no threshold set | Retrieves up to five results by rank |
| topK = 10, high threshold | Retrieves only results meeting the threshold, up to ten |
| topK = 3, low threshold | Retrieves up to three results, including lower-similarity matches |
| topK = 10, tuned threshold | Balances count and relevance based on evaluation data |

Similarity scores or distances may be represented differently depending on the backend. Do not compare thresholds directly across two VectorStores or carry an old threshold over to a new embedding model without recalibration.

### 8.2. Calibrating the Threshold

You can follow these steps:

1. Prepare a query set with labeled relevant documents.
2. Run searches across multiple threshold values.
3. Compute Precision@k and Recall@k.
4. Inspect queries that return empty results.
5. Manually review false positives and false negatives.
6. Choose a threshold aligned with your application goals.

For questions where missing evidence must be avoided, you can prioritize Recall. For compact UI results or low-budget contexts, you can prioritize higher Precision.

## 9. Filtering Results by Metadata

Metadata filters restrict search to a subset of Documents. This is useful when an application has multiple document types, languages, versions, or data groups.

For example, searching only Vietnamese documents in the embedding category:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("How to create vectors from text")
    .topK(5)
    .filterExpression("category == 'embedding' && language == 'vi'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Filter expressions typically support comparisons and compound conditions, though syntax and operator support depend on Spring AI and the VectorStore implementation.

### 9.1. Common Filter Patterns

| Need | Example Expression |
|---|---|
| Equal to a value | category == 'embedding' |
| Combine conditions | category == 'guide' && language == 'vi' |
| Not equal to value | status != 'archived' |
| Numeric comparison | year >= 2024 |
| Combine multiple groups | language == 'vi' || language == 'en' |

Check the filter syntax against the Spring AI version you are using. Data types in metadata must match the operators: numbers should be stored as numeric types, dates normalized to a consistent format, and string values spelled consistently.

### 9.2. Filtering by Version

In a technical documentation repository, the same topic may span multiple versions:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Configuring SimpleVectorStore")
    .topK(5)
    .filterExpression("version == '1.x' && status == 'active'")
    .build();
~~~

Filters constrain results by version and status. If documents have validity windows, store start/end date fields and define conditions matching the query timestamp.

### 9.3. Filtering by Tenant and Access Permissions

Example of tenant scoping:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(userQuery)
    .topK(5)
    .filterExpression("tenantId == 'tenant-01'")
    .build();
~~~

The tenant value must come from the security context or an authenticated identity. Never trust a client-supplied tenantId without verification.

Metadata filtering is part of retrieval. It does not replace authorization. The application must ensure users can only access documents within their permitted scope, even when calling the search API directly.

### 9.4. Filtering Before or After Similarity?

Functionally, the application wants results that are both semantically relevant and satisfy metadata conditions. How an implementation applies filtering before, during, or after the search step can vary.

For small datasets, performance differences may be negligible. Still, verify:

- Is the filter fully supported?
- Do metadata fields have the right data types?
- Are there enough results to satisfy top-k after filtering?
- Does the filter preserve tenant and version boundaries?
- Is expression syntax validated before execution?

Do not concatenate raw user-submitted filter strings into SearchRequest. Construct expressions from allowlisted fields and validated values.

## 10. Deleting Documents from SimpleVectorStore

When a document is removed, expired, or needs replacement, the application can delete by ID:

~~~java
vectorStore.delete(List.of(documentId));
~~~

The delete method takes a list of IDs. You can delete one or multiple Documents:

~~~java
List<String> idsToDelete = List.of(
    "document-id-001",
    "document-id-002"
);

vectorStore.delete(idsToDelete);
~~~

The IDs must be the IDs of stored Documents. Therefore, during ingestion, persist the mapping between source ID, chunk ID, and Document ID.

### 10.1. Deleting by Document Source

An original document may be split into multiple chunks. When deleting a source, look up all chunk IDs belonging to that document and pass the list of IDs to delete.

Example workflow:

~~~text
sourceId
   |
   v
Look up chunk ID list
   |
   v
Verify scope and version
   |
   v
vectorStore.delete(chunkIds)
   |
   v
Update source status
~~~

VectorStore does not necessarily know the relationship between a source file and its chunks. The application must maintain metadata or a mapping table to delete all related records accurately.

### 10.2. Delete and Re-add When a Document Changes

If document content changes, do not just add new chunks and leave old chunks behind. Retrieval could return both old and new content.

An alternative workflow:

1. Read the new source version.
2. Create chunks and IDs for the new version.
3. Write new data to a new staging area or collection if safe cutover is required.
4. Verify the new data is retrievable.
5. Delete chunks belonging to the old version.
6. Update document status.

With SimpleVectorStore used in demos, you can delete the old IDs and re-add. For applications requiring high consistency, design versioning and cutover workflows that support rollback.

### 10.3. Deleting Does Not Mean Deleting the Original Source

Deleting vectors from SimpleVectorStore does not automatically delete the original file or records in a document management system. Clearly distinguish whether deletion applies to:

- Documents/vectors in VectorStore.
- Ingestion management metadata records.
- Source files in object storage or the filesystem.
- Caches or replicas in other systems.

These operations may have different lifecycles and permissions.

## 11. Complete Example: Add, Search, Filter, and Delete

The example below illustrates a service using the VectorStore abstraction. Documents are created with metadata for filtering, and IDs are retained for deletion.

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SimpleKnowledgeService {

    private final VectorStore vectorStore;

    public SimpleKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public String addGuide() {
        Document document = new Document(
            "SimpleVectorStore supports adding Documents and searching "
                + "by vector similarity.",
            Map.of(
                "category", "simple-vector-store",
                "language", "vi",
                "status", "active"
            )
        );

        String id = document.getId();
        vectorStore.add(List.of(document));

        return id;
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .similarityThreshold(0.65)
            .filterExpression(
                "category == 'simple-vector-store' && status == 'active'"
            )
            .build();

        return vectorStore.similaritySearch(request);
    }

    public void delete(String documentId) {
        vectorStore.delete(List.of(documentId));
    }
}
~~~

Usage sequence:

1. Call addGuide to create a Document and add it to VectorStore.
2. Keep the returned ID.
3. Call search with a question and metadata filter.
4. Read the content and metadata of the returned results.
5. Call delete with the saved ID when the Document needs to be removed.

The threshold in the example is illustrative. Adjust it based on the model, data, and benchmark results.

In systems with many Documents, separate the source management service from the search service. Do not store IDs only in controller memory, since IDs need to persist long enough for deletion or updates after application restarts.

## 12. Verifying Results After Each Operation

A good demo should verify behavior rather than just confirming that methods do not throw exceptions.

### 12.1. After Adding

- The expected number of Documents was added.
- Metadata has the expected values.
- IDs were saved in the management store.
- The Embedding model generated vectors successfully.
- No errors or skipped batches occurred.

### 12.2. After Searching

- The query matches the test language and content.
- Top results are relevant.
- Top-k does not exceed the limit.
- Threshold excludes results below the configured floor.
- Filter returns only Documents matching the criteria.
- Source metadata is sufficient for display or citation.

### 12.3. After Deleting

- The IDs requested for deletion were sent to VectorStore.
- Re-running a related query no longer returns the deleted record.
- Other Documents remain searchable.
- Source mappings and ingestion state are updated consistently.

Do not verify deletion solely by running the same query and jumping to conclusions. Results might still contain another Document with similar content. To verify accurately, check by ID or state in the appropriate data management layer.

## 13. Lifecycle and Limitations of SimpleVectorStore

SimpleVectorStore stores data in process memory. This makes getting started easy, but comes with clear limitations:

- In-memory data is not automatically shared across multiple application instances.
- Process restarts can wipe data unless a snapshot/persistence mechanism is configured and managed.
- Heap size is bounded by JVM resources.
- As vector count grows, search time and memory usage may become unsuitable.
- It lacks operational features of a dedicated database such as backups, replication, transactions, and index administration.
- Coordinating concurrent updates across independent processes is difficult.

Some versions or configurations may provide mechanisms to save/restore snapshots to a file. If used, verify the API and limitations of your running version. A snapshot file does not automatically provide multi-instance access, distributed transactions, consistent backups, or HA.

### 13.1. When Should You Use SimpleVectorStore?

Suitable when:

- The dataset is small and clearly bounded.
- Data only needs to live for the lifetime of a single experimental process.
- You need to test add/search/filter/delete operations.
- You want to demonstrate a Spring AI pipeline before integrating a database.
- Multiple instances do not need to share one vector store.

### 13.2. When Should You Switch to Another VectorStore?

Consider migrating when:

- The corpus grows rapidly or exceeds the heap budget.
- The application requires durable storage.
- Multiple instances need to access the same index.
- Backups, replication, monitoring, and data governance are needed.
- Metadata filtering or ANN indexing must perform optimally at scale.
- Data updates and deletions have strict consistency requirements.

Spring AI provides the VectorStore abstraction so applications can swap implementations. However, changing backends still requires checking dimensions, metrics, filter expressions, delete/upsert semantics, index configuration, and retrieval quality. Do not assume all VectorStores behave identically.

## 14. Common Pitfalls

### 14.1. EmbeddingModel Not Configured

SimpleVectorStore needs an EmbeddingModel to generate vectors. If the provider is not configured or the bean is not created, add/search operations may fail.

Verify the provider starter, API key, endpoint, and model configuration for the Spring AI version in use.

### 14.2. Incompatible Vector Dimensions

If Document embeddings and query embeddings are generated by different models or configurations, comparison results are unreliable. In vector stores with a fixed schema, dimension mismatches can also cause write or query errors.

Keep the same model ID/version and embedding configuration for both indexing and querying.

### 14.3. Invalid Filter Expression Syntax

Filters may fail to match if:

- The metadata key does not exist.
- Strings are not wrapped in the appropriate quotes.
- Numeric values are stored as strings.
- An operator unsupported by the implementation is used.
- Field names differ across Documents.

Start with a simple filter, then add conditions incrementally and verify results.

### 14.4. Threshold Too High

If no results are returned, it does not necessarily mean VectorStore lacks relevant documents. The threshold may be too strict or the query phrasing may differ from the data.

Inspect scores/rankings as supported by the API, test lower thresholds in an evaluation environment, and review the query set.

### 14.5. Deleting the Wrong ID

If the application does not store Document IDs after adding, it may not know which records to delete. Maintain a mapping of source ID, version, chunk index, and vector ID.

### 14.6. Data Lost After Restart

This is an expected limitation of an in-memory store. If data must persist long-term, choose a supported persistence mechanism or migrate to a suitable vector database.

### 14.7. Using SimpleVectorStore for Too Large a Corpus

As vector count grows, memory and search costs can exceed initial expectations. Measure Document count, heap usage, latency, and throughput rather than relying on a demo succeeding with a few dozen records.

## 15. Hands-On Exercise

You can test yourself with a small dataset of five Documents:

| Logical ID | Content | Metadata |
|---|---|---|
| A | Introduction to EmbeddingModel | category=embedding, language=vi |
| B | How to generate vectors from text | category=embedding, language=vi |
| C | Introduction to VectorStore | category=vector-store, language=vi |
| D | PGvector guide | category=database, language=vi |
| E | Embedding model overview | category=embedding, language=en |

Perform the following operations:

1. Add all five Documents to SimpleVectorStore.
2. Search with the question "How to create embeddings?" and top-k set to 3.
3. Add a filter selecting only category=embedding.
4. Add the condition language=vi.
5. Try a higher threshold and observe the result count.
6. Save the ID of Document B and delete that Document.
7. Re-run the query and verify Document B is no longer in the store.
8. Verify Documents A, C, D, and E can still be found when conditions match.

During the exercise, record the query, top-k, threshold, filter, and list of returned IDs. This helps compare configuration changes and understand why results differ.

## 16. Checklist for Using SimpleVectorStore

- [ ] Configured EmbeddingModel and required provider.
- [ ] Created SimpleVectorStore with a compatible EmbeddingModel.
- [ ] Documents have valid content and consistent metadata.
- [ ] Document IDs are saved if updates or deletions are needed.
- [ ] Added Documents via VectorStore.add().
- [ ] Tested similarity search with representative queries.
- [ ] Selected top-k aligned with retrieval goals.
- [ ] Calibrated similarity threshold using a query set.
- [ ] Metadata filters use exact field names and data types.
- [ ] Tenant/ACL filters originate from a trusted authentication context.
- [ ] Deleted Documents using exact IDs.
- [ ] Verified results after deletion.
- [ ] Accounted for in-memory data loss when the process stops.
- [ ] Defined limits for vector count and heap usage.
- [ ] Established criteria to migrate to a persistent VectorStore as data grows.

## 17. Key Takeaways

- SimpleVectorStore is a lightweight VectorStore implementation storing Documents and vectors in memory, suitable for demos, testing, and small datasets.
- EmbeddingModel creates vectors for Documents and queries; both sides must use the same compatible embedding space.
- Use VectorStore.add() to add a list of Documents; store IDs to manage record lifecycles.
- Use similaritySearch() and SearchRequest to search, limit top-k, and set a similarity threshold.
- Top-k controls the maximum number of results; threshold filters out results below the chosen relevance floor.
- Metadata filters restrict results by category, language, version, or tenant; syntax and operator support depend on version/implementation.
- Use VectorStore.delete() with a list of IDs to remove Documents; the application must manage relationships between sources and chunks.
- Never use metadata filters as a substitute for authorization.
- Data in SimpleVectorStore is tied to the process lifecycle; any snapshots must be managed separately and do not replace a production database.
- When durable storage, multi-instance sharing, backups, or corpus scaling are needed, evaluate a database-backed VectorStore such as PGvector.
