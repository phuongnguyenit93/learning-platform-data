# Separating Ingestion, Transformation, Indexing, and Retrieval

A Retrieval-Augmented Generation (RAG) application typically has two separate execution flows. The data ingestion flow brings documents from sources into a vector store; the question-answering flow uses a question to find relevant document chunks and puts them into the context of a language model. Splitting the system into ingestion, transformation, indexing, and retrieval stages gives each stage clear inputs, outputs, responsibilities, and measurement criteria.

In Spring AI, `Document` is the key exchange structure between stages. `DocumentReader` reads data into a list of `Document` objects; `DocumentTransformer` transforms that list; `TokenTextSplitter` is a transformer used to split text; `VectorStore` provides the interface for writing and searching documents in a vector store. These abstractions allow the application to swap data sources or vector store providers without rewriting the entire RAG flow.

## 1. Architectural Overview

```mermaid
flowchart LR
    subgraph Ingestion[Data ingestion flow]
        A[Data sources] --> B[Ingestion and extraction]
        B --> C[Normalization and cleaning]
        C --> D[Chunking and metadata attachment]
        D --> E[Embedding generation and indexing]
        E --> F[(Vector store)]
    end

    subgraph Query[Query flow]
        Q[Question] --> R[Query normalization or rewriting]
        R --> S[Query embedding and search]
        F --> S
        S --> T[Filtering, ranking, and context selection]
        T --> U[Contextual prompt]
        U --> V[Language model]
        V --> W[Answer and source citations]
    end
```

The data ingestion flow usually runs when new documents arrive, documents change, or a scheduled sync runs. It can execute asynchronously and process in batches. The query flow runs when a user asks a question and typically must meet low latency requirements. Both flows share the data contract and index store, yet have different cadences and operational requirements.

| Stage | Input | Output | Primary responsibility |
|---|---|---|---|
| Ingestion | Files, web pages, databases, business systems | Raw content with source information | Read complete data, identify source and version |
| Transformation | Raw content | Normalized and chunked `Document` instances | Clean, preserve structure, attach metadata |
| Indexing | Document chunks | Searchable vectors and metadata | Generate embeddings, write, update, and delete index entries |
| Retrieval | Question and access control context | Relevant chunks with provenance | Search, permission filtering, ranking, and context selection |

Boundaries between steps should be represented by structured data. If a step returns only plain text strings while losing document ID, version, or access permissions, downstream steps will struggle to cite sources, update records, and protect data accurately.

## 2. Ingestion: Fetching Data and Preserving Provenance

Ingestion is responsible for connecting to sources, reading content, and recording where each document came from. Sources can be PDFs, Word files, HTML, web pages, data tables, databases, or APIs of an internal system. The appropriate reader depends on the source format and authentication mechanism.

With Spring AI, a `DocumentReader` returns a list of `Document` objects. Each `Document` holds the content and accompanying metadata. Metadata is where information needed for later traceability or filtering is stored, for example:

| Metadata | Purpose |
|---|---|
| `source_id` | Stable identifier of the document in the source system |
| `source_uri` | Path or address that can reopen the source |
| `source_version` | Version, revision number, or checksum of the source |
| `tenant_id` | Organizational scope owning the data in a multi-tenant system |
| `access_groups` | Groups or scopes permitted to read the document |
| `created_at`, `updated_at` | Creation and update timestamps at the source |
| `content_type` | Format or type of the extracted content |

For example, when reading a policy document from a file store, its content and metadata can be represented as follows:

```java
Document document = new Document(
    extractedText,
    Map.of(
        "source_id", "policy-refund-2026",
        "source_uri", "s3://company-docs/policies/refund.pdf",
        "source_version", "sha256:8f2a...",
        "tenant_id", "tenant-42",
        "access_groups", List.of("support", "finance"),
        "content_type", "application/pdf"
    )
);
```

This snippet illustrates creating a `Document` after a reader has extracted text; `extractedText` and source metadata are supplied by the application. In production implementations, do not rely on a file path as the sole identifier if the source can be renamed or moved. Use a stable `source_id` and store the version separately.

Ingestion also needs to detect cases that cannot be indexed: empty files, corrupted files, unsupported formats, image-only content without OCR, authentication errors, or temporarily unreachable sources. Recording errors per document prevents one broken file from halting the entire batch. For mutable sources, capture timestamps or versions to determine when re-ingestion is required.

