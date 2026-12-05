# Connecting Reader, Transformer, and VectorStore into an ETL Pipeline

To build a knowledge base for a Retrieval-Augmented Generation (RAG) application, source documents must be turned into searchable text segments. In Spring AI, this workflow is typically organized into three roles: a **reader** reads and extracts documents, a **transformer** normalizes/splits/enriches content, and a **VectorStore** receives the processed Documents for indexing and retrieval.

This can be viewed as an ETL (Extract, Transform, Load) pipeline:

- **Extract:** retrieve data from PDF, HTML, plain text, storage systems, or other sources and convert it into `Document` objects.
- **Transform:** clean, normalize, chunk, enrich metadata, and check quality.
- **Load:** pass the chunks into a `VectorStore`; depending on the implementation, the vector store coordinates with an `EmbeddingModel` to generate embeddings and store vectors alongside content and metadata.

A solid pipeline must make data flow clear across each stage, preserve chunk provenance, handle updated documents, and be safe to re-run when failures occur. Simply calling three APIs in sequence is not enough to create an ingestion workflow that can operate reliably long-term.

## Roles of the Three Components

### Reader: extracting source documents

A reader is responsible for reading a data source and producing a list of `Document` objects. Each Document typically contains extracted text along with initial metadata such as file name, page, URL, or source details.

Spring AI provides readers for various data types, for example:

- `PagePdfDocumentReader` reads PDFs page by page.
- `ParagraphPdfDocumentReader` reads PDFs by paragraph structure.
- `TikaDocumentReader` leverages Apache Tika to extract content from many document formats.
- `TextReader` reads plain text content.
- Other readers can handle JSON, Markdown, or specialized data sources depending on the version and integration modules.

A reader should not dictate the entire chunking policy, access control, or retrieval ranking strategy. It focuses on bringing source content into a unified structure. Choose a reader suited to the format and data structure: documents with tables, multi-column layouts, headers/footers, or OCR may require a separate inspection step after parsing.

### Transformer: transforming Documents

A transformer takes a list of `Document` objects and returns a list of transformed Documents. Common tasks include:

- Normalizing whitespace, encoding, and control characters.
- Removing repeated headers/footers or irrelevant content.
- Splitting long text into chunks that fit token limits.
- Preserving or adding source metadata, page numbers, titles, versions, and access permissions.
- Enriching metadata with keywords, summaries, or classification info if required by the pipeline.
- Filtering out empty, duplicate, or invalid content that does not meet ingestion criteria.

`TokenTextSplitter` is a common transformer for splitting content by token size. Spring AI also provides other transformers depending on the version, such as transformers that enrich metadata. Multiple transformers can be composed into explicit stages for easier observability and testing.

A transformer must preserve the meaning of the content. Chunking must not break negations, conditions, units, effective dates, or relationships between headings and body text. When splitting a document into multiple chunks, metadata identifying the original document must be copied or intentionally transformed onto each chunk.

### VectorStore: loading and storing for retrieval

`VectorStore` is the load destination of the pipeline. The common API is `add(List<Document>)`, which accepts prepared Documents. With many Spring AI implementations, the vector store coordinates with the configured embedding model to encode the content, then stores the vector, text, and metadata in the storage system. The exact mechanics depend on the adapter and backend.

VectorStore provides a unified abstraction for the application, while the backend may be a vector database or a search service with vector support. It also provides similarity search and deletion operations according to the implementation's capabilities.

VectorStore cannot automatically fix misparsed content, cannot recover stripped metadata, and does not inherently know which document version is in effect. Those decisions belong to the ingestion pipeline and knowledge management logic.

## ETL Diagram from Source to Vector Index

```mermaid
flowchart TD
    S["Document Source"] --> R["Reader"]
    R --> D["Source Document"]
    D --> T1["Normalize and clean"]
    T1 --> T2["Split into chunks"]
    T2 --> T3["Attach metadata and IDs"]
    T3 --> V["Pre-load validation"]
    V --> L["VectorStore.add"]
    L --> E["EmbeddingModel"]
    E --> I["Vector index + content + metadata"]
    V -. "Failed" .-> X["Log error / quarantine"]
```

The diagram illustrates the logical flow. In some adapters, the embedding step happens inside `VectorStore.add`; in some architectures, the application manages vector generation separately. Regardless of the implementation, ensure document vectors are generated in the exact same embedding space that queries will use.

## Connecting Reader, Transformer, and VectorStore in Spring AI

