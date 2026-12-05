# Connecting DocumentReader, DocumentTransformer, and DocumentWriter into an ETL Flow

A semantic search application typically receives documents from many sources: uploaded files, shared directories, object storage, websites, databases, or content management systems. Before search is possible, data must be read, extracted, normalized, split into segments, tagged with metadata, embedded, and stored in a vector store. If each step is implemented separately across multiple services, the ingestion flow easily lacks consistency, becomes difficult to handle errors in, and is hard to re-run when documents change.

Spring AI provides three abstractions to organize this process: `DocumentReader`, `DocumentTransformer`, and `DocumentWriter`. They correspond to the Extract, Transform, and Load stages in ETL. The reader reads the source and produces `Document` instances; the transformer transforms a list of documents; the writer receives the prepared documents to write to the destination. `VectorStore` is a common storage destination: upon receiving documents, the vector store uses the configured `EmbeddingModel` to generate vectors and stores the content along with metadata.

This article explains how to connect the three abstractions into a pipeline, add chunking and metadata, and then operate batch ingestion that can be monitored and safely re-run.

## 1. ETL in Embeddings and Vector Search

ETL stands for Extract, Transform, Load:

- **Extract:** retrieves data from a source and converts it into a representation that the application can process. With Spring AI, the output is typically one or more `Document` instances.
- **Transform:** cleans, normalizes, enriches metadata, filters out unnecessary content, and splits documents into suitable chunks.
- **Load:** sends chunks to a storage destination. When the destination is a `VectorStore`, the write step typically triggers embedding generation and vector storage.

```mermaid
flowchart LR
    A["Data source"] --> B["DocumentReader"]
    B --> C["Document list"]
    C --> D["DocumentTransformer"]
    D --> E["Normalization / metadata / chunking"]
    E --> F["DocumentWriter"]
    F --> G["VectorStore"]
    G --> H["EmbeddingModel"]
    H --> G
    G --> I[("Vector database")]
```

In the diagram, `VectorStore` is an implementation or adapter on the writer side. `EmbeddingModel` generates vectors for the content, while the vector database stores vectors, content, and metadata according to the implementation's capabilities. Readers and transformers do not need to know details about the database being used.

For example, with a Markdown deployment guide file:

1. The reader retrieves the file content and creates a `Document`.
2. A transformer normalizes whitespace and adds `sourceId`, `sourceUri`, and document version.
3. The next transformer splits the content into chunks.
4. The writer passes the list of chunks to `VectorStore`.
5. The vector store calls the configured embedding model and writes the data to PGvector or another vector store.

Separating these steps makes it possible to swap data sources, processing rules, or storage locations without rewriting the entire pipeline.

## 2. Roles and Contracts of the Three Abstractions

In Spring AI, the ETL abstractions are designed to work with lists of `Document`:

| Component | Usage Contract | Responsibility |
|---|---|---|
| `DocumentReader` | Supplies `List<Document>`; inherits the `Supplier<List<Document>>` role | Reads the source and creates initial documents |
| `DocumentTransformer` | Accepts `List<Document>` and returns `List<Document>`; acts as `Function<List<Document>, List<Document>>` | Transforms, filters, enriches metadata, or chunks |
| `DocumentWriter` | Accepts `List<Document>`; acts as `Consumer<List<Document>>` | Writes processed documents to the destination |

These contracts allow chaining steps using familiar operations:

```java
List<Document> documents = reader.get();
List<Document> transformed = transformer.apply(documents);
writer.accept(transformed);
```

`DocumentReader` does not decide how chunking works; `DocumentTransformer` does not need to know whether documents will be stored in PGvector or another system; `DocumentWriter` does not need to know where the original file was read from. Each component focuses on a single responsibility and communicates via `Document`.

Specific packages, readers, and builder options may change across Spring AI releases. Keep dependencies aligned via the BOM and verify the API against the exact version in your project.

## 3. Document as the Intermediate Data Unit

A `Document` typically carries two main parts:

- **Text:** the textual content that the embedding model will process.
- **Metadata:** attributes describing the source, location, content type, version, and filter conditions.

For example, a document can represent a page in a guide document:

```java
import java.util.Map;
import org.springframework.ai.document.Document;

Document document = new Document(
        "Configure a datasource in Spring Boot using JDBC URL, username, and password.",
        Map.of(
                "sourceId", "spring-db-guide",
                "sourceUri", "s3://knowledge/spring-db-guide.md",
                "section", "Datasource configuration",
                "page", 4,
                "language", "en"));
```

