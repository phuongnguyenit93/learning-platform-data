# End-to-End Flow: Documents → Chunking → Embeddings → Storage → Retrieval

A semantic search application typically has two flows running independently over time: **data ingestion** and **data querying**. The ingestion flow turns source documents into text passages with vector representations and saves them into a vector store. The query flow turns a question into a vector, searches for the nearest passages in vector space, and returns matching passages to the application.

In Spring AI, `EmbeddingModel` provides the ability to convert text into embeddings; `VectorStore` provides a unified interface to add documents and search by similarity. In standard usage, the application calls `VectorStore.add(...)` and `VectorStore.similaritySearch(...)`; the vector store coordinates with the configured embedding model to generate vectors for both documents and queries. Therefore, there is no need to generate embeddings manually before calling `add` if the vector store adapter is configured properly.

## 1. Viewing the Complete Pipeline

```mermaid
flowchart TD
    subgraph INGEST[Document Ingestion Flow]
        A[Source documents: PDF, HTML, DOCX, business data] --> B[Read and extract content]
        B --> C[Normalize text and attach metadata]
        C --> D[Split into chunks]
        D --> E[VectorStore.add list of Documents]
        E --> F[EmbeddingModel generates vectors for each chunk]
        F --> G[(PGvector / Vector Store)]
    end
    subgraph QUERY[Query Flow]
        H[User question] --> I[VectorStore.similaritySearch]
        I --> J[EmbeddingModel generates query vector]
        J --> K[Nearest neighbor search and apply metadata filter]
        G --> K
        K --> L[Top K relevant Documents]
        L --> M[Display sources or pass into RAG context]
    end
```

| Step | Input | Output | Typical Spring AI Component |
|---|---|---|---|
| Read documents | Source files or records | Content and source information | `DocumentReader`, such as a PDF or Tika reader |
| Normalize | Extracted content | Clean text, consistent metadata | Application logic and `Document` |
| Split passages | Long documents | Multiple smaller `Document`s | `TokenTextSplitter` or suitable splitter |
| Generate embeddings | Content of each passage | Numerical vector representing semantics | `EmbeddingModel` |
| Store | Content, vector, metadata | Searchable records | `VectorStore`, e.g. PGvector |
| Retrieve | Question and filter conditions | List of relevant passages | `SearchRequest`, `VectorStore.similaritySearch(...)` |

The initial steps produce searchable data; the final steps locate that data according to the meaning of the question. The vector store is the bridge connecting both flows.

## 2. Reading and Normalizing Documents

Data sources can be PDFs, Word documents, HTML, web pages, emails, database records, or content supplied by another service. The goal of the reading step is to convert the source into text that the embedding model can process, while preserving information that helps the application identify where the text came from.

In Spring AI, `Document` is the common data unit passed through subsequent steps. A `Document` contains text content, an identifier, and metadata. A suitable reader can produce a list of `Document`s from files; the application can also construct `Document`s directly when data arrives from APIs or databases.

Example of creating a document from extracted content:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document source = new Document(
    "The refund policy applies within 30 days from the date of purchase.",
    Map.of(
        "sourceId", "policy-refund-2026",
        "title", "Refund Policy",
        "documentType", "policy",
        "tenantId", "tenant-a",
        "language", "en"
    )
);
```

Before chunking, normalize issues that affect meaning and retrievability: strip repeated headers/footers, clean up malformed characters, preserve headings and section structure, convert tables into understandable text form, and deduplicate content where appropriate. For multi-page PDFs, preserve page numbers or location info so users can be traced back to the origin of a result.

Metadata should be designed right from this step. Commonly useful fields include `sourceId`, `fileName`, `title`, `page`, `section`, `chunkIndex`, `documentType`, `tenantId`, `ownerId`, `createdAt`, and `version`. Only store fields with a clear purpose; metadata will be used for filtering, authorization, displaying sources, or managing the data lifecycle.

## 3. Splitting Documents into Chunks

Embedding an overly long document usually degrades retrieval accuracy. A single representative vector must cover many topics at once, whereas a user's question typically relates to only one small part. Chunking lets each vector focus on a single idea or topic narrow enough to search effectively.

A good chunk balances three factors:

- **Sufficient context:** the passage must retain the definitions, conditions, subjects, and conclusions needed to be understood independently.
- **Sufficient focus:** avoid combining multiple unrelated topics into the same vector.
- **Traceability:** retain the original document's metadata and add the chunk's sequence number or position.

You can start experimenting with roughly 300–800 tokens per chunk and about 10–20% overlap, though this is only a starting point. Legal documents, operational guides, source code, and structured tables may require different sizes or splitting rules. Prefer splitting along natural boundaries such as headings, sections, paragraphs, or code blocks before cutting at token limits.

Overlap is the portion of content repeated between two adjacent chunks. It helps preserve context when a key point spans a chunk boundary, though excessive overlap creates many near-duplicate vectors, increasing embedding and storage costs.

Spring AI provides `TokenTextSplitter` to split a list of `Document`s by token limits. Illustrative example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = new TokenTextSplitter();
List<Document> chunks = splitter.apply(List.of(source));
```