Spring AI abstractions allow writing pipelines without tight coupling to a single file format or vector database. The following example illustrates a reader reading a PDF, a transformer splitting text, and a vector store receiving the results.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.ai.document.DocumentTransformer;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.core.io.FileSystemResource;

public class KnowledgeIngestionService {

    private final VectorStore vectorStore;

    public KnowledgeIngestionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingestPdf(String filePath) {
        DocumentReader reader =
                new PagePdfDocumentReader(new FileSystemResource(filePath));

        List<Document> sourceDocuments = reader.get();

        DocumentTransformer splitter = new TokenTextSplitter();
        List<Document> chunks = splitter.apply(sourceDocuments);

        vectorStore.add(chunks);
    }
}
```

This is a minimal example showing how to connect the three roles. Imports/configuration, exception handling, metadata, stable IDs, and result validation should be added according to application needs. Constructor APIs and reader/transformer options may vary by Spring AI version; use the exact dependencies managed in your project.

In a Spring Boot application, readers and transformers are often declared as beans for separate configuration and easy replacement. For multiple source types, you can define readers per document type and route their outputs into the same processing pipeline.

Example of separating configuration:

```java
@Configuration
public class IngestionConfiguration {

    @Bean
    DocumentReader policyPdfReader() {
        return new PagePdfDocumentReader(
                new FileSystemResource("data/security-policy.pdf"));
    }

    @Bean
    DocumentTransformer documentSplitter() {
        return new TokenTextSplitter();
    }
}
```

When multiple beans share the `DocumentReader` or `DocumentTransformer` type, use qualifiers or a registry keyed by source type to avoid injecting the wrong bean. The file path in the example is illustrative; deployment environments should load sources from managed configuration and enforce read permissions.

## Designing Transform Steps

A transform stage can usually be broken down into smaller operations. Separating them helps pinpoint exactly which step loses information when retrieval performs poorly.

### 1. Content normalization

Normalization can include removing excess whitespace, invalid control characters, normalizing newlines, and handling character encoding. Exercise caution with technical symbols, source code, tables, numerical figures, and multilingual text. Do not strip punctuation or symbols just because they do not look like prose; they may carry meaning in formulas, error codes, or syntax.

Keep two concepts separate:

- The extracted source content so it can be cross-checked when needed.
- The normalized content used for chunking and embedding.

If you need to retain the original text, store it in a location with appropriate access controls and retention policies. There is no need to copy full sensitive content into logs.

### 2. Splitting documents into chunks

A long document usually needs to be split into smaller Documents for effective embedding and retrieval. Chunk size should be based on document structure, model token limits, and the types of questions the system needs to answer.

Parameters typically worth considering:

| Parameter | Impact |
|---|---|
| Chunk size | Larger chunks hold more context but may span multiple topics; smaller chunks are more focused but risk losing cross-context |
| Overlap | Preserves part of the content between adjacent chunks to reduce boundary context loss |
| Section boundaries | Prefer splitting on headings, paragraphs, sentences, or document structure where appropriate |
| Token limit | Must be compatible with the embedding model and the generation context budget |
| Heading prefix | Can help a chunk retain its topic when retrieved independently |

`TokenTextSplitter` provides token-based splitting with configurable settings. Do not choose chunk sizes based solely on character count because token counts depend on the tokenizer and language. Evaluate against real question sets: verify whether chunks preserve sufficient evidence, avoid excessive duplication, and stay within cost budgets.

### 3. Preserving and enriching metadata

Each chunk should maintain a trail back to its source document. Metadata examples can include:

| Field | Purpose |
|---|---|
| `sourceId` | Identifier of the source document |
| `sourceName` | File name or document title for displaying citations |
| `page` | Page or location within the source |
| `section` | Heading or section code |
| `version` | Content version |
| `effectiveFrom` | Timestamp when the document takes effect |
| `tenantId` | Tenant data scope |
| `classification` | Data classification label |
| `chunkIndex` | Order of the chunk within the document |

Metadata must come from trusted sources or be computed within the pipeline. Do not accept `tenantId`, access permissions, or security classifications from unvalidated user-supplied content. If metadata filters restrict retrieval, missing or incorrect metadata can lead to data leakage.

### 4. Generating stable chunk IDs

Each chunk should have a unique ID. A common strategy combines the source ID, version, and chunk sequence number or content hash. IDs should remain stable within a pipeline version so re-ingestion can recognize the same record.

Example:

```java
String chunkId = sourceId + "-" + version + "-" + chunkIndex;
```

If the chunking algorithm changes, `chunkIndex` may point to different content. In that case, bump the pipeline version or include a content/chunking-config hash in the ID strategy. Do not reuse old IDs for new content if the backend treats `add` as an upsert, as this may overwrite the wrong record or leave stale chunks behind.

## Pre-load Validation

Before calling `VectorStore.add`, the pipeline should verify minimum criteria:

- The Document has non-empty content and does not consist solely of headers/footers.
- The chunk does not exceed the chosen token limit.
- Source metadata, version, and permission scope are present.
- Chunk IDs are unique within the batch and align with the synchronization strategy.
- Content has not had critical conditions or structure cut off.
- Chunks are not unintentionally duplicated.
- The embedding model and index configuration are compatible.

Chunks failing validation should be recorded in a quarantine area or error list for reprocessing. Do not silently drop them, as doing so causes ingested counts to diverge from expectations and makes missing-knowledge incidents hard to investigate.

## Batch Loading and Handling Large Datasets

Reading all documents and submitting all chunks in one call may work for small datasets. For large repositories, process in batches to bound memory, throttle embedding API calls, and limit blast radius when a batch fails.

An illustrative loop:

```java
int batchSize = 100;

