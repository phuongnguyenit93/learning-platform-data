# Key Terminology, Prerequisites, and Module Learning Order

The `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module guides you through building an embedding and semantic similarity retrieval pipeline with Spring AI. You will learn how to convert content into vectors, store vectors alongside content and metadata, split documents into suitable passages, find relevant passages using `EmbeddingModel` and `VectorStore`, integrate PostgreSQL with PGvector, and evaluate retrieval quality and cost.

The goal of this module is to enable you to design a testable, updatable, and operable data ingestion and semantic search pipeline on your own. This is a foundational component commonly used in RAG (Retrieval-Augmented Generation) systems: the vector store finds relevant passages; another application component can feed those passages into context for a language model to generate answers.

## 1. The Big Picture

A semantic search system typically has two main flows:

- **Data ingestion:** receive documents, normalize content, split into smaller passages, generate embeddings for each passage, and store vectors, content, and metadata in a vector store.
- **Retrieval:** receive a question, generate an embedding for the question using a compatible model, find the nearest vectors, apply filter conditions, and return matching content passages.

```mermaid
flowchart TD
    A["Source documents"] --> B["Read and normalize"]
    B --> C["Split into chunks"]
    C --> D["EmbeddingModel generates vectors"]
    D --> E["VectorStore persists vectors, content, metadata"]
    Q["Search question"] --> QE["EmbeddingModel generates query vector"]
    QE --> S["Similarity search and metadata filtering"]
    E --> S
    S --> R["Relevant passages"]
    R --> X["Application or RAG pipeline"]