Not all readable data should enter the vector store. Before handing off to the transformation step, the application should enforce allowed-source policies, exclude out-of-scope data, and define how secrets or personal data are handled. Redacting data in the final prompt is no substitute for controlling data right at ingestion.

## 3. Transformation: Normalizing Content and Chunking

Text extracted from diverse sources is often inconsistent. PDFs may contain mid-sentence line breaks, HTML may include menus and footers, and documents may repeat headers on every page. The transformation step makes content more consistent prior to embedding.

Common operations include:

- Normalizing Unicode, whitespace, and line breaks; removing navigation bars, footers, or repetitive boilerplate with no value.
- Preserving headings, section hierarchy, tables, and relationships between parts when they are meaningful to questions.
- Standardizing metadata and adding location details such as page number, section title, or source paragraph.
- Detecting duplicate content and handling documents that have been revoked or superseded.
- Masking or removing sensitive fields per data policy before storing content and generating embeddings.

After normalization, long text must be split into smaller segments (*chunks*). Both embedding models and generative models have token limits; a chunk that is too long can lose focus when embedded, while a chunk that is too short can lack context to be understood. Chunk size is therefore a design parameter to be measured against real question sets.

Common chunking strategies:

| Strategy | How it works | Best suited when |
|---|---|---|
| By token size | Splits text by target token count, optionally with overlap | Content is relatively uniform and size limits are needed |
| By structure | Prioritizes boundaries of headings, sections, paragraphs, pages, or records | Documents have clear structure such as guides, contracts, or technical docs |
| Semantic | Splits where topic or meaning shifts | Long prose spanning multiple topics without formatting boundaries |
| Parent-child | Indexes small chunks for search, then fetches a broader parent section | High search precision is needed while still supplying rich context in prompts |

Overlap helps preserve continuity between two chunks on either side of a split boundary. However, excessive overlap creates duplicated content, raises embedding cost, and causes repetitive retrieval results. If documents have structure, prefer splitting by structure first and only then bounding individual chunk sizes.

Spring AI provides `TokenTextSplitter` to split `Document` instances by tokens. The following example illustrates a chunking configuration; values should be tuned for language, document type, embedding model, and the context limits of the model in use.

```java
TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(normalizedDocuments);
```

`normalizedDocuments` is the list of `Document` instances normalized by the application. `apply` produces document chunks for indexing. If you need to handle tables, source code, headings, or special page boundaries, use a specialized transformer or build an appropriate splitting step; pure token-based splitting does not fully understand domain structure.

Each chunk must retain metadata tracing back to the source document. In addition to inherited metadata, the application can add `chunk_id`, `chunk_index`, `page_number`, `section_title`, or `parent_id`. `chunk_id` should be stable across document, version, and logical position to support updates, deletions, and debugging. Do not rely solely on sequential index numbers if inserting a paragraph at the start of a document shifts every subsequent index.

## 4. Indexing: Generating Embeddings and Writing to the Vector Store

Indexing converts chunks into searchable data. An embedding model maps text content into numerical vectors; vectors with close semantic relationships tend to lie near one another under the distance metric supported by the vector store. The vector store persists vectors alongside content or content references and metadata, and exposes a similarity search API.

With Spring AI's `VectorStore` abstraction, the application typically writes a list of `Document` objects using `add`. A vector store configured with a compatible embedding model handles generating embeddings during the write:

```java
// chunks is the list of normalized and split Document items.
vectorStore.add(chunks);
```

Storage internals, batching, and record update behavior depend on the vector store implementation. Therefore, verify how the chosen store handles duplicate IDs, upserts, deletions, metadata filters, and post-write consistency. Do not assume every provider shares the exact same semantics for `add`.

Key decisions in this step include:

1. **Embedding model and vector dimensions:** all vectors in the same index space must be compatible with the configured model and dimensionality. Switching embedding models generally requires re-embedding existing data or building a new index and cutting over in a controlled manner.
2. **Identifiers and updates:** use stable IDs to identify chunks. When a source changes, determine which chunks to add, update, or delete; avoid letting both old and new versions appear together as two competing sources of truth.
3. **Filterable metadata:** store fields needed for tenant, access permissions, document type, version, and time ranges. Field names and data types must remain consistent between write time and query time.
4. **Batching and retries:** write in batches matched to the limits of the embedding provider and vector store. Retry transient failures with bounds, backoff, and safe re-execution.
5. **Deletion and revocation:** when a source document is deleted or loses access rights, related chunks must be deleted or invalidated. Deleting only the source record while leaving stale vectors behind can cause RAG to keep exposing revoked content.