Text is the part used to generate embeddings. Metadata supports filtering results, tracing back to the source, displaying locations, and managing the document lifecycle. Avoid stuffing all technical attributes into text if they do not help describe the semantic meaning of the content. For instance, `tenantId`, `sourceUri`, and `ingestedAt` generally belong in metadata.

For structured documents, metadata should be determined right at read time or immediately after parsing. If you wait until after storing vectors to figure out how to recover the source and location, the application may no longer have enough information to determine which page, heading, or record a chunk belongs to.

## 4. Extract: Reading Data with DocumentReader

A reader is responsible for fetching data from a source and converting it into `Document` instances. Spring AI and its integration modules provide readers for several common formats; applications can also write custom readers for databases, object storage, or internal APIs.

For example, using `TextReader` to read a Spring `Resource`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.reader.TextReader;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.Resource;

Resource resource = new ClassPathResource("knowledge/database-guide.md");
DocumentReader reader = new TextReader(resource);

List<Document> documents = reader.get();
```

The reader creates documents from the source content. For PDF, DOCX, HTML, or other formats, choose the appropriate reader/parser and add the required dependencies. For scanned PDFs or images, OCR is needed before passing text into a text embedding model. A reader does not automatically guarantee that every file is completely extracted; you must check page counts, empty text, encoding issues, tables, and reading order.

### Writing a Reader for a Custom Data Source

If data resides in an internal system, you can implement `DocumentReader` by supplying a list of documents. The example below illustrates reading records from a source service:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;

class ProductCatalogReader implements DocumentReader {

    private final ProductCatalogClient catalogClient;

    ProductCatalogReader(ProductCatalogClient catalogClient) {
        this.catalogClient = catalogClient;
    }

    @Override
    public List<Document> get() {
        return catalogClient.findPublishedProducts().stream()
                .map(product -> new Document(
                        "Name: " + product.name()
                                + ". Description: " + product.description(),
                        Map.of(
                                "sourceId", product.id(),
                                "category", product.category(),
                                "status", product.status())))
                .toList();
    }
}
```

`ProductCatalogClient` and `Product` are application-defined types. The reader converts structured records into labeled text and preserves useful attributes in metadata. In large systems, avoid loading the entire catalog into a single list if the data exceeds memory; use pagination or a reader dedicated to processing batches.

## 5. Transform: Normalizing, Filtering, and Enriching Metadata

After reading, data may not yet be suitable for embedding. Some content requires whitespace normalization, removal of repeated headers/footers, filtering out empty records, attaching source identifiers, or converting structured data into readable text.

`DocumentTransformer` takes a list of documents and returns a transformed list. For example, the transformer below adds the content type and ingestion timestamp:

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;

class SourceMetadataTransformer implements DocumentTransformer {

    @Override
    public List<Document> apply(List<Document> documents) {
        return documents.stream()
                .filter(document -> document.getText() != null)
                .map(document -> {
                    String normalized = document.getText()
                            .replaceAll("\\s+", " ")
                            .trim();

                    if (normalized.isBlank()) {
                        return null;
                    }

                    Map<String, Object> metadata =
                            new java.util.HashMap<>(document.getMetadata());
                    metadata.put("ingestedAt", Instant.now().toString());
                    metadata.put("contentType", "knowledge-text");

                    return new Document(normalized, metadata);
                })
                .filter(java.util.Objects::nonNull)
                .toList();
    }
}
```

This example illustrates how to enrich documents; normalization rules must be tailored to the content type. Do not replace every whitespace sequence with a single space if the text contains code, tables, or formats where whitespace is significant. You can separate dedicated transformers for Markdown, code, logs, or tables to preserve the appropriate structure.

A transformer can perform the following tasks:

- Normalize Unicode, encoding, and whitespace according to the source's policy.
- Remove empty documents or content outside the indexing scope.
- Add `sourceId`, `sourceUri`, `tenantId`, `documentVersion`, and `contentHash`.
- Standardize dates, units of measurement, and representations of structured fields.
- Remove duplicate data or flag records that need review.
- Split content into chunks and copy necessary metadata down to each chunk.

Keep the original copy or the ability to reload from the source so you can reprocess when changing parsers, transformers, or embedding models.

## 6. Transform: Splitting Documents into Chunks

A document may contain multiple topics. Before generating embeddings, it usually needs to be split into segments that are focused enough while still preserving context. Spring AI provides `TokenTextSplitter` as a transformer for splitting documents into smaller segments.

Example combining a splitter with a list of documents:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

DocumentTransformer splitter = TokenTextSplitter.builder()
        .withChunkSize(800)
        .withMinChunkSizeChars(350)
        .withMinChunkLengthToEmbed(5)
        .withMaxNumChunks(10000)
        .withKeepSeparator(true)
        .build();

List<Document> chunks = splitter.apply(documents);
```