for (int start = 0; start < chunks.size(); start += batchSize) {
    int end = Math.min(start + batchSize, chunks.size());
    List<Document> batch = chunks.subList(start, end);

    vectorStore.add(batch);
}
```

The number 100 is merely an example, not a universal default for every system. Batch size should be chosen based on provider API limits, token volume, vector database throughput, memory, and retry mechanisms. Smaller batches may be needed when hitting oversized-request or payload limits.

For very large sources or continuously updated feeds, the pipeline can be structured asynchronously or orchestrated with Spring Batch to manage jobs, checkpoints, retries, and per-step state. The choice of orchestration tool depends on operational requirements; the Reader/Transformer/VectorStore abstractions still handle data processing within each step.

## Idempotency, Updates, and Index Deletion

Ingestion pipelines frequently need to re-run after failures, document edits, or embedding model changes. If re-runs create duplicate records or leave stale chunks behind, the knowledge base gradually drifts into inconsistency.

An idempotent pipeline ensures that the same input and processing version produce the same set of chunk IDs and metadata. On re-run, the system can upsert or replace data according to the vector store's contract.

A document update workflow should:

1. Identify the source ID and new version.
2. Generate new chunks with explicit IDs and metadata.
3. Load the new chunks into the target index or a new versioned index.
4. Verify counts, metadata, and retrievability.
5. Delete or deactivate old chunks according to the chosen strategy.
6. Record the active index version and completion timestamp.

Avoid simply appending new chunks while keeping all old chunks indefinitely. If two conflicting document versions appear together in retrieval results, the model may blend them into an incorrect answer. Establish retention policies, effective dates, and rules for selecting the authoritative version.

Data deletion must account for data protection requirements and retention periods. If a document is revoked or a user requests deletion under policy, the pipeline must be able to locate all related chunks via `sourceId` or trusted metadata and confirm their removal from relevant indexes.

## Error Handling and Re-runnability

A pipeline error can occur in the reader, transformer, embedding provider, or vector database. Distinguish whole-job failures from single-document or single-batch errors.

| Failure Point | Example | Handling |
|---|---|---|
| Reader | Corrupted file, unsupported format, OCR failure | Mark document as failed, store error code, and send to processing queue |
| Transform | Empty content, chunk over limit, missing metadata | Do not load invalid chunks; log the specific validation rule failed |
| Embedding | Timeout, rate limit, model unavailable | Bounded retry with backoff and attempt tracking |
| VectorStore | Connection error, rejected batch, schema mismatch | Retry if transient; quarantine batch if data/config error |
| Synchronization | Partial batch written before job failed | Use stable IDs, checkpoints, and reconciliation before re-running |

Retries are only suitable for potentially transient errors such as timeouts or rate limits. Do not retry indefinitely on format errors, dimension mismatches, or invalid metadata. When a batch may have been partially written, determine backend behavior and reconcile by ID before resending.

Each ingestion run should track `ingestionJobId`, source ID, source version, pipeline version, and per-stage status. This answers: which documents were read, how many chunks were created, which batches were written, which batches need re-running, and which index holds which version.

## Observability, Security, and Cost

A pipeline can run without errors and still deliver poor quality. Monitor both operational metrics and data quality:

- Count of documents read successfully / failed.
- Document count before and after transform; average chunks per document.
- Rate of empty, duplicate, or rejected chunks.
- Duration of parse, transform, embedding, and load stages.
- Batch count, retry count, provider errors, and records written.
- Versions of reader, transformer, embedding model, and index.
- Embedding cost, ingestion throughput, and vector store storage size.

Avoid logging full source text or prompts if they may contain personal data, secrets, or internal content. Prefer logging IDs, counts, durations, statuses, and approved observable metadata. Restrict log access, set retention periods, and mask sensitive data.

For multi-tenant data, attach authorization metadata from trusted sources and verify filters prior to ingestion. Do not wait until query time to infer permissions from text content. A document mistakenly placed in a shared index can be exposed if another query retrieves that chunk.

To control costs, deduplicate documents, cache parse results, re-embed only when content or embedding config changes, choose appropriate batch sizes, and avoid overly tiny chunks. However, optimizations must be verified against an evaluation question set: reducing chunks or dropping metadata can lose evidence and degrade citation quality.

## Testing the ETL Pipeline

Test each stage independently as well as representative integration flows:

1. **Reader:** given sample documents, verify extracted content and source metadata.
2. **Transformer:** verify chunking, overlap, IDs, and metadata preservation.
3. **Validation:** verify invalid Documents are quarantined with specific reasons.
4. **Load:** verify the vector store receives the expected chunk count and items are retrievable.
5. **Idempotency:** re-run the same source and verify no unintended duplicate records are created.
6. **Update/delete:** modify or revoke a document and verify the index reflects the correct version.
7. **Security:** verify metadata filters do not return chunks outside the tenant or ACL.

One integration test can use a mock vector store to verify the pipeline calls `add` with the right set of Documents; another can use a real vector store in a test environment to evaluate embedding and retrieval. Checking chunk counts alone does not prove content was ingested properly: inspect representative chunks and run test queries with known expected answers.

## Complete Operational Workflow Example

Suppose an application needs to ingest a set of internal policies. A job can execute as follows:

```mermaid
flowchart TD
    A["Receive document and create ingestionJobId"] --> B["Verify source and read permissions"]
    B --> C["Reader extracts Document"]
    C --> D["Normalize and split into chunks"]
    D --> E["Attach sourceId, version, page, tenantId"]
    E --> F["Validate content, ID, and metadata"]
    F --> G{"Passed criteria?"}
    G -- "No" --> H["Quarantine and log reason"]
    G -- "Yes" --> I["Batch load into VectorStore"]
    I --> J["Reconcile counts and run sample queries"]
    J --> K["Mark index version as ready"]