The default splitter helps stand up an initial pipeline quickly. For real-world data, configure chunk size and overlap according to the Spring AI version you use, or write a custom splitter if you need to preserve heading structures, tables, code blocks, or parent-child document relationships. After splitting, inspect both the content and metadata of the chunks; do not assume every reader or splitter preserves all custom fields the way your application expects.

## 4. Generating Embeddings

An embedding is a multi-dimensional numerical vector generated by a model from text. Texts with close content or meaning tend to have nearby vectors under a distance or similarity metric. Thus, the system can locate relevant passages even when the question uses different words from the document.

For example, the question "How do I get my money back after buying an item?" can find the passage "The refund policy applies within 30 days..." even though the two sentences do not share the same phrase. This capability complements keyword search; it does not guarantee every vector-nearby result is right for the business context.

In Spring AI, `EmbeddingModel` abstracts the embedding provider. When direct invocation is needed, the application can obtain a vector from text:

```java
import org.springframework.ai.embedding.EmbeddingModel;

float[] vector = embeddingModel.embed("Refund policy within 30 days");
```

In a pipeline using `VectorStore`, it is normally unnecessary to call `EmbeddingModel` directly. When adding documents, the vector store sends each `Document`'s content to the embedding model and saves the returned vector. When searching, the vector store generates an embedding for the question and uses that vector to query the data store. Calling `EmbeddingModel` directly is better suited for inspecting vectors, building custom pipelines, or integrating with systems that do not use `VectorStore`.

Two conditions must remain consistent:

1. **Same embedding space:** document vectors and query vectors must be produced by the same model or compatible models, with identical preprocessing. You cannot arbitrarily swap models and keep comparing old vectors with new ones.
2. **Matching dimensionality:** vector size must match the vector column configuration of the storage backend. If changing the model or dimensionality, plan for regenerating embeddings and migrating data.

## 5. Storing Vectors with VectorStore and PGvector

`VectorStore` is Spring AI's abstraction for storing and searching documents by vector. Commonly used methods are:

- `add(List<Document>)`: adds documents; the adapter generates embeddings and persists data per configuration.
- `similaritySearch(SearchRequest)`: finds documents close to the question, optionally bounding result count, similarity threshold, and metadata conditions.
- `delete(...)`: deletes data by document ID or a mechanism supported by the specific adapter.

PGvector is a PostgreSQL extension for storing vectors and performing nearest-neighbor searches. Using PGvector lets applications leverage the PostgreSQL ecosystem, combining relational data, metadata, and vectors in a single database management system. Spring AI provides a PGvector adapter so applications can work through `VectorStore`.

For a Spring Boot project using the PGvector starter, a general configuration might look like:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: app
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 1536 # Example; must match the embedding model's dimensionality
        distance-type: COSINE_DISTANCE
        index-type: HNSW