A repeatable ingestion workflow should be *idempotent*: re-running the same document version must not create unbounded duplicate records. A common approach is computing a content checksum, comparing against the indexed version, and processing only changed items. For large changes, you can index into a new namespace or collection, verify it, and then switch the query path to the new version.

## 5. Retrieval: Finding Chunks Relevant to the Question

When a user asks a question, the application converts the question into a search query. With vector search, the embedding model produces a query vector; the vector store compares that vector against indexed vectors and returns the nearest `Document` items. Spring AI represents search parameters using `SearchRequest`.

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(6)
    .similarityThreshold(0.70)
    .filterExpression("tenant_id == 'tenant-42'")
    .build();

List<Document> retrievedDocuments = vectorStore.similaritySearch(request);
```

This is an illustrative example: `topK`, similarity threshold, and filter syntax must be adjusted for the actual vector store, embedding model, and data. Similarity scores do not necessarily share the same meaning or scale across implementations. Do not treat a sample threshold as a universal rule for every system.

Good retrieval must address relevance and access control simultaneously:

- **Filter by permissions before using results:** tenant and permission groups must come from a server-verified identity. Never trust tenant or group values sent directly by the client. Use metadata filters to restrict the document set within the query if the vector store supports it; then still verify permissions according to application policy when needed.
- **Choose result count:** `topK` too low can miss evidence; too high bloats the prompt, raises cost, and introduces noisy content. Pick a value based on retrieval evaluation and context budget.
- **Use an appropriate threshold:** thresholds can filter out irrelevant hits, yet overly high thresholds drop useful documents. Measure precision and recall on a question set with known answers.
- **Deduplicate and diversify:** multiple adjacent chunks from the same document can dominate results. Merge nearby chunks, cap chunks per source, or increase source diversity.
- **Combine with keyword search:** product names, error codes, clause numbers, and exact identifiers often suit keyword matching. Hybrid search combining keyword and vector signals can improve these cases.
- **Reranking:** when needed, fetch a broader candidate set and use a reranker to sort by relevance to the question. This step adds latency and cost, so measure its benefit before enabling it by default.

Before sending documents to the model, the application must construct a bounded context. Each chunk should include sufficient source information to explain the answer, such as document title, section heading, page number, and source link. If citations must be shown to users, preserve the link between each retrieved chunk and its real position in the original document; do not ask the model to guess URLs or page numbers.

## 6. Assembling the Steps into a Spring AI Pipeline

A simple ingestion flow can be expressed with Spring AI abstractions as follows. The `normalize` and `attachChunkMetadata` functions are application-defined logic, since cleaning rules and metadata depend on each data domain.

```java
List<Document> sourceDocuments = documentReader.get();

List<Document> normalizedDocuments = normalize(sourceDocuments);

List<Document> chunks = splitter.apply(normalizedDocuments);
chunks = attachChunkMetadata(chunks);

vectorStore.add(chunks);
```

The query flow starts from the question and returns retrieved chunks:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(6)
    .filterExpression(authorizedMetadataFilter)
    .build();

List<Document> evidence = vectorStore.similaritySearch(request);
String context = assembleContextWithSources(evidence);
```

`authorizedMetadataFilter` must be constructed from server-verified permissions. `assembleContextWithSources` is application logic to bound length, remove duplicate content, and preserve source info. The application then passes `context` alongside the question into a prompt or an appropriate RAG advisor mechanism. Using `VectorStore` does not automatically guarantee a grounded answer; quality still depends on retrieval, prompt construction, and output verification.

In larger applications, split stages into services or jobs with explicit contracts. For instance, `IngestionService` orchestrates reading and transformation; `IndexingService` manages embeddings and vector writes; `RetrievalService` enforces permissions, search, and ranking; `AnswerService` builds prompts and calls the model. You can start with a single simple service, then split when you need asynchronous execution, independent scaling, or provider swapping.

