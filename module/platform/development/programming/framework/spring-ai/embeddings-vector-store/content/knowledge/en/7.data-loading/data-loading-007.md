# Building a Custom DocumentReader for Databases or Business Sources

In Spring AI, DocumentReader is the bridge between source data and the ETL pipeline used for semantic search. When data lives in a business database, CRM system, order management platform, internal wiki, or custom API, an application can build its own DocumentReader to turn source records into Document objects with appropriate content, IDs, and metadata.

A well-designed reader maintains a clear boundary between reading data and processing data for RAG. It is responsible for fetching the right records, mapping content and metadata, preserving stable identifiers, and handling pagination and source errors. Chunking, embedding generation, and vector writes belong to downstream components in the ETL pipeline.

After this lesson, you will be able to:

- Explain the DocumentReader contract in Spring AI's ETL architecture.
- Design a reader for JDBC or business APIs.
- Map records into Documents with traceable IDs and metadata.
- Read data via pagination or cursors to avoid loading an entire source into memory.
- Design initial ingestion and incremental synchronization, including updates and deletes.
- Handle errors, checkpoints, retries, authorization, and reader testing.

## 1. DocumentReader in the ETL Pipeline

Spring AI defines three core roles in ETL:

- **DocumentReader** fetches data from a source and returns a list of Documents.
- **DocumentTransformer** transforms a list of Documents, typically to clean or split into chunks.
- **DocumentWriter** writes the final output, for example into a VectorStore.

In the current Spring AI API, DocumentReader extends `Supplier<List<Document>>` and provides a default `read()` method that invokes `get()`. DocumentTransformer extends `Function<List<Document>, List<Document>>`; DocumentWriter extends `Consumer<List<Document>>`. This design allows stages to compose functionally.

~~~mermaid
flowchart LR
    A[Database or business API] --> B[DocumentReader]
    B --> C[List<Document>]
    C --> D[DocumentTransformer]
    D --> E[Chunks and metadata]
    E --> F[DocumentWriter]
    F --> G[VectorStore]
~~~

Basic ETL flow example:

~~~java
List<Document> documents = documentReader.read();
List<Document> chunks = documentTransformer.transform(documents);
documentWriter.write(chunks);
~~~

If the writer is a VectorStore, the application can write the transformed Documents directly. The reader does not need to know whether vectors are stored in pgvector, Qdrant, or another backend. Likewise, the reader does not need to invoke EmbeddingModel itself if VectorStore is configured to generate embeddings on write.

### Important Contract Limitation

DocumentReader returns `List<Document>`. This is a contract for fetching a batch of Documents, not an asynchronous streaming cursor. If the source is small or bounded, the reader can return the full list. For large sources, read page by page or batch by batch and invoke the reader repeatedly within a controlled job, or use a dedicated batch abstraction at the ingestion layer.

A paginated reader holding mutable cursor state should be instantiated per ingestion run and never shared across concurrent jobs. If you prefer a stateless, more testable reader, separate out a page-query layer that takes an explicit cursor, then wrap it with an adapter creating a DocumentReader per page.

## 2. Defining the Boundary Between Source Data and Document

Before writing code, decide whether one source record becomes one or multiple Documents. Do not assume one database row always equals one embedded passage.

For example, an internal articles table might have these columns:

| Source Column | Role in Document |
|---|---|
| `id` | Stable identifier component |
| `title` | Can be prepended to content for context |
| `body` | Primary content to embed |
| `tenant_id` | Metadata for partitioning and filtering |
| `category` | Classification metadata |
| `updated_at` | Traceability and incremental sync metadata |
| `status` | Data selection filter or status metadata |

You can combine `title` and `body` into text while keeping `tenant_id`, `category`, `updated_at`, and `source` in metadata. Do not dump every column into embedding text: fields used for filtering, authorization, or traceability generally belong in metadata.

### Deciding the Document Unit

- **One record to one Document:** fits when each record has short, self-contained content.
- **One record to multiple Documents:** fits when an article has multiple sections, a case file has multiple parts, or a record holds several independent passages.
- **Multiple records to one Document:** only appropriate when business logic defines them as one content unit, such as a conversation thread or an aggregated group of events.