```

Starter names, configuration properties, and adapter capabilities depend on the Spring AI version. Refer to the exact documentation for your project's version; in particular, check `dimensions`, distance type, and index type. `initialize-schema` is handy during development or initializing a fresh environment. In production environments, manage schema creation permissions and structural changes through the system's migration workflow.

Indexes such as HNSW or IVFFlat accelerate approximate search over large vector sets. They involve trade-offs among speed, memory, index-building time, and result accuracy. Choose an index based on data size, update rate, query load, and empirical measurements.

## 6. Query-Based Retrieval

When a user asks a question, the application sends the question to `VectorStore`. The vector store generates an embedding for the question using the configured model, searches for the nearest vectors in the store, applies metadata filter conditions if present, and returns a list of matching `Document`s.

Query example:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

SearchRequest request = SearchRequest.builder()
    .query("How long can customers request a refund?")
    .topK(5)
    .similarityThreshold(0.70)
    .filterExpression("tenantId == 'tenant-a' && documentType == 'policy'")
    .build();

List<Document> matches = vectorStore.similaritySearch(request);
```

Parameters to understand clearly:

- `query`: the question or phrase to search for. Question quality and preprocessing can affect results.
- `topK`: maximum number of results. A Top K that is too low can miss evidence; too high can pass noisy passages into downstream steps.
- `similarityThreshold`: similarity filtering threshold supported by the adapter. Meaning and score scale can vary by vector store and distance configuration; verify the behavior of the adapter in use.
- `filterExpression`: filtering condition on metadata, such as document type or tenant. Filtering narrows the search scope and supports access control.

Never concatenate arbitrary user-supplied input directly into filter strings. Validate values, normalize inputs, or use safe expression-building mechanisms supported by your Spring AI version. For multi-tenant data, partitioning and access-control conditions must be enforced server-side on every query; never rely on client-submitted requests.

The result of `similaritySearch` is retrieved document passages, not a complete answer generated by a language model. The application can display the passages directly with source information, or pass them into a chat model prompt in a Retrieval-Augmented Generation (RAG) workflow. When using RAG, retain source citations and instruct the model to answer based on the retrieved context.

## 7. Example Combining Steps in a Service