These values are only examples. The builder API and parameter units must be verified against your Spring AI version. Do not assume `chunkSize` is always a token count if the release you are using defines it differently. For Markdown or structured documents, you can parse by headings first and only apply the splitter to overly long sections.

After splitting, verify chunk counts, lengths, metadata, and source traceability. If the splitter does not retain metadata as expected, add metadata after splitting or use a custom transformer.

## 7. Load: Writing Documents via DocumentWriter

`DocumentWriter` accepts a list of prepared documents and writes them to a destination. For embedding workloads, the common destination is `VectorStore`. The vector store receives documents, uses its configured embedding model to generate vectors, and then stores the vectors along with text and metadata according to the implementation.

You can create an adapter from `VectorStore` to `DocumentWriter` using a lambda:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.writer.DocumentWriter;

DocumentWriter writer = documents -> vectorStore.add(documents);
```

Then write the list of chunks:

```java
writer.accept(chunks);
```

The adapter keeps the pipeline dependent on the `DocumentWriter` abstraction. When you need to change destinations, you can swap the adapter for another writer without modifying the reading and transformation logic. With a `VectorStore` already configured with an `EmbeddingModel`, the writer does not need to call `EmbeddingModel.embed()` itself before writing; doing so could generate embeddings twice or cause vectors not to match the model used by the store.

### Example of a Custom Writer for Another Destination

Not every pipeline writes directly to a vector database. You might need to write a copy of normalized documents to an archive store or audit system. In that case, a custom writer can implement `DocumentWriter`:

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.writer.DocumentWriter;

class ArchiveDocumentWriter implements DocumentWriter {

    private final ArchiveRepository repository;

    ArchiveDocumentWriter(ArchiveRepository repository) {
        this.repository = repository;
    }

    @Override
    public void accept(List<Document> documents) {
        repository.saveAll(documents);
    }
}
```

`ArchiveRepository` is an application-defined component. If writing to both an archive and a vector store, you must design how to handle the case where one destination succeeds and the other fails; do not assume two independent operations form an atomic transaction.

## 8. Connecting the Three Steps into a Complete Pipeline

A simple pipeline can execute sequentially: read, enrich metadata, split into chunks, and write. The steps are passed into a service via its constructor so that the reader, transformers, or writer can be swapped depending on the data source and environment.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.writer.DocumentWriter;
import org.springframework.stereotype.Service;

@Service
class IngestionPipeline {

    private final DocumentReader reader;
    private final List<DocumentTransformer> transformers;
    private final DocumentWriter writer;

    IngestionPipeline(
            DocumentReader reader,
            List<DocumentTransformer> transformers,
            DocumentWriter writer) {
        this.reader = reader;
        this.transformers = transformers;
        this.writer = writer;
    }

    void run() {
        List<Document> documents = reader.get();

        for (DocumentTransformer transformer : transformers) {
            documents = transformer.apply(documents);
        }

        if (!documents.isEmpty()) {
            writer.accept(documents);
        }
    }
}
```

This structure illustrates a pipeline with a pre-selected reader and writer. In a real Spring application, do not inject a single `DocumentReader` or `DocumentWriter` bean if there are multiple sources/destinations without specifying a qualifier. You can create separate configurations per pipeline, name beans by domain, or pass the reader/writer into the run method.

Transformer order matters. Typically:

1. Clean and normalize content.
2. Remove empty or out-of-scope documents.
3. Enrich with source and version metadata.
4. Split into chunks.
5. Validate chunks and metadata before writing.

Do not split into chunks before removing repeated headers/footers if those elements would produce noisy chunks. Also do not strip source metadata after chunking because the writer needs metadata for storage and retrieval.

## 9. Configuring the Pipeline with Spring Beans

You can register the reader, transformers, and writer as beans so Spring manages their lifecycle and injects dependencies. Example configuration for a simple text pipeline:

```java
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.reader.TextReader;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.writer.DocumentWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.ClassPathResource;

@Configuration
class KnowledgeIngestionConfiguration {

    @Bean
    DocumentReader knowledgeReader() {
        return new TextReader(
                new ClassPathResource("knowledge/guide.md"));
    }

    @Bean
    DocumentTransformer knowledgeSplitter() {
        return TokenTextSplitter.builder()
                .withChunkSize(800)
                .build();
    }