```

Retrieval results depend on all three parts: embedding quality, how documents are split and described, and how search is configured in the vector store. Simply picking a good embedding model is not enough to guarantee good results if chunks are cut with broken context or metadata filters are wrong.

## 2. Key Terminology

| Term | Meaning | Role in Module |
|---|---|---|
| **Embedding** | Representation of a text passage as a sequence of floating-point numbers (vector) describing semantic features learned by a model. | Allows comparing content by distance or similarity in vector space. |
| **EmbeddingModel** | Component that generates embeddings from text. In Spring AI, this is the abstraction for applications to work with model providers through a unified interface. | Generates vectors for both data at ingestion time and questions at retrieval time. |
| **Vector / vector dimension** | A vector is the sequence of numbers returned by the model; dimension is the number of elements in the vector. | Vector size must match the vector column and index configuration of the storage backend. |
| **Vector space** | A multi-dimensional space where each vector represents a piece of content. Nearby vectors under a metric can indicate related content. | The geometric foundation of similarity search; individual dimension coordinates should not be interpreted as directly human-meaningful labels. |
| **Document** | Document object in Spring AI, typically containing text content and accompanying metadata. It can represent an entire document or a chunk after splitting. | The unit of data the application passes into and receives back from `VectorStore`. |
| **Chunk / chunking** | A chunk is a passage split from a larger document; chunking is the process of dividing documents into passages. | Enables retrieving the exact relevant part instead of pulling an entire long document. |
| **Metadata** | Attributes describing a chunk, e.g., `sourceId`, `page`, `section`, `tenantId`, `language`, `version`. | Supports filtering, authorization, source traceability, and data lifecycle management. |
| **VectorStore** | Abstraction for storing and searching vector data. Spring AI provides a common interface for applications to work with multiple backends. | Accepts documents for indexing and executes similarity searches. |
| **PGvector** | PostgreSQL extension adding vector data types and operations, along with vector indexing options. | Allows using PostgreSQL to store content, metadata, and vectors within the same database management system. |
| **Similarity / distance metric** | Rule for measuring closeness between two vectors, commonly cosine distance, Euclidean distance, and inner product. | Directly affects search result ordering. Understand whether the backend expresses scores as similarity or distance. |
| **Top K** | Maximum number of results to retrieve in a single query. | Controls the breadth of the returned candidate set. |
| **Similarity threshold** | Threshold used to discard results failing to meet a required similarity level, if supported by the backend and configuration. | Helps curb overly distant results, though it must be calibrated with real evaluation data. |
| **Metadata filter** | Filter condition expression over metadata attributes, such as searching only within a single tenant or document type. | Restricts the search scope by business context and access permissions. |
| **Indexing** | Process of preparing data and index structures for efficient querying. | Separates data ingestion/updates from frequent search operations. |
| **Retrieval** | Process of fetching data passages relevant to a question or query. | Supplies evidence or context for downstream processing. |
| **Reranking** | Step of re-ordering a set of candidate results using another model or criterion. | Can improve result ordering after vector search, at the cost of increased latency and expense. |
| **Hybrid search** | Combining vector search with keyword search or another retrieval method. | Useful when queries include identifiers, proper nouns, reference numbers, or terms requiring exact matching. |

### 2.1. An Embedding Is Not a Summary

An embedding does not store sentences in a form that can be directly decoded back into text. It is a numerical representation learned by a model to serve tasks such as semantic comparison. Two sentences using different words can still have nearby vectors if they express a similar meaning; conversely, passages sharing similar words are not necessarily related in intent.

The vector for the same text can differ when using different embedding models, model versions, preprocessing steps, or configurations. Therefore, data indexed with one model must be queried with a compatible model. When changing models or embedding dimensionality, you usually must regenerate embeddings and update the storage structure accordingly.

### 2.2. How Are Document, Chunk, and Metadata Related?

A `Document` in Spring AI typically holds text content along with a metadata map. When splitting a source document into multiple chunks, each chunk should retain enough metadata to identify its source and position. For example, a handbook might be split into multiple passages; each passage keeps `sourceId`, `page`, `section`, `chunkIndex`, and `version`. When results are returned, the application can use these attributes to display sources, check permissions, or locate the original document.

Metadata does not replace chunk content. Content supplies the information for the search model to represent via embeddings; metadata supports filtering and management. Filterable fields should have consistent data types and conventions. Avoid putting every business attribute into metadata unless there is a clear need for filtering, authorization, or traceability.

### 2.3. Similarity, Distance, Top K, and Threshold

Cosine, Euclidean, and inner product measure relationships between vectors in different ways. With cosine, users typically care about vector direction; Euclidean measures geometric distance; inner product computes the dot product and can be affected by vector magnitude. No single metric is universally best for every model and dataset.

The names `similarity` and `distance` do not share the same score direction: higher similarity is usually better, whereas lower distance is usually closer. Backends may transform or normalize scores in their own ways. When using thresholds, confirm the meaning and value range of the score returned by the Spring AI version and vector store in use; do not copy a threshold from another system without testing.

`Top K` caps the number of results retrieved, while threshold sets the minimum required match quality. Increasing K can raise the chance of finding a useful passage, yet also passes more noise downstream. Too strict a threshold can miss good results; too loose a threshold can reduce precision. These two parameters should be tuned together using sample queries.

## 3. Prerequisites

You do not need an in-depth machine learning research background to get started. However, the following knowledge will help you understand the processing flow and troubleshoot integration issues on your own.

| Area | What to Know | Why It Matters |
|---|---|---|
| **Core Java** | Classes, interfaces, collections, generics, exceptions, streams, and dependency management. | Reading and organizing Spring AI integration code, processing `Document` lists and query results. |
| **Spring Boot** | Dependency injection, beans, configuration via properties/environment variables, profiles, and application lifecycle management. | Declaring and configuring `EmbeddingModel`, `VectorStore`, datasource, and related components. |
| **REST APIs and service config** | Basic HTTP, timeouts, retries, environment variables, and secret management. | Connecting to embedding providers, handling network errors, rate limits, and protecting API keys. |
| **SQL and PostgreSQL** | Tables, data types, keys, transactions, indexes, migrations, and conditional queries. | Understanding how PGvector stores vectors alongside relational data and how to operate the schema. |
| **Basic vector concepts** | Vectors as number sequences; dimensionality; intuitive understanding of distance and similarity. | Understanding search results and compatibility requirements between models and storage. |
| **Text and document processing** | Reading files, text normalization, heading structures, pages, tables, and extracted data. | Input data and chunk quality strongly influence retrieval quality. |
| **Basic LLM/RAG concepts** | Prompts, context windows, and the role of the retrieval step in RAG. | Knowing the responsibility boundaries of a vector store and how retrieval results are used. |

If you are unfamiliar with PostgreSQL, review SQL, transactions, and indexes before diving deep into PGvector. If you have not studied RAG yet, you only need to understand that retrieval fetches relevant passages to supply context; answer generation is a separate step you can learn afterward.

## 4. Recommended Learning Order

Follow the sequence from input data to retrieval, and only then move to optimization and operations. Each stage produces a verifiable outcome before moving on to the next.

### Step 1: Understand the Problem and Data Flow

Identify document types, querying users, data scale, authorization requirements, and how the application uses results. Distinguish data ingestion from data retrieval; determine when documents are added, updated, or deleted.

**Target outcome:** describe the flow from source documents to a list of relevant chunks, while specifying which data must be stored for traceability and filtering.

### Step 2: Master Embeddings and EmbeddingModel

Learn how text becomes vectors, dimensionality, token limits, batching, latency, and provider costs. Inspect the model configured in Spring AI and verify that the same configuration is used for both ingestion and querying.

**Target outcome:** generate embeddings from sample texts, verify dimensionality, and understand why vectors from incompatible models cannot be mixed arbitrarily.

### Step 3: Process Documents and Design Chunking

Read and normalize documents before splitting. Prefer splitting by natural structure such as headings, sections, paragraphs, or pages; only then use token limits to adjust size. Overlap can preserve context across chunk boundaries, though excessive overlap increases duplicate data, embedding costs, and redundant results.

Design metadata from the start: source document ID, location, document type, version, tenant, or access permissions if applicable. Maintain the ability to trace chunks back to the exact source.

**Target outcome:** produce a list of `Document`s with clear content, sensible sizes, and consistent metadata; manually inspect several chunks from the beginning, middle, and end of a document.

### Step 4: Integrate VectorStore and PGvector

Learn Spring AI's `VectorStore` interface and the specific implementation connecting to PostgreSQL/PGvector. Prepare the database, enable the `vector` extension, and configure connections, schema, vector dimensionality, and an appropriate metric. Verify migrations and database permissions before ingesting data.

**Target outcome:** the Spring Boot application can persist a set of test documents and read back the corresponding records. Confirm that storage dimensionality matches the embedding model.

### Step 5: Perform Similarity Search

Send a question through the same compatible embedding model, then use `VectorStore` to find the nearest passages. Experiment with changing `topK`, metric, and threshold; observe accurate matches, missed matches, and irrelevant passages returned.

**Target outcome:** write a query flow that returns chunks along with source metadata, while explaining how each parameter affects the results.

### Step 6: Filter by Metadata and Control Retrieval Scope

Use filters to restrict document type, tenant, language, status, or version. For multi-user data, authorization conditions must be enforced server-side and inside the appropriate storage query; never rely on filtering results after sensitive data has already been returned to the application.

**Target outcome:** demonstrate that queries only return data within the scope the user is permitted to access, even when the question resembles content belonging to another tenant.

### Step 7: Evaluate Retrieval Quality

Build a question set representative of real scenarios and label which documents or chunks are relevant. Measure outcomes at the retrieval step before evaluating the LLM's final answers. Compare configurations of chunking, embedding model, metric, Top K, and threshold on the same query set.

**Target outcome:** have a test query set, evaluation criteria, and documented observations on which configurations improve or degrade quality.

### Step 8: Optimize Cost and Operations

Measure timing for extraction, chunking, embedding calls, database writes, and queries. Consider batching, caching embeddings by content and model version, controlled retry handling, concurrency limits, document-versioned updates/deletions, and re-indexing strategies. For large datasets, learn ANN indexes such as HNSW or IVFFlat in PGvector and measure trade-offs among speed, memory, index build time, and result recall.

**Target outcome:** have a safe re-ingestion workflow, observable error and cost tracking, and before/after optimization metrics.

## 5. Example Spring AI Usage Flow

The example below illustrates how an application adds `Document`s to `VectorStore` and then searches by question. `VectorStore` is assumed to be configured with an appropriate backend and embedding model in the Spring application context. Exact API names and configuration details may vary with the Spring AI version used by your project.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexExample() {
        List<Document> chunks = List.of(
            new Document(
                "PGvector allows PostgreSQL to store and search vector data.",
                Map.of(
                    "sourceId", "database-guide",
                    "section", "pgvector",
                    "tenantId", "tenant-a"
                )
            )
        );

        vectorStore.add(chunks);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("tenantId == 'tenant-a'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

In this example, `add` accepts `Document`s for the vector store to index; the implementation uses the configured embedding model to generate vectors. When searching, `query` is a natural-language question, `topK` caps the number of results, threshold sets a match-level condition, and filter scopes data by metadata. The value `0.70` is purely illustrative, not a universal threshold for every model or backend. Check how your backend interprets scores and calibrate with your own application's evaluation query set.

In real systems, do not hardcode `tenantId` as in this example. Filter values must be derived from authenticated identity and permissions on the server side. Also test edge cases such as missing metadata, stale data, revoked-access documents, and cross-tenant query attempts.

## 6. Design Decisions to Understand

### 6.1. Choosing Chunk Size

Chunks that are too large can cover multiple topics, making embeddings unfocused and flooding prompts with extraneous text. Chunks that are too small can lose context, separating a definition from its explanation or a step from its conditions. Experiment with multiple sizes on your system's actual document types, inspect passage boundaries, and measure retrieval quality.

Do not split solely by character count if documents have rich structure. Headings, sections, tables, code blocks, and lists may require specialized handling. For tables or scanned documents, verify text extraction quality before tuning chunking.

### 6.2. Choosing an Embedding Model and Metric

Evaluate models by language, business domain, token limit, dimensionality, quality on representative queries, latency, availability, and cost. If the system contains Vietnamese data, test directly with Vietnamese questions, abbreviations, product names, and domain terminology.

The metric must be compatible with how the model was trained and how the backend builds indexes. Do not compare raw scores across two models or two backends as if they shared a common scale. When changing models, plan for re-embedding, dimensionality checks, index updates, and controlled data migration.

### 6.3. Designing Metadata and Data Lifecycle

A pragmatic metadata set usually includes a stable source ID, position in the document, content type, version, and filterable attributes. Chunk IDs should support repeated updates without creating uncontrolled duplicates. When a document changes, define how old chunks are replaced or deleted; when a document is deleted or has access revoked, corresponding vectors and content must be handled as well.

Metadata used for authorization must be generated or controlled on the server side. Never trust tenant or role values supplied directly by clients. Also test backend filter behavior when metadata is missing or has an unexpected data type.

### 6.4. When Do You Need Hybrid Search or Reranking?

Vector search fits queries expressing meaning in natural language. Keyword search can perform better when users need error codes, contract numbers, class names, product codes, or strings requiring exact matching. Hybrid search combines these two signal sources.

Reranking can re-order a small candidate set to prioritize passages closer to the question. Because it usually adds an extra computation step, measure the quality improvement against cost and latency before rolling it out to production.

## 7. Evaluating Retrieval Quality

Do not evaluate a system merely with a few trial questions or the impression that final answers look reasonable. Prepare a representative query set, identify the expected relevant chunks, and re-run after every configuration change.

| Metric | Question Answered | How to Interpret |
|---|---|---|
| **Precision@K** | Out of the top K results, how many are relevant? | High when the returned list has little noise. |
| **Recall@K** | Out of known relevant results, how many does the system find in the top K positions? | High when few necessary items are missed. |
| **MRR** | How early does the first relevant result appear? | Useful when users primarily need one correct result near the top of the list. |
| **nDCG@K** | How well are results with varying relevance levels ordered? | Useful when graded relevance labels exist and top positions matter more. |
| **Latency** | How long does a query take? | Measure embedding time, database query time, and additional steps separately. |
| **Cost per query / ingestion** | How much does each query or ingestion batch cost? | Helps reveal the impact of chunk size, model call counts, and batching. |

Evaluating retrieval separately helps pinpoint whether errors come from data/chunking/embedding or from answer generation. When comparing two configurations, use the same query set, the same labeling criteria, and record data version, model, metric, filter, Top K, and threshold.

## 8. Common Mistakes

- **Dimension mismatch:** the embedding model returns vectors whose dimensionality differs from the vector column or index configuration. Verify model config, schema, and migrations.
- **Using two incompatible models:** data is ingested with one model while questions are embedded with another. Keep configurations unified or regenerate all embeddings when switching models.
- **Chunks losing context:** content gets cut between a heading and its explanation, or tables are split without preserving structure. Inspect actual chunks rather than only looking at splitter settings.
- **Inconsistent metadata:** field names, data types, or values differ across ingestion runs. Standardize metadata schemas and test filters.
- **Picking thresholds by intuition:** scores do not share the same meaning across backends. Use a labeled query set to calibrate.
- **K too large:** returning many duplicate or irrelevant passages, increasing latency and context volume. Adjust K, chunking, filters, or add reranking when evidence supports it.
- **Out-of-sync document updates:** old chunks persist after source documents change. Design stable IDs, versioning, and idempotent delete/update workflows.
- **Filtering permissions too late:** the application fetches data across multiple tenants and only strips results at the presentation layer. Enforce permission conditions in server-side queries and test cross-tenant access.
- **Measuring only final answers:** not knowing whether retrieval actually fetched the right evidence. Log and evaluate the chunk list prior to answer generation.

## 9. Checklist Before Moving to Advanced Practice

- [ ] Can explain embedding, vector dimension, `EmbeddingModel`, `Document`, and `VectorStore`.
- [ ] Can distinguish chunking, metadata, indexing, and retrieval.
- [ ] Can describe the data ingestion flow and search flow with a diagram or explanation.
- [ ] Can explain the conceptual differences among cosine, Euclidean, and inner product.
- [ ] Know how `topK`, threshold, and metadata filters affect the result set.
- [ ] Can state compatibility requirements between the embedding model and PGvector's vector schema.
- [ ] Know how to trace a chunk back to its source document and handle updates or deletions.
- [ ] Can explain why authorization filters must be enforced on the server side.
- [ ] Know how to use Precision@K or Recall@K to evaluate retrieval on a sample query set.
- [ ] Know the primary factors affecting ingestion cost, query cost, and latency.

Once you have completed the items above, you have the foundation to dive deeper into each part: configuring `EmbeddingModel`, designing document processing pipelines, integrating PGvector, building filters, and evaluating retrieval quality in Spring AI applications.