The example below illustrates how a service receives extracted content, splits it into chunks, saves it to the vector store, and performs searches. PDF reading, user authentication, and document lifecycle management are simplified to focus on the Spring AI flow.

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;
    private final TokenTextSplitter splitter;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
        this.splitter = new TokenTextSplitter();
    }

    public void index(String sourceId, String tenantId, String title, String text) {
        Document source = new Document(text, Map.of(
            "sourceId", sourceId,
            "tenantId", tenantId,
            "title", title,
            "documentType", "knowledge"
        ));

        List<Document> chunks = splitter.apply(List.of(source));
        vectorStore.add(chunks);
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .similarityThreshold(0.70)
            .filterExpression("tenantId == 'tenant-a'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

In this example, `tenant-a` is a fixed illustrative tenant value. In real implementations, obtain the tenant from the server-side authentication context and construct the filter using a safe mechanism appropriate for your library version; do not accept arbitrary tenants from clients. Also ensure every chunk inherits `tenantId` and required metadata from the source document. If a splitter or transformation step drops metadata, restore it before calling `add`.

A production service must also handle document updates and deletions. Define a stable ID strategy for documents and chunks, track the relationship between chunks and `sourceId`, and use update/delete operations supported by the adapter. If you only add new versions without cleaning up old chunks, search results may contain outdated or duplicate content.

## 8. Evaluating Retrieval Quality

A pipeline that runs cleanly from a technical standpoint does not necessarily return useful results. Quality must be measured with a question set representative of how users actually look up information.

Basic evaluation workflow:

1. Build a test question set from real business scenarios; for each question, record the documents or chunks considered relevant evidence.
2. Run queries across varying configurations of chunk size, overlap, embedding model, top K, threshold, and filters.
3. Check whether results contain the expected evidence, whether the result ordering makes sense, and whether noisy passages appear.
4. Evaluate retrieval quality and final answer quality separately if the pipeline includes a RAG step.

Some commonly used metrics:

- **Precision@K:** out of the top K results, the proportion that are actually relevant.
- **Recall@K:** the proportion of relevant evidence found within the top K results.
- **MRR:** position of the first relevant result; the earlier the result appears, the higher the score.
- **nDCG:** evaluates ranking order when relevance has multiple graded levels.

In addition to automated metrics, manually inspect hard queries: ambiguous questions, questions using synonyms, long documents, multilingual data, information inside tables, and cases with no matching document. A well-behaved system should be able to return few or no results when evidence is insufficient, rather than forcing seemingly similar results.

## 9. Operations, Security, and Cost Optimization

**Control data lifecycle.** Store source version, ingestion timestamp, processing status, and the mapping between chunks and the original document. When a document changes, re-embed only the affected portion if your workflow allows; when a document is revoked, delete all corresponding chunks. Design ingestion jobs to be safely re-runnable, with batching, retries, and error logging.

**Keep embeddings consistent.** Record the model, version, dimensionality, and preprocessing configuration used to build the index. When changing models, re-embed and plan index migration; never mix vectors from incompatible spaces in the same search.

**Protect data.** Do not put secrets, personal information, or sensitive data into a vector store without proper handling controls. Authenticate read permissions before retrieval; enforce tenant and ACL filters on the server; control database permissions, encrypt connections, and manage backups. Metadata can support filtering, but it does not replace a verified authorization model.

**Reduce embedding costs.** Deduplicate content, ingest only changed documents, batch appropriately, and track version markers to avoid unnecessary vector regeneration. For repeated queries, consider caching embeddings or results if data policies permit and the cache key includes all factors affecting the outcome.

**Optimize search.** Measure query latency, vector count, index size, and result quality. Metadata filters can narrow the search scope; ANN indexes can reduce latency; a well-sized top K helps limit downstream reranking or chat model call costs. If semantic search alone is insufficient, combine it with keyword search (hybrid search) and reranking, then re-evaluate on the same question set.

**Monitor the pipeline.** Track processed document and chunk counts, failed embeddings, ingestion duration, query latency, returned result counts, zero-result query rate, and per-model cost. These metrics help catch reader bugs, missing metadata, model changes, or index quality degradation.

## 10. Common Errors and How to Check Them

| Symptom | Possible Cause | How to Check or Fix |
|---|---|---|
| No results returned | Content not yet ingested, filter too strict, or threshold too high | Check stored chunk count, try relaxing filters in a test environment, and review threshold |
| Semantically close results with wrong content | Chunks mix multiple topics, extraction errors, or unsuitable embedding | Inspect post-reader text, adjust chunk boundaries, and re-evaluate the model |
| Vector size mismatch error | PGvector configuration does not match embedding model | Cross-check model dimensionality against vector column and adapter config |
| Outdated documents still appear | Old chunks were not updated or deleted | Trace `sourceId`, version, and data synchronization strategy |
| Results leak data from another tenant | Missing metadata or filter not enforced on server | Verify metadata on all chunks and enforce authorization conditions server-side |
| Slow queries as data grows | Suboptimal index, low-selectivity filter, or overly large top K | Measure under real load, inspect query plans, and tune index, filter, and top K |

When debugging, check in order: text produced by the reader, chunk content and metadata, embedding model and dimensionality, persisted data, and finally `SearchRequest` and retrieval output. Checking boundary by boundary helps pinpoint which pipeline stage introduced the issue.

## 11. Remembering the Processing Flow

- Source documents are read into `Document`s and tagged with metadata for traceability, filtering, and access management.
- Long documents are split into chunks with sufficient context; size and overlap must be evaluated on real data.
- `EmbeddingModel` turns text into vectors. When using `VectorStore`, add and search operations normally invoke the embedding model internally.
- PGvector persists vectors alongside necessary data and supports nearest-neighbor search.
- `similaritySearch` returns relevant passages; the application decides how to display them or feed them into a RAG step.
- Retrieval quality depends simultaneously on source data, chunking, embedding model, metadata, filters, indexes, and search settings.

Once you understand both the ingestion and query flows, you can trace each step to design, test, and operate a Spring AI Embeddings & Vector Store system with reliable semantic retrieval.