Preserve enough source metadata to trace retrieval results back to the original record. Commonly needed fields include `source_type`, `source_id`, `tenant_id`, `version`, `updated_at`, and an internal URL if users are authorized to open the source.

## 3. Building a DocumentReader for JDBC

For relational databases, `JdbcTemplate` is a straightforward way to execute queries and map results. The reader below illustrates keyset pagination by ascending key. The example uses PostgreSQL `LIMIT` syntax; for SQL Server, Oracle, or other engines, substitute the corresponding pagination syntax.

~~~java
import java.sql.Timestamp;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;
import java.util.stream.Stream;

import org.springframework.ai.document.Document;
import org.springframework.ai.document.DocumentReader;
import org.springframework.jdbc.core.JdbcTemplate;

public final class JdbcArticleDocumentReader implements DocumentReader {

    private static final String PAGE_SQL = """
        SELECT id, title, body, tenant_id, updated_at
        FROM knowledge_article
        WHERE id > ?
          AND id <= ?
          AND (
              COALESCE(BTRIM(title), '') <> ''
              OR COALESCE(BTRIM(body), '') <> ''
          )
        ORDER BY id
        LIMIT ?
        """;

    private final JdbcTemplate jdbcTemplate;
    private final int pageSize;
    private final long upperBoundId;
    private long lastId;

    public JdbcArticleDocumentReader(
            JdbcTemplate jdbcTemplate,
            int pageSize,
            long startAfterId,
            long upperBoundId) {
        if (pageSize <= 0) {
            throw new IllegalArgumentException("pageSize must be positive");
        }
        this.jdbcTemplate = jdbcTemplate;
        this.pageSize = pageSize;
        if (startAfterId < 0 || upperBoundId < startAfterId) {
            throw new IllegalArgumentException("Invalid ingestion cursor");
        }
        this.upperBoundId = upperBoundId;
        this.lastId = startAfterId;
    }

    @Override
    public List<Document> get() {
        List<ArticleRow> rows = jdbcTemplate.query(
            PAGE_SQL,
            (rs, rowNum) -> {
                Timestamp timestamp = rs.getTimestamp("updated_at");
                Instant updatedAt = timestamp == null ? null : timestamp.toInstant();
                return new ArticleRow(
                    rs.getLong("id"),
                    rs.getString("title"),
                    rs.getString("body"),
                    rs.getString("tenant_id"),
                    updatedAt
                );
            },
            lastId,
            upperBoundId,
            pageSize
        );

        if (rows.isEmpty()) {
            return List.of();
        }

        lastId = rows.get(rows.size() - 1).id();
        return rows.stream().map(this::toDocument).toList();
    }

    public long lastReadId() {
        return lastId;
    }

    private Document toDocument(ArticleRow row) {
        String content = Stream.of(row.title(), row.body())
            .filter(value -> value != null && !value.isBlank())
            .map(String::trim)
            .collect(Collectors.joining("\n\n"));

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("source_type", "knowledge_article");
        metadata.put("source_id", row.id());
        if (row.tenantId() != null) {
            metadata.put("tenant_id", row.tenantId());
        }
        if (row.updatedAt() != null) {
            metadata.put("updated_at", row.updatedAt().toString());
        }

        String documentId = "knowledge-article:" + row.id();
        return new Document(documentId, content, metadata);
    }

    private record ArticleRow(
        long id,
        String title,
        String body,
        String tenantId,
        Instant updatedAt
    ) {
    }
}
~~~

This reader accepts a starting cursor and an `upperBoundId` managed by the ingestion job. When starting a new ingestion run, the job reads `MAX(id)` as the upper bound and saves that watermark alongside the checkpoint. Each `get()` fetches at most `pageSize` rows with `id` greater than the cursor and up to the upper bound. Upon restart, the job reuses the saved upper bound and committed cursor to resume. Documents receive stable IDs derived from the source record ID, and metadata captures source type, source ID, tenant, and update timestamp.

The example assumes the table has an ascending `id` key, the selected columns exist, and the source uses PostgreSQL. In production systems, adjust table/column names, status filters, read permissions, and timestamp types to your actual schema. If `id` is a UUID or non-monotonic, use an appropriate cursor such as `(updated_at, id)` or a sequential key in a change log.

