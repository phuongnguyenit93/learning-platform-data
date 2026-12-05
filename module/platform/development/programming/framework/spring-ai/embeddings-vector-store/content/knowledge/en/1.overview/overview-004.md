# Spring AI's Role in Connecting Embedding Models with Vector Stores

In a semantic search or Retrieval-Augmented Generation (RAG) application, the embedding model and the vector store handle two distinct jobs. The embedding model converts text into numerical vectors to represent meaning; the vector store persists those vectors along with content and metadata, then finds items close to the query. Spring AI provides an integration layer so Spring applications can use both components through unified Java APIs.

Thanks to Spring AI, business code can work with concepts such as **EmbeddingModel**, **Document**, and **VectorStore** without manually implementing the entire workflow of calling models, converting data, and querying each vector database. The application still needs to choose the model, design document splitting, configure the data store, and enforce access controls appropriate for the problem.

## 1. Why Connect Embeddings with a Vector Store?

Keyword search usually relies on the query text and the document containing identical words. This approach works well when users know the exact terms to search for, but can miss documents expressing the same idea with different wording.

Semantic search represents text as vectors in a multi-dimensional space. Passages with similar meanings generally have vectors close to each other according to a similarity or distance metric supported by the system. For example, a query for "how to recover password" can find a document about "credential reset procedure", even though the two phrases do not share the same words.

To carry out this workflow, an application needs to coordinate two capabilities:

- **Generating semantic representations:** converting document content and questions into vectors using an embedding model.
- **Storing and retrieving vectors:** persisting vectors, related content, and metadata; finding vectors matching the query vector.

If integrating each provider manually, the application must separately handle model invocation, data formatting, write operations, and query syntax. Spring AI reduces that glue code through shared abstractions while still allowing you to choose the appropriate model provider and storage technology.

## 2. Three Core Components in Spring AI

### 2.1. EmbeddingModel: Converting Text into Vectors

**EmbeddingModel** is the abstraction representing an embedding generation model. The input is text or a collection of texts; the output is numerical vectors with dimensionality defined by the model. Each vector is a representation learned by the model from training data, not a direct word-by-word translation into numbers.

The embedding model is typically used at two points in time:

1. **At ingestion time:** generating vectors for each document passage so they can be stored and searched.
2. **At query time:** generating a vector for the question to compare against stored document vectors.

These two points must use the same model or models designed to be compatible within the same vector space. If you change the model or change embedding dimensionality, old vectors may no longer be comparable with new vectors. When that happens, you must evaluate and usually regenerate embeddings, as well as rebuild the corresponding indexes.

**EmbeddingModel** is not responsible for managing document lifecycles or storing search results. It focuses solely on generating vector representations.

### 2.2. Document: The Unit of Data Put into a Vector Store

Spring AI uses **Document** to encapsulate text content together with metadata. The content can be a passage split from a larger document; metadata can include source, document type, customer ID, language, version, or classification details.

Metadata helps the application:

- Filter results by document type, source, or status.
- Restrict retrieval by tenant or the scope a user is permitted to view.
- Trace results back to the original document to display sources or update data.
- Manage versions and support deleting or replacing outdated passages.

**Document** is the unit of exchange between the content processing layer and **VectorStore**. Text extraction, cleaning, chunking, and determining metadata usually belong to the application's ingestion pipeline.

### 2.3. VectorStore: Storing and Searching by Similarity

**VectorStore** is Spring AI's abstraction for interacting with a vector store. Commonly used methods include:

- **add(...):** adds Documents to the store.
- **similaritySearch(...):** finds documents close to the query content.
- **delete(...):** deletes stored entries by identifier.

In typical Spring AI **VectorStore** implementations, the adapter configured with **EmbeddingModel** generates embeddings for documents on write and generates an embedding for the query string on search. The adapter then communicates with the vector database to persist or retrieve data. Implementation details and supported capabilities can vary by adapter and provider.

The application works against the **VectorStore** abstraction, while the specific adapter handles communicating with the storage technology. For instance, an application can use PGvector to store vectors in PostgreSQL. Switching backends still requires checking differences in data types, metadata filters, indexes, metrics, and configuration, but business code can keep calling at the abstraction level.

### 2.4. Spring AI's Role as an Integration Layer

Spring AI connects these components through:

- **Unified APIs:** providing shared interfaces and data types so application code does not have to depend directly on each provider's proprietary API.
- **Spring Boot integration:** appropriate starters and auto-configuration can create beans for the embedding model and vector store based on dependencies and application configuration.
- **Dependency injection:** services can receive **EmbeddingModel** or **VectorStore** via constructor injection, making testing and swapping configurations convenient.
- **Conditional queries:** **SearchRequest** allows specifying the query, number of results, similarity threshold, and metadata filter expression when supported by the adapter.

Spring AI does not decide on its own which documents need to be ingested, what chunking strategy is best, or which users may view which data. Those decisions belong to application design and infrastructure configuration.

## 3. Data Flow from Documents to Search Results

The two main flows are data ingestion and data retrieval. Both use the embedding model to place text into a consistent vector space.