```

The job should only mark the data version as ready after required batches are written and verified. If the system uses a new index to replace an old one, it can finish loading and evaluating before switching query traffic. This reduces the risk of users querying a partially updated index.

## Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Sending reader output straight to vector store without checks | Empty content, bad parses, or headers/footers get indexed | Add transform and validation steps |
| Chunking before normalizing | Chunks contain garbage or split improperly across structure | Choose a transform order suited to the document type |
| Dropping source metadata | Cannot cite sources or delete by original document | Propagate metadata to all chunks |
| Generating random IDs on every run | Hard to re-run and prone to duplicates | Use stable IDs based on source/version/chunk |
| Loading all data in one giant batch | High memory usage, easy limit breaches, hard to retry | Split into batches and checkpoint |
| Retrying data errors | Creates failure loops and wastes cost | Separate transient errors from permanent errors |
| Appending new versions without handling old chunks | Retrieval returns outdated content | Implement update, deletion, and versioning policies |
| Attaching tenant from unauthenticated requests | Can produce incorrect authorization metadata | Derive permissions from server-side identity and trusted sources |
| Marking job complete immediately after calling add | Misses partial writes or backend errors | Reconcile, run sample queries, and mark complete after verification |

## ETL Pipeline Design Checklist

Before putting a document ingestion pipeline into production, confirm:

- The reader fits the source format and structure.
- Parsed content can be cross-checked against the original document.
- Transformers normalize and chunk according to practical limits.
- Every chunk retains source metadata, version, and access permissions.
- Chunk IDs are stable, unique, and support updates/deletes.
- Validation and quarantine exist for non-conforming data.
- Batch size, retries, checkpoints, and reconciliation match backend behavior.
- The embedding model and index share the same representation-space contract.
- Counts, latencies, errors, costs, and retrieval quality are monitored.
- Procedures exist for updates, deletions, re-runs, and rollbacks.

Connecting reader, transformer, and `VectorStore` into an ETL pipeline turns knowledge ingestion into a controllable process. The reader converts sources into `Document` objects, the transformer builds meaningful chunks while preserving metadata, and the vector store indexes them for retrieval. When paired with stable IDs, validation, batching, observability, and lifecycle management, the pipeline can be safely re-run, support citations, and supply reliable data to downstream RAG stages.