### Why Are Stable IDs Needed?

Stable IDs allow recognizing the same source content across repeated ingestion runs. If every Document creation generates a random ID, stale data may fail to update or delete properly, leaving duplicates in VectorStore.

If one source record splits into multiple chunks, define a deterministic chunk ID scheme, such as `source_id + version + chunk_index` or a hash of normalized content. When content changes and the chunk count changes, the pipeline must delete or replace old chunks per the backend's capabilities. Do not assume all VectorStore implementations share identical upsert/delete semantics.

## 4. Orchestrating the Reader in Batches

Because the reader above holds an internal cursor, each instance represents one ingestion run. The job reads until it receives an empty list, then stops:

~~~java
while (true) {
    List<Document> page = reader.read();
    if (page.isEmpty()) {
        break;
    }

    List<Document> chunks = documentTransformer.transform(page);
    documentWriter.write(chunks);

    // Save checkpoint only after writer completes successfully.
    checkpointStore.save(reader.lastReadId());
}
~~~

This snippet shows processing order; `checkpointStore` is an application component, not a Spring AI API. The job retrieves `startAfterId` and `upperBoundId` from the checkpoint when instantiating the reader. The reader advances its in-memory cursor as soon as it reads a page, while the durable checkpoint only advances after the writer finishes. If the writer fails, the job must retry the held batch or stop and recreate the reader from the committed checkpoint; never call `get()` again and skip the failed batch. If the writer partially writes before failing, stable Document IDs and proper upsert operations let the batch be safely replayed.

### Separating Page Size and Chunk Size

Page size determines how many records are read from the database or API in one call. Chunk size determines the content length of each Document after splitting. These two parameters serve distinct purposes:

- Page size affects load on the source, memory usage, and database round-trips.
- Chunk size affects vector count, retrieval quality, token limits, and embedding cost.

A page of 200 records can produce hundreds or thousands of chunks depending on content length. Therefore, monitor both records read and chunks generated.

## 5. Building a Reader for APIs or Business Sources

Business sources often do not expose data in SQL form. An API may return a list of records alongside a continuation token, page number, or next-page link. The reader needs to convert each DTO into a Document and maintain the cursor to keep reading.

Mapping workflow:

1. Call the API using a client configured with endpoint and authentication.
2. Check status code, response schema, and continuation token.
3. Select fields for content, such as `title`, `summary`, and `description`.
4. Convert filter fields into metadata with consistent data types.
5. Create Documents with stable source IDs.
6. Save the next cursor after the batch has been processed successfully.

Example DTO for a support ticket management system:

~~~java
public record SupportCase(
    String id,
    String subject,
    String description,
    String tenantId,
    String status,
    Instant updatedAt
) {
}
~~~

A mapper can convert the DTO into a Document:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public final class SupportCaseDocumentMapper {

    public Document toDocument(SupportCase item) {
        String content = item.subject() + "\n\n" + item.description();

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("source_type", "support_case");
        metadata.put("source_id", item.id());
        metadata.put("tenant_id", item.tenantId());
        metadata.put("status", item.status());
        metadata.put("updated_at", item.updatedAt().toString());

        return new Document(
            "support-case:" + item.id(),
            content,
            metadata
        );
    }
}
~~~

This example assumes required fields on the DTO. If `subject`, `description`, `tenantId`, or `updatedAt` may be null, the mapper must validate and normalize them before constructing a Document. Do not insert null values into metadata if the Document implementation or backend rejects them; omit optional fields or use a defined business status.

### API Cursors

If the API returns a continuation token, the reader must retain the next-page token. The token is typically an opaque server-issued value; do not synthesize or interpret it. When a page is successfully written to VectorStore, persist the corresponding continuation token as the checkpoint.

If an API only supports page numbers, verify whether data can mutate during pagination. When new records are inserted or old ones deleted, offset pagination can skip or duplicate records. Cursor pagination over a stable key is usually better suited for large-scale data synchronization.

## 6. Initial Ingestion and Incremental Synchronization

Reading the entire source is the initialization step. Long-running systems must detect new records, updated records, and deleted records.

### 6.1. Initial Ingestion

An initial load typically involves:

1. Capturing an appropriate data boundary or snapshot.
2. Reading by page/cursor.
3. Mapping records to Documents.
4. Cleaning and chunking.
5. Writing vectors with metadata.
6. Saving checkpoints and count statistics.
7. Reconciling source record counts against processed Document/chunk counts.

In the JDBC example, `upperBoundId` bounds IDs inserted after the reader initializes. It does not create a full transactional snapshot: existing records can still be modified or deleted while the job runs. If strict snapshot consistency is required, select a snapshot strategy supported by your database or source while weighing the cost of long-lived transactions.

### 6.2. Incremental Sync Using updated_at

For sources with a reliable `updated_at` column, jobs can read records modified after a saved watermark. If multiple records share the same timestamp, use a composite cursor of timestamp and ID so nothing is skipped:

~~~sql
SELECT id, title, body, tenant_id, updated_at
FROM knowledge_article
WHERE (updated_at, id) > (?, ?)
ORDER BY updated_at, id
LIMIT ?;
~~~

The tuple comparison syntax in this example fits PostgreSQL. Other database engines may require an equivalent predicate:

~~~sql
WHERE updated_at > ?
   OR (updated_at = ? AND id > ?)
~~~

The watermark should advance only after the entire batch is written successfully. Apply a safe lag window if the source has commit latency or timestamps do not accurately reflect when rows become visible.

### 6.3. Change Data Capture and Outbox

For systems requiring near-real-time sync or delete tracking, relying solely on `updated_at` may not suffice. You can use:

- Change Data Capture (CDC) from transaction logs.
- A change log table recording inserts, updates, and deletes.
- A transactional outbox emitting change events within the business transaction.
- API webhooks or event streams with offsets/checkpoints.

Upon receiving a delete event, the pipeline must delete vectors/chunks associated with that source ID or mark them non-retrievable. Do not simply ignore records deleted at the source, because stale vectors would continue appearing in search results.

## 7. Metadata, Authorization, and Sensitive Content

The reader is the boundary introducing business data into the search system. Read only necessary fields and clearly define which fields enter embedding content versus which stay strictly in metadata.

Key principles:

- Filter data by tenant and service account permissions at the source whenever possible.
- Attach `tenant_id`, `source_id`, and access scope to metadata using a consistent schema.
- Never include passwords, tokens, secrets, or credentials inside Documents.
- Minimize personal data in embedding text and metadata.
- Normalize HTML, duplicate content, and control characters before building Documents.
- Retain source and version info for traceability, updates, and deletions.
- Enforce server-side access filters on every VectorStore query.

Metadata filters are part of access control, yet should not be the sole defense if a backend or query path might bypass filters. Test tenant isolation and authorization at the application layer.

If a reader fetches data from user-supplied URLs or endpoints, enforce host allowlists, protocols, internal DNS/IP checks, redirects, and response size limits to prevent SSRF or out-of-scope fetches. For readers using Spring Resource, never construct a resource directly from an arbitrary user URL without security validation.

## 8. Error Handling and Ensuring Re-runnability

Errors can happen at the data source, mapping, transformer, or writer stage. Categorize failures by stage so jobs can resume from the right point:

| Stage | Example Errors | Remediation |
|---|---|---|
| Source read | Timeout, connection drop, API 429 | Bounded retry, backoff, and retain cursor |
| Mapping | Missing ID, malformed data | Log failed record and route to quarantine |
| Clean/chunk | Empty or oversized content | Apply normalization rules and size limits |
| Embedding | Rate limit, input exceeds tokens | Appropriate retry or split input smaller |
| Write VectorStore | Connection error, schema error | Idempotent retry and do not advance checkpoint early |
| Synchronization | Missed deletes or updates | Use change log/CDC and periodic reconciliation |

### Idempotency

A job may need to restart after a timeout or mid-run failure. To avoid duplicating data:

- Use stable Document IDs.
- Attach version or content hash to detect changes.
- Clarify whether writer behavior is insert, upsert, or overwrite for your backend.
- Implement a strategy to delete stale chunks when source content changes.
- Persist checkpoints only after a batch writes successfully.
- Support periodic reconciliation between the source and VectorStore.

If a batch partially writes and fails, replaying the batch can create duplicates if IDs are unstable or the backend does not upsert. Check your VectorStore's semantics and design replacement/deletion accordingly.