~~~mermaid
flowchart TD
    A["Source documents"] --> B["Extract, clean, and chunk"]
    B --> C["Create Document with metadata"]
    C --> D["VectorStore.add"]
    D --> E["EmbeddingModel generates vectors"]
    E --> F[("Vector store")]

    Q["User question"] --> S["VectorStore.similaritySearch"]
    S --> M["EmbeddingModel generates query vector"]
    M --> F
    F --> R["Most relevant Documents"]
    R --> P["Application uses results"]
~~~

### 3.1. Document Ingestion

An ingestion pipeline typically performs the following steps:

1. Receive documents from files, databases, web pages, or business sources.
2. Extract content, normalize text, and remove unnecessary parts.
3. Split documents into appropriately sized chunks. Overlap can be added between chunks to preserve context across passage boundaries.
4. Create a **Document** for each chunk, attaching necessary metadata.
5. Call **VectorStore.add(...)**. With a typically configured adapter, Spring AI coordinates with **EmbeddingModel** to generate vectors and asks the vector store to persist the vectors alongside the document data.

Chunking before generating embeddings allows a long document to be represented as units with more focused context. If an entire overly long document is stored as a single vector, search results may struggle to pinpoint the specific piece of information needed.

### 3.2. Query-Based Retrieval

When a user asks a question, the application sends the query content along with search conditions to **VectorStore**. The adapter generates an embedding for the question, searches for the nearest vectors in the store, and returns the corresponding **Document** instances.

Results are typically bounded by the top count (**topK**), a similarity threshold, and metadata filters. The application can use the retrieved passages for direct display or pass them as context to a language model in a RAG workflow.

Vector search only supplies potentially relevant passages. It does not verify answers on its own, does not replace access-control checks, and does not guarantee every result matches the user's intent.

## 4. Example: Ingesting and Searching Documents via VectorStore

Suppose an application manages internal guides. The pipeline has already extracted text and split documents into chunks. Each chunk has content, a source, and a category. The **VectorStore** beans have been configured with the appropriate starter and connection settings for the embedding model and vector store chosen by the application.

The following example focuses on the service-layer API; provider-specific settings are placed separately in Spring Boot configuration.