    @Bean
    DocumentWriter knowledgeWriter(VectorStore vectorStore) {
        return vectorStore::add;
    }
}
```

This example assumes there is only one bean for each abstraction. If the application has multiple readers, splitters, or writers, use `@Qualifier` to bind the right bean to the pipeline. The APIs of `TextReader` and `TokenTextSplitter` should be verified against your chosen Spring AI release.

In a real project, you can separate `DocumentTransformer` beans for each stage, or wrap transformers inside an orchestrator so that processing order is explicit. Avoid registering multiple transformers of the same type and relying on unguaranteed component scan ordering.

## 10. Handling Batches and Large Documents

The common `DocumentReader` contract returns `List<Document>`. This is convenient for small files and sources that fit comfortably in memory. For large repositories, reading all documents before transforming can consume excessive RAM and make recovery difficult if a step fails.

For large sources, break the work into batches:

1. The reader fetches a page or group of records from the source.
2. Transformers normalize and split chunks within that batch.
3. The writer writes the batch to the vector store.
4. The pipeline saves a checkpoint for the processed source or batch.
5. Proceed to the next batch.

An example of page-based orchestration using a reader factory or source service:

```java
for (int page = 0; ; page++) {
    List<Document> batch = sourceReader.readPage(page, 200);
    if (batch.isEmpty()) {
        break;
    }

    List<Document> transformed = normalize.apply(batch);
    List<Document> chunks = splitter.apply(transformed);
    writer.accept(chunks);

    checkpointStore.markCompleted(page);
}
```

`sourceReader`, `normalize`, `splitter`, `writer`, and `checkpointStore` are illustrative application-defined components. The snippet demonstrates batching and checkpointing; it is not a built-in pagination API of `DocumentReader`.

Batch size must balance memory, throughput, embedding provider request limits, and retryability. Overly large batches risk timeouts or high memory consumption; overly small batches increase overhead and the number of writer calls.

## 11. Idempotency, Retries, and Error Handling

In production environments, ingestion can be interrupted by network errors, provider timeouts, database unavailability, or corrupted source files. The pipeline must be designed to be re-runnable without creating duplicate data or losing valid versions.

Key principles:

- **Stable identifiers:** derive chunk IDs from `sourceId`, document version, and chunk identity; avoid generating new random IDs on each retry if you want to overwrite the same record.
- **Checkpointing:** record which batch or source has been processed so execution can resume from the right position.
- **Bounded retries:** only retry transient errors such as timeouts or rate limits; use backoff and jitter, and avoid infinite retries.
- **Dead-letter/quarantine:** route unparseable files or invalid documents to an inspection area rather than halting the entire batch.
- **Error classification:** separate source errors, transform errors, embedding provider errors, and storage errors to know which step needs to be re-run.
- **Metrics tracking:** monitor the number of files read, documents produced, chunks created, chunks dropped, vectors written successfully, and errors.

Writing vectors may involve calling an external embedding provider and then writing to a database. These two operations do not necessarily share a single transaction. If embedding succeeds but the database write fails, a retry may generate embeddings again. Accept this possibility, use appropriate batch sizes, and enforce idempotency at the storage layer.

When updating documents, old chunks must also be handled. You can write a new index generation, verify the results, switch queries to the new generation, and then delete the old generation. If you only add new chunks without deleting or invalidating old ones, search may return stale content alongside current content.

## 12. Preserving Metadata and Access Control

Metadata must be preserved from the reader through every transformer to the writer. When creating new chunks, each chunk should retain `sourceId`, `tenantId`, `documentVersion`, and corresponding location info. If a transformer creates a new `Document` and forgets to copy existing metadata, query filters may stop working.

Examples of fields that should be managed consistently:

| Field | Purpose |
|---|---|
| `sourceId` | Groups chunks belonging to the same source document |
| `sourceUri` | Opens the original source document |
| `documentVersion` | Distinguishes between document versions |
| `chunkIndex` | Locates the chunk within the document |
| `tenantId` | Isolates data between tenants |
| `visibility` or `accessScope` | Enforces access control policies |
| `contentHash` | Detects content changes |
| `ingestionRunId` | Tracks a single pipeline execution |

Do not rely solely on client-submitted metadata to make access control decisions. The application must authenticate the source and set tenant/visibility from a trusted context. Before returning search results, apply appropriate filters and access checks.

## 13. Monitoring and Operating the Pipeline

The pipeline needs clear states so operators know which step a document is in. You can track states such as `RECEIVED`, `EXTRACTED`, `TRANSFORMED`, `INDEXED`, `FAILED`, and `RETRY_PENDING` at the application's orchestration layer.

Useful operational metrics:

- Number of sources/documents received and processed successfully.
- Rate of files failing extraction or producing empty documents.
- Input document count, output chunk count, and chunk length distribution.
- Average latency at reader, transformer, embedding, and writer stages.
- Timeout, rate limit, retry, and dead-letter rates.
- Number of vectors added, updated, or deleted.
- Embedding cost, vector storage size, and ingestion latency.

Attach `ingestionRunId` or a trace ID to logs to correlate steps of the same ingestion run. Avoid logging full document contents if documents may contain sensitive data; logging technical metadata and identifiers sufficient for investigation is generally safer.

## 14. Unit Testing and Integration Testing

Do not verify a pipeline merely by seeing a few vectors in the database. Each stage and its failure recovery behavior must be verified.

**Testing the reader:** with sample files, verify document count, extracted text, encoding, and source metadata. Include cases for empty files, invalid formats, or missing read permissions.

**Testing transformers:** verify that content is normalized properly, metadata is preserved, empty documents are dropped, and chunks stay within configured bounds. Test against real-world headings, tables, code blocks, and languages.

**Testing the writer:** use a test double or test vector store to verify that the document list is sent exactly once, errors propagate properly, and retries do not create unintended duplicate records.

**End-to-end testing:** read a sample source, transform, write to a test vector store or test PGvector instance, then query with a corresponding question and verify that results include the expected content and source metadata.

Example of testing transformer order with a simple test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.DocumentReader;
import org.springframework.ai.transformer.DocumentTransformer;
import org.springframework.ai.writer.DocumentWriter;

List<String> calls = new ArrayList<>();

DocumentReader reader = () -> {
    calls.add("read");
    return List.of(new Document("Sample content"));
};

DocumentTransformer first = documents -> {
    calls.add("transform");
    return documents;
};

DocumentWriter writer = documents -> calls.add("write");

List<Document> documents = reader.get();
documents = first.apply(documents);
writer.accept(documents);

assertEquals(List.of("read", "transform", "write"), calls);
```