## 9. Testing DocumentReader

Readers must be tested for both mapping logic and paginated reading behavior. Important test cases include:

### Unit Tests for the Mapper

- Content combines `title` and `body` in the expected order.
- Metadata includes source ID, tenant, and update timestamp.
- Null or blank values are handled per specification.
- Document ID remains deterministic across repeated mappings of the same record.
- Sensitive fields never leak into content or metadata.

### Integration Tests for the Data Source

- Reads first page, middle pages, and final page accurately.
- No records dropped at page-size boundaries.
- Cursor advances monotonically without duplicate reads on a stable source.
- Empty source returns an empty list.
- Invalid records are recorded appropriately.
- Query parameters are bound rather than concatenating input into SQL.
- Service account permissions allow reading only required tables/columns.

### Synchronization Tests

- New records are added to the index.
- Updated records replace stale content/chunks.
- Deleted records no longer appear in retrieval.
- Re-running a job after failure produces no duplicates.
- Checkpoints advance only after successful writes.
- Two concurrent jobs do not share a mutable cursor.

## 10. Operations and Performance Optimization

Monitor the pipeline per batch instead of logging only a single summary line. Useful metrics:

- Rows read from the source.
- Documents created and records dropped.
- Chunks produced by the transformer.
- Vectors written successfully.
- Current cursor/watermark and timestamp of the last batch.
- Latency for reading, mapping, embedding, and writing.
- Retry counts, per-stage failures, and quarantined record counts.
- Embedding cost and incremental index storage growth.

Page size should balance database round-trips against memory usage. Too-small batches cause excessive round-trips; too-large batches increase memory footprint, transaction duration, and embedding request size. Measure with production-like data.

For large sources, prefer keyset pagination over a stable key instead of large `OFFSET` queries. `OFFSET` degrades when skipping many rows and drifts when data mutates. For APIs, use server-provided continuation tokens when available.

Do not hold a read transaction open across a long-running job unless strict snapshot consistency is required. Read each batch in a short transaction, write vectors, then save the checkpoint. When high consistency is necessary, pick an explicit snapshot or CDC strategy instead of inadvertently holding long transactions.

## 11. Combining the Reader with the Spring AI Pipeline

Once the reader returns Documents, pass the list through a transformer and then a writer. In Spring AI, TokenTextSplitter is a DocumentTransformer and VectorStore can act as a DocumentWriter:

~~~java
List<Document> page = reader.read();

if (!page.isEmpty()) {
    List<Document> chunks = tokenTextSplitter.apply(page);
    vectorStore.write(chunks);
}
~~~

For large sources, place this block inside a pagination loop and save the checkpoint after the writer finishes. For small datasets, you can compose them directly:

~~~java
vectorStore.write(tokenTextSplitter.apply(documentReader.read()));
~~~

The reader does not need to know how chunking works or which embedding model is used. The transformer does not need to know whether data came from JDBC or an API. The writer does not need to know the source table schema. These boundaries let you swap data sources, chunking strategies, or VectorStore backends without rewriting the entire pipeline.

## Key Takeaways

- Spring AI's DocumentReader extends `Supplier<List<Document>>`; `read()` delegates to `get()`.
- DocumentReader turns source data into Documents; transformers split or transform content; writers persist results to VectorStore.
- For large databases or APIs, use pagination/cursors and batch processing instead of loading everything into memory.
- Documents need stable IDs, curated content, and traceable metadata.
- Initial ingestion, incremental sync, and delete handling each require dedicated strategies.
- Advance checkpoints only after a batch writes successfully; design writers and IDs for safe replays.
- Readers must enforce tenant boundaries, sensitive data exclusions, access controls, and URL validation.
- Testing should cover mapping, pagination, updates, deletes, errors, and idempotency.
- Track record counts, chunk counts, latency, retries, checkpoints, and costs to operate the pipeline reliably.

## References

- [Spring AI Reference – ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): contracts for DocumentReader, DocumentTransformer, DocumentWriter, and combining readers, splitters, and VectorStore.
- [Spring AI API – Document](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/document/Document.html): Document ID, content, and metadata. Check Javadoc matching your project's Spring AI version.