~~~java
import java.util.List;
import java.util.Map;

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

    public void index(List<KnowledgeChunk> chunks) {
        List<Document> documents = chunks.stream()
                .map(chunk -> new Document(
                        chunk.text(),
                        Map.of(
                                "source", chunk.source(),
                                "category", chunk.category()
                        )
                ))
                .toList();

        if (!documents.isEmpty()) {
            vectorStore.add(documents);
        }
    }

    public List<Document> searchGuides(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.72)
                .filterExpression("category == 'guide'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}

record KnowledgeChunk(String text, String source, String category) {
}
~~~

In this example:

- Constructor injection lets Spring supply the configured **VectorStore** bean.
- Each chunk is converted into a **Document**, where content is the searchable text and metadata stores source and category.
- **vectorStore.add(documents)** passes the documents to the adapter to generate embeddings and save them to the store as configured.
- **SearchRequest** specifies the question, caps results at five, sets an illustrative similarity threshold, and filters by the **guide** category.
- **similaritySearch(request)** returns matching **Document** instances for the service to process further.

The threshold value **0.72** is purely illustrative. Its meaning and score scale depend on the adapter, metric, and search implementation. Measure against a real question set to select an appropriate threshold. Metadata filter syntax must also be verified against the capabilities of the vector store in use.

In multi-tenant applications, filter conditions must be constructed from authenticated identity and permissions on the server side. Never accept arbitrary filter expressions directly from users. Retrieval-layer filters must be combined with business-layer authorization and the system's data protection mechanisms.

## 5. Boundary of Responsibilities Between Spring AI and the Application

A clear separation of responsibilities helps avoid expecting that merely configuring a **VectorStore** gives you a complete search system.

| Component | Primary Responsibility | Example Tasks |
|---|---|---|
| Application | Business orchestration and source data management | Selecting documents, verifying permissions, scheduling re-ingestion |
| Document processing pipeline | Normalizing and splitting content | Extracting PDFs, removing noise, chunking |
| **EmbeddingModel** | Generating vector representations | Creating vectors for chunks and search queries |
| **Document** | Encapsulating content and metadata | Holding text passage, source, and category |
| **VectorStore** | Providing vector storage and retrieval operations | Adding, searching, deleting documents |
| Vector database | Persisting data and executing queries per backend capabilities | Managing collections/tables, indexes, and metrics |
| RAG or UI layer | Consuming retrieval results | Additional reranking, building prompts, displaying sources |

Spring AI standardizes how applications invoke models and vector stores. Search quality still depends on the embedding model, input data, chunking strategy, metadata, index configuration, and result evaluation.

## 6. Design Considerations for Implementation

### Choosing the Right Embedding Model

Evaluate models based on your data's language(s), domain quality, vector dimensionality, latency, input size limits, and cost. For Vietnamese data, test with real Vietnamese questions and documents rather than relying solely on general benchmarks.

The model used during data ingestion and query time must be compatible. Record the model name, version, and dimensionality in operational procedures so you can reproduce results or plan re-embedding when changing models.

### Choosing Chunk Size and Metadata

Chunks that are too long can contain multiple topics, making the vector unfocused; chunks that are too short can lose context. The right size depends on document structure and the model. Test multiple configurations against the same evaluation question set.

Metadata needs to be sufficient for filtering, authorization, and source attribution. Avoid placing sensitive information into metadata unless necessary; at the same time, do not treat metadata filtering as the sole authorization mechanism.

### Data Synchronization and Handling Updates

When source documents change, the application needs to identify old chunks that must be updated or deleted. Use stable identifiers for documents and versions, track processing status, handle controlled retries, and avoid creating duplicate records when an ingestion job is re-run.

If changing the embedding model, evaluate compatibility before mixing new and old vectors in the same index. When dimensionality or vector space changes, you generally need to create a new index or regenerate embedding data for the entire affected scope.

### Index Configuration and Retrieval Evaluation

Vector stores may offer multiple metrics and index types. Choose settings compatible with the model, data scale, latency requirements, and desired quality. Do not treat similarity scores across different backends as directly comparable scales.

Evaluate using a question set with known answers or known relevant documents. Track metrics such as the rate of finding relevant documents in the top K, result precision, latency, number of tokens fed into RAG, and embedding generation cost. Tune **topK**, similarity threshold, chunking, and filters based on evaluation data.

### Security and Access Control

A vector store may contain business content converted into embeddings. Vectors do not render data harmless or automatically anonymous. Apply appropriate authentication, authorization, encryption, connection secret management, retention policies, and data deletion processes.

For data partitioned by tenant or user, the application must determine the allowed query scope from trusted authentication information. Do not allow users to alter filters to access data outside their scope. Also test cases where access to a document is revoked or the document is deleted from the source while still remaining in the vector store.

## 7. Spring AI in a RAG Architecture

In RAG, Spring AI helps connect the retrieval layer with embedding models and vector stores. When a question arrives, the application searches for relevant **Document** entries, checks permissions and relevance, and selects the needed passages to place into the prompt for the language model. The language model uses that context to generate an answer; the application can display source citations alongside it.

The workflow can be viewed in three parts:

1. **Ingestion:** documents are extracted, chunked, wrapped as **Document**, embedded, and saved into the vector store.
2. **Retrieval:** the question is embedded, matched against stored vectors, and relevant passages are returned.
3. **Generation:** the application selects context, builds the prompt, and invokes the language model to produce an answer.

**VectorStore** handles semantic storage and retrieval. Selecting final results, checking permissions, managing prompts, invoking the generative model, and verifying answers still must be designed within the application's RAG pipeline.

## 8. When Is Spring AI's Abstraction Useful?

Spring AI is especially useful when a Spring application needs to experiment with or operate embedding models and vector stores from multiple providers while keeping business code at a shared API level. For example, a development team can start with a vector store suited for testing and then evaluate migrating to PGvector or another backend as operational requirements evolve.

Before switching backends, verify that the target adapter supports the features the application uses: metadata filters, delete by ID, metric types, batch limits, indexing mechanisms, metadata storage capabilities, and result return behavior. Abstractions reduce coupling, but they do not erase operational differences between systems.

If an application only needs keyword search or structured data with exact conditions, a relational database or traditional search engine may be a better fit. Embeddings and vector stores deliver value when semantic relevance is an important requirement.

## 9. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Unable to write vectors | Misconfigured bean, connection details, or schema | Check dependencies, configuration, and backend permissions |
| Dimensionality mismatch error | Model and index use different vector sizes | Align configuration; regenerate embeddings/index as needed |
| Poorly relevant search results | Suboptimal chunking, unsuitable model, or noisy data | Inspect data; test chunking and models on the evaluation set |
| Expected document not found | Threshold too high, filter too strict, or document not ingested | Check ingestion status, filters, **topK**, and threshold |
| Data outside user's scope returned | Missing or misapplied authorization condition | Derive filters from server-side auth context and test tenant isolation |
| Stale data still appears | Vector update or deletion pipeline out of sync | Track document versions and handle delete/update via stable IDs |

When investigating issues, check step-by-step from the document pipeline, embedding model, **VectorStore** configuration, stored data, and query filters to how results are consumed. This helps pinpoint whether the fault lies in vector generation, storage, retrieval, or business processing.

## 10. Conclusion

Spring AI acts as the integration layer connecting embedding models and vector stores in Spring applications. **EmbeddingModel** generates vectors from text, **Document** carries content alongside metadata, and **VectorStore** provides APIs to add, search, and delete data. Adapters and Spring Boot configurations help applications integrate specific providers through a consistent usage model.

For a semantic search system to perform well, Spring AI's abstractions must be paired with a quality document pipeline, a compatible embedding model, useful metadata, appropriate vector store settings, and clear authorization controls. When these pieces are designed and evaluated together, Spring AI becomes a convenient integration foundation for semantic search and the retrieval layer of RAG applications.