This snippet illustrates the contracts and call order; real tests should use the project's testing framework and assert on output data, not just step-name strings.

## 15. Common Pitfalls When Combining ETL Components

- **Reading a file without checking content:** the reader returns empty documents or misses pages while the pipeline marks the run as successful.
- **Transformers dropping metadata:** chunks lose `sourceId`, tenant, or source location.
- **Wrong chunking order:** chunking before removing headers/footers or normalizing causes the index to fill with noisy content.
- **Double embedding:** the application calls `EmbeddingModel` directly and then writes to a `VectorStore` that generates embeddings on its own.
- **Writing all data in a single batch:** easily exceeds memory or provider request limits.
- **No checkpointing:** a failure near the end of the pipeline forces re-reading and re-processing the entire source.
- **Non-idempotent retries:** the same document produces multiple duplicate chunk sets across retries.
- **Not handling old chunks:** updating a document without deleting or invalidating previous version vectors.
- **Assuming multiple writers share a transaction:** the archive write succeeds while the vector store fails, or vice versa.
- **Missing access control checks:** vector search returns semantically matching content from the wrong tenant or beyond user permissions.

## 16. Recommended Implementation Workflow

1. Identify data sources, formats, update frequency, and access permissions.
2. Choose or write a `DocumentReader` to produce documents with source metadata.
3. Build `DocumentTransformer` steps in order: normalization, filtering, metadata enrichment, chunking, and validation.
4. Choose a `DocumentWriter`; for semantic search, an adapter typically writes to a `VectorStore` backed by an `EmbeddingModel`.
5. Run the pipeline on a small dataset and verify text, metadata, chunk count, and query results.
6. Add batching, checkpointing, retries, idempotency, and dead-letter handling.
7. Monitor ingestion metrics, embedding costs, latency, and error rates.
8. Design controlled document update/deletion and re-indexing procedures.

Connecting `DocumentReader`, `DocumentTransformer`, and `DocumentWriter` establishes a clear ETL flow for Spring AI applications. The reader turns sources into `Document` instances, transformers normalize and chunk them, and the writer sends the results to `VectorStore` for embedding and storage. When the pipeline preserves metadata, uses batching/checkpointing, handles errors, and guarantees idempotency, the system can ingest documents reliably, trace results accurately to their sources, and update the vector store in a controlled manner.