## 7. Data Synchronization and Handling Changes

The vector index is a search-optimized representation of the source data. It can lag behind the source for a period, so the system needs an explainable synchronization policy.

An update flow typically consists of: detecting a changed document; reading the new version; normalizing and chunking; creating or updating chunks; confirming successful writes; and finally deleting chunks of the old version. If old chunks are deleted before new ones are written, a mid-flight failure can make the document vanish from search. For high availability requirements, write the new version first, verify it, and then switch the active alias or version status.

Event-emitting sources can publish notifications for document creation, modification, or deletion. For sources without event support, run scheduled scans comparing checksums or `updated_at`. Either way, persist processing state per document so work can resume after failures, avoid omissions, and detect stuck records.

Useful processing states include `DISCOVERED`, `EXTRACTED`, `TRANSFORMED`, `INDEXED`, `FAILED`, and `DELETED`. Storing status, timestamp, version, and failure reason helps operations know where a document stopped. Do not rely solely on text logs to infer the state of millions of documents.

## 8. Measuring Quality and Operations

Each stage needs its own metrics to pinpoint where failures occur:

| Area | Metrics to track | Question to answer |
|---|---|---|
| Ingestion | Successfully read sources, extraction error rate, sync lag, data age | Are documents fetched completely and on time? |
| Transformation | Document and chunk counts, chunk length distribution, empty or duplicate chunk rate | Does post-processed content retain its meaning and enough context? |
| Embedding and indexing | Embedding time, vectors written, write errors, update and deletion lag | Does the index reflect the current source version? |
| Retrieval | Recall@k, precision@k, MRR or nDCG, search latency, no-result rate | Does the right evidence appear in the retrieved set? |
| Answer generation | Citation accuracy, faithfulness to evidence, appropriate abstention rate, tokens and cost | Is the answer supported by documents and within budget? |

Build an evaluation question set with known relevant documents. Whenever changing chunk size, overlap, embedding model, `topK`, threshold, or reranker, rerun the same evaluation suite to compare. Measuring only the final answer makes it hard for teams to distinguish failures caused by missing retrieved evidence from failures caused by the model misinterpreting evidence.

Cost can be controlled by indexing only changed items, deduplicating before embedding, batching, and choosing sensible chunk sizes. On the query path, limit chunk count and total context tokens, consider caching repeated queries, and enable reranking only when quality gains justify the latency. Result caches must include permission scope and index version in the cache key; otherwise, users could receive results generated for a different access scope.

Logs and traces should correlate a question with the search query, selected chunks, index version, and model call. When logging, avoid storing full sensitive content unnecessarily; log document IDs, search scores, lengths, version identifiers, and sanitized diagnostic details instead.

## 9. Common Architectural Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Answer lacks information present in documents | Extraction error, chunking cuts off context, or retrieval misses the chunk | Inspect post-extraction text, chunk boundaries, and Recall@k |
| Results contain outdated documents | Versions out of sync or old chunks not deleted | Use source version, checksum, and controlled replacement workflows |
| Results repeat the same content | Overlap too large or multiple adjacent chunks selected together | Deduplicate, cap chunks per source, and tune overlap |
| Users see out-of-scope documents | Missing permission metadata or filter built from client data | Build filters from server-side identity and check permissions before assembling context |
| Embedding errors after switching models | Old and new vectors differ in space or dimensions | Build a new compatible index and perform a controlled version cutover |
| Rapid cost growth | Re-ingesting all data, chunks too small, or context too long | Index incrementally, deduplicate, and enforce token limits |

## 10. Design and Testing Workflow

When building a new RAG pipeline, define data sources and permission policies first. Next, choose the extraction approach and metadata to preserve; test a few chunking strategies on a representative document sample; then select the embedding model and vector store. Once the initial index is ready, evaluate retrieval with real questions and tune `topK`, threshold, and context assembly. Finally, test update, deletion, retry, and failure recovery flows to ensure the index never drifts from the source.

A well-designed pipeline can answer four questions at any point in time: where did this content originate; what transformations did it undergo; which version and permission scope does it belong to; and why was it selected for the current question. When those details are preserved end-to-end from `Document` to the vector store and retrieval results, a Spring AI RAG application becomes far easier to audit, update, secure, and optimize for quality.
