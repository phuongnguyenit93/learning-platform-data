# Designing Metadata for Source, Page, Section, Language, and Version

In a RAG system, a retrieved vector is only useful when the application knows where it came from, which part of the document it belongs to, what language it is written in, and which content version it represents. Metadata provides that information for each `Document` or chunk. Using metadata, the application can narrow search scope, avoid mixing outdated versions, build citations pointing to the source page/section, and support controlled data updates or deletions.

Spring AI represents a unit of content with `Document`, consisting of an ID, text or media, and a metadata map. Spring AI does not enforce a single metadata schema for every application. The development team needs to design a key set consistent with the data sources, vector store, and retrieval needs. For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, fields for source, page, section, language, and version form the foundation for managing documents after chunking and indexing.

## 1. What Problem Does Metadata Solve?

Embeddings represent content as vectors. The vector store finds vectors close to the query under the configured metric. However, similarity scores do not tell you which policy edition the user should read, which page the paragraph is on, whether the document belongs to the current tenant, or whether the source has been superseded.

Metadata adds structured context to each record. A chunk might contain text about leave eligibility along with attributes such as:

```json
{
  "source_id": "HR-LEAVE-2026",
  "source_name": "Leave-policy.pdf",
  "page_number": 8,
  "end_page_number": 8,
  "section_id": "leave.annual.eligibility",
  "section_path": "Leave > Annual Leave > Eligibility",
  "language": "vi",
  "document_version": "2026.03",
  "version_number": 3,
  "is_current": true
}
```

This is an example schema defined by the application. The keys `source_id`, `section_id`, `language`, `document_version`, `version_number`, and `is_current` are custom metadata. For PDFs, Spring AI `PagePdfDocumentReader` uses the page keys `page_number`, `end_page_number`, and `file_name`; other readers may add their own metadata. Preserve useful metadata provided by the reader first before adding business metadata.

Metadata is typically used for five purposes:

1. **Source traceability:** identify the original file, URL, or record for a chunk.
2. **Content localization:** locate the page, heading, section, or position within the document.
3. **Scope filtering:** restrict results by tenant, language, document type, status, or version.
4. **Lifecycle management:** update, replace, and delete chunks belonging to a document or version.
5. **Evidence display:** generate citations showing document name, page, and section for users to verify.

## 2. Distinguishing Content, Metadata, and ID

These three parts serve distinct roles:

| Component | What It Holds | Example | Used For |
|---|---|---|---|
| `Document.text` | Natural language content of the chunk | “Employees are entitled to annual leave…” | Generating embeddings, searching, and LLM context |
| `Document.metadata` | Structured attributes about source and chunk | `language=vi`, `page_number=8`, `document_version=2026.03` | Filtering, data management, traceability, and display |
| `Document.id` | Unique identifier of a record in the vector store | `HR-LEAVE-2026:v2026.03:chunk-0008` | Upsert, deletion, reconciliation, and duplicate prevention |

Do not stuff all metadata into `text` solely for filtering. The vector store should store structured metadata for conditional queries; text content should focus on information that needs semantic representation. If you want part of the metadata included in embeddings, configure it intentionally and evaluate the impact on token count and search quality.

`Document.id` is not `source_id`. A single source document may be split into hundreds of chunks, each with its own ID but sharing the same `source_id`. A document published across multiple versions still shares the same logical source identifier, while each version has its own set of chunks.

## 3. Designing a Consistent Metadata Key Set

Establish key naming conventions before writing the ingestion pipeline. Use lowercase `snake_case` key names, keep data types consistent, and avoid multiple different names for the same concept.

### 3.1. Source Document Metadata

| Suggested Key | Data Type | Meaning |
|---|---|---|
| `source_id` | String | Stable ID of the logical document in the source system |
| `source_name` | String | Display name of the document |
| `source_uri` | String | URI or reference key for the application to locate the source |
| `source_type` | String | Source type such as `pdf`, `html`, `docx`, `markdown`, `database` |
| `source_checksum` | String | Hash of the source content at ingestion time |
| `source_owner` | String | Owning team or system of the source, if needed |

`source_id` should remain stable across file renames or storage location changes. Do not use a file name as a unique identifier because two directories can contain files with the same name and file names can change. `source_uri` should be a canonical path or application-managed reference key; avoid storing expiring signed URLs, access tokens, or credentials.

Some readers have their own keys—for instance, `TextReader` adds `source` and `charset`, while PDF readers include `file_name`. Keep useful original metadata and map it to the application's standard schema when needed; avoid overwriting the same key with different meanings across different reader types.

Hashing helps detect whether a source changed. You can compute SHA-256 over raw file bytes to identify a source version, or hash normalized content to detect text changes. Document how the hash is computed because those two checksums do not mean the same thing.

### 3.2. Page and Location Metadata

| Suggested Key | Data Type | Meaning |
|---|---|---|
| `page_number` | Integer | Starting page of the chunk |
| `end_page_number` | Integer | Ending page of the chunk |
| `printed_page_label` | String | Page number printed on the document, if different from the physical page number |
| `section_id` | String | Stable ID of the section or heading |
| `section_title` | String | Current section title |
| `section_path` | String | Hierarchical path from chapter to section |
| `paragraph_index` | Integer | Paragraph position within a defined scope |
| `char_start` / `char_end` | Integer | Character offsets within normalized content, if accurately maintainable |

Spring AI `PagePdfDocumentReader` can produce one `Document` per page or per multiple pages depending on `pagesPerDocument`. The reader provides `page_number` and `end_page_number` to represent the document's page range. If a document's printed page number differs from the physical PDF page index, store `printed_page_label` separately; do not overwrite the reader-generated `page_number`.

For HTML or Markdown documents, the concept of a page may not exist. Do not fabricate fake `page_number` values. Instead, use `section_path`, `heading_id`, URL fragments, or offsets to locate content. Metadata without a value should be omitted rather than stored as `null` or an empty string.

Example reading a PDF page by page to preserve location info:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.reader.pdf.PagePdfDocumentReader;
import org.springframework.ai.reader.pdf.config.PdfDocumentReaderConfig;
import org.springframework.core.io.ClassPathResource;

public class PdfPageReaderExample {

    public List<Document> readPages() {
        PagePdfDocumentReader reader = new PagePdfDocumentReader(
            new ClassPathResource("knowledge/refund-policy.pdf"),
            PdfDocumentReaderConfig.builder()
                .withPagesPerDocument(1)
                .build()
        );

        return reader.read();
    }
}
```

With `pagesPerDocument(1)`, each output `Document` corresponds to a single page. When configured to group multiple pages, `page_number` and `end_page_number` represent that document's page range. After reading, you can extract metadata from `document.getMetadata()` to inherit when creating smaller chunks.

### 3.3. Language Metadata

| Suggested Key | Data Type | Meaning |
|---|---|---|
| `language` | String | Language code of the chunk per BCP 47 |
| `language_source` | String | How the language was determined, e.g., `declared`, `detected`, `inherited` |

Use standard language tags such as `vi`, `en`, `en-US`, `zh-Hans` instead of custom values like `Vietnamese`, `VN`, or `tieng_viet`. Standard conventions prevent filters and analytics from fragmenting across equivalent values.

Language should be assigned at the chunk level when a document contains multiple languages. If the entire document is in one language, the value can be inherited from source metadata. If a single chunk contains two languages, apply a clear rule: assign the primary language, split the chunk by language, or mark it `mul` per application policy. Do not assign the whole file's language to every chunk when a document has substantial bilingual sections.

### 3.4. Version and Validity Metadata

| Suggested Key | Data Type | Meaning |
|---|---|---|
| `document_version` | String | Display version label, e.g., `2026.03` or `v3.2` |
| `version_number` | Integer | Numeric version used for numeric comparisons when workflows follow an increasing order |
| `is_current` | Boolean | Whether the chunk belongs to the active version |
| `published_at` | String | Publication timestamp in ISO 8601 |
| `valid_from` / `valid_to` | Long (epoch milliseconds) | Time window when the content is effective, convenient for numeric comparisons |
| `ingested_at` | String | Timestamp when the chunk was written to the vector store |

`document_version` is a business label; do not use string comparison to infer the latest version. For example, lexicographical comparison between `v10` and `v9` may yield an unexpected order. If ordered comparison or filtering is needed, also store a numeric `version_number` or use consistently formatted timestamps.

For `valid_from` and `valid_to`, standardize on a single type across the entire index. `Long` epoch milliseconds work well for numeric range filtering. For display timestamps such as `published_at` and `ingested_at`, you can store UTC ISO 8601 strings such as `2026-11-28T08:00:00Z`; do not mix different timezones or date formats under the same key.

`is_current` lets filters select only the currently active version. If historical queries are needed, the application can omit this filter or specify a particular `document_version`. For documents effective on specific dates, distinguish publication date from effective date range: a policy published today might only take effect next month.

Do not update metadata on only a few chunks when releasing a new version. All chunks of the old and new versions must transition state consistently. For large indexes, you can build the new version's dataset, verify the chunk count, and then flip a release pointer in the source management system so queries never observe a half-old, half-new state.

### 3.5. Chunk and Access Scope Metadata

| Suggested Key | Data Type | Meaning |
|---|---|---|
| `chunk_index` | Integer | Sequence index of the chunk within the document/version |
| `chunk_count` | Integer | Total number of chunks in the document/version once ingestion completes |
| `chunking_version` | String | Version of the chunking rules |
| `chunk_checksum` | String | Hash of the normalized chunk content |
| `tenant_id` | String | Tenant owning the data in a multi-tenant system |
| `collection_id` | String | Knowledge base or logical dataset |
| `access_scope` | String | Application-defined access scope, for simple permission models |

Every chunk must retain the parent source's `source_id`, version, location, and access scope. If source metadata is lost during chunking, the application will not be able to generate citations or filter properly once vectors are stored.

`tenant_id` and access-control attributes must come from server-side authenticated data. Never trust client-supplied metadata to determine allowed search scope. For complex ACLs, store user/group/permission relationships in a dedicated authorization system and apply the corresponding filter during retrieval. Metadata filters are a result-scoping layer and do not replace authentication and authorization on their own.

## 4. Choosing Data Types for Reliable Filtering

Spring AI stores `Document` metadata as a `Map<String, Object>`. By design, prefer simple and consistent value types:

- String for IDs, source names, language tags, document types, and version labels.
- Integer or Long for page numbers, sequence indexes, version numbers, and numeric timestamps.
- Boolean for flags such as `is_current` or `is_public`.
- Decimal for numeric values needing comparisons, if properly supported by the backend.

Do not mix data types for the same key across documents. For example, `version_number` must not sometimes be the string `"3"` and other times the number `3`; `page_number` must not sometimes be an integer and other times `"page 8"`. Metadata filters using comparison operators become unpredictable when data types are inconsistent.

Some vector stores can store nested JSON metadata or lists, but portable filtering capabilities vary across adapters. If a field needs frequent filtering, prefer scalar fields. Rich descriptive data or complex ACL structures can reside in the business database while keeping only reference IDs in metadata.

Do not store `null` values in metadata. `Document.Builder` requires non-null metadata keys and values; Java's `Map.of(...)` likewise disallows null keys/values. When an attribute is absent, omit the key. If you need to distinguish “no value” from “not applicable,” use a well-defined status convention such as `language_status=unknown` instead of an empty string.

## 5. Building a Document with Source and Location Metadata

The following example creates a chunk from PDF page content. Page metadata was supplied by the reader; the application adds source identifier, section, language, version, and tenant.

```java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public class KnowledgeDocumentFactory {

    public Document createChunk(
        String chunkText,
        String chunkId,
        Map<String, Object> readerMetadata,
        String tenantId
    ) {
        if (chunkText == null || chunkText.isBlank()) {
            throw new IllegalArgumentException("chunkText cannot be blank");
        }
        if (chunkId == null || chunkId.isBlank()) {
            throw new IllegalArgumentException("chunkId cannot be blank");
        }
        if (readerMetadata == null) {
            throw new IllegalArgumentException("readerMetadata cannot be null");
        }
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId must come from an authenticated context");
        }

        Map<String, Object> metadata = new HashMap<>(readerMetadata);

        metadata.put("source_id", "HR-LEAVE-2026");
        metadata.put("source_name", "Leave-policy.pdf");
        metadata.put("source_type", "pdf");
        metadata.put("section_id", "leave.annual.eligibility");
        metadata.put("section_title", "Annual leave eligibility");
        metadata.put("section_path", "Leave > Annual Leave > Eligibility");
        metadata.put("language", "vi");
        metadata.put("document_version", "2026.03");
        metadata.put("version_number", 3);
        metadata.put("is_current", true);
        metadata.put("tenant_id", tenantId);

        return Document.builder()
            .id(chunkId)
            .text(chunkText)
            .metadata(metadata)
            .build();
    }
}
```

`readerMetadata` should come from the source `Document` produced by the reader, such as `page_number`, `end_page_number`, and `file_name` from `PagePdfDocumentReader`. The example assumes `chunkText` was split from the matching page or page range. When a chunk combines content across multiple pages, set `page_number` to the starting page and `end_page_number` to the ending page; do not assign a single page if the chunk spans multiple pages.

`chunkId` must be unique in the vector store. It can be structured as `source_id:document_version:chunking_version:chunk_index`, or use a UUID/deterministic hash. If chunking rules change, including the chunking version in the ID prevents accidentally overwriting old chunks when sequence numbers stay the same while content differs.

### Preserving Metadata During Chunking

A pipeline may start with a `Document` representing a page or full document, then split it into many smaller `Document` objects. Verify that metadata is preserved by transformers in the Spring AI version you are using. If a splitter or transformer does not retain full metadata, merge source metadata back into each chunk after splitting.

High-level flow:

```mermaid
flowchart TD
    A[DocumentReader reads source] --> B[Source Document + metadata]
    B --> C[Extract page and heading]
    C --> D[Split content into chunks]
    D --> E[Attach source, page, section, language, version]
    E --> F[Generate stable chunk ID]
    F --> G[Validate metadata schema]
    G --> H[Embed and write to VectorStore]
```

Do not take the previous chunk's metadata and copy it verbatim onto all subsequent chunks if values are positional. `source_id`, `language`, and `document_version` are usually inherited; `page_number`, `section_id`, `section_path`, `chunk_index`, `char_start`, and `char_end` must be recalculated per chunk.

## 6. Using Metadata to Filter Search

During queries, metadata filters restrict the set of vectors eligible to participate in similarity search. For example, an internal knowledge system may want to search only Vietnamese documents belonging to the current tenant and active version.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(
        String question,
        String authenticatedTenantId
    ) {
        FilterExpressionBuilder filter = new FilterExpressionBuilder();
        var scope = filter.and(
            filter.eq("tenant_id", authenticatedTenantId),
            filter.eq("language", "vi")
        );
        var currentVersion = filter.eq("is_current", true);

        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression(filter.and(scope, currentVersion).build())
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

In this example, `authenticatedTenantId` must be obtained from the server-side principal or security context. Do not accept a tenant ID directly from a query parameter to enforce data boundaries. Filters are built with `FilterExpressionBuilder`, avoiding ad-hoc string concatenation and providing structured condition expressions.

Additional conditions on source or version can be applied:

```java
var filter = new FilterExpressionBuilder();
var expression = filter.and(
    filter.eq("source_id", "HR-LEAVE-2026"),
    filter.eq("document_version", "2026.03"),
    filter.gte("page_number", 5)
).build();

SearchRequest request = SearchRequest.builder()
    .query("What are the eligibility requirements for annual leave?")
    .topK(10)
    .filterExpression(expression)
    .build();
```

Supported operators and data types can differ across vector stores. Spring AI provides a portable filter abstraction, but the underlying adapter/backend must still support the specific expression. Check the documentation for your vector store and test filters on real data, especially date, numeric, and null comparisons.

Metadata written at ingestion time must be present on every chunk. If `tenant_id` is attached to only some chunks, the remaining chunks cannot be filtered under the same rule. Similarly, if you want to delete an entire document version using a filter, every chunk must carry both `source_id` and `document_version`.

## 7. Managing Document Versions and Index Updates

Suppose the leave policy has version `2026.03` and is later replaced by `2026.07`. You can manage this with the following workflow:

1. Keep the same `source_id` to represent the same logical document.
2. Assign `document_version=2026.07` to all new chunks.
3. Set the corresponding `version_number` and `is_current=true` on the new version.
4. Confirm that the chunk count, metadata, and embeddings of the new version are completely written.
5. Flip the old version to `is_current=false` or delete old chunks according to retention policy.
6. Switch the release state only after the new index is ready to serve queries.

Do not overwrite old version content while keeping the same chunk IDs if auditing or historical retrieval is needed. IDs should differentiate versions so two editions do not overwrite each other. If only the active edition is kept, delete the old version after confirming the new version has been indexed successfully.

Example deleting a specific version via metadata filter:

```java
import org.springframework.ai.vectorstore.VectorStore;

public class DocumentVersionCleaner {

    private final VectorStore vectorStore;

    public DocumentVersionCleaner(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteVersion(String sourceId, String version) {
        var filter = new org.springframework.ai.vectorstore.filter.FilterExpressionBuilder();
        var expression = filter.and(
            filter.eq("source_id", sourceId),
            filter.eq("document_version", version)
        ).build();

        vectorStore.delete(expression);
    }
}
```

For large indexes or high-availability requirements, consider index versioning or blue-green ingestion. Build new data in a separate collection/index, verify quality and chunk counts, then switch query configuration to the new index version. This prevents a state where some new chunks are written while the rest still belong to the old version.

## 8. Using Metadata to Build Source Citations

After the vector store returns a `Document`, the application can read metadata to display the source to the user:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

public record SourceCitation(
    String sourceId,
    String sourceName,
    String sectionPath,
    Integer pageNumber,
    Integer endPageNumber,
    String documentVersion
) {

    public static SourceCitation from(Document document) {
        Map<String, Object> metadata = document.getMetadata();

        return new SourceCitation(
            (String) metadata.get("source_id"),
            (String) metadata.get("source_name"),
            (String) metadata.get("section_path"),
            asInteger(metadata.get("page_number")),
            asInteger(metadata.get("end_page_number")),
            (String) metadata.get("document_version")
        );
    }

    private static Integer asInteger(Object value) {
        return value instanceof Number number ? number.intValue() : null;
    }
}
```

The citation class only extracts information for display. When a user clicks the source, the backend should use `source_id` and the page/section location to look up the original document through an authorization-checked service. Never return internal paths, bucket URIs, file paths, or signed access URLs directly from metadata to the client.

For PDFs, citations can display `source_name`, `page_number` or the range `page_number–end_page_number`, and `section_path`. For HTML, use headings and URL fragments. For database records, use the record ID and business field name. Source metadata must be accurate enough for the user to open the exact retrieved version.

## 9. Storing Metadata in PGvector and Other Vector Stores

Spring AI `PgVectorStore` stores metadata in a default JSONB column named `metadata`. Portable metadata filters are translated into PostgreSQL JSON path expressions for filtering. This lets applications store many custom keys without creating a separate SQL column for every attribute.

However, JSONB does not automatically make every schema efficient. You should:

- Keep key names and data types consistent.
- Store only metadata needed for retrieval, management, and display.
- Benchmark performance of frequently used filters at realistic data scale.
- Consider indexes or separate relational tables for complex business queries.
- Verify adapter filter capabilities when migrating from PGvector to another backend.

Spring AI abstractions let you write shared filters, but they do not guarantee every vector store supports every operator or achieves identical performance. If your application relies on version, language, or tenant filtering, include those conditions in integration tests when switching backends.

## 10. Common Metadata Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Using file name as `source_id` | ID collisions across folders or different sources | Generate stable IDs from the source system |
| Storing `source_id` only on the parent document | Post-split chunks cannot trace back to the source | Inherit source metadata onto every chunk |
| Overwriting `page_number` with printed page number | Citations open the wrong PDF page | Store physical page number and printed page label in two separate keys |
| Using free-form language names | Filters fragment across `Vietnamese`, `vi`, `VN` | Standardize on BCP 47 language tags |
| Using strings to compare numeric versions | `v10` may sort unexpectedly relative to `v9` | Separate display label from numeric `version_number` |
| Missing an active-version flag | Results return both old and new policies | Store validity status and filter explicitly |
| Inconsistent metadata data types | Numeric or boolean filters produce unpredictable results | Enforce a strict data type per key |
| Trusting client-sent tenant IDs | Risk of cross-tenant data leakage | Read tenant from security context and enforce filter server-side |
| Storing signed URLs or tokens in metadata | Leaks access credentials or sensitive data | Store reference IDs and resolve sources via backend |
| Changing metadata schema without re-indexing | Part of the index lacks keys or uses old key names | Maintain a schema version and backfill/re-index plan |

## 11. Testing Metadata Quality

Metadata should be validated both inside the ingestion pipeline and during queries. A test suite can be organized into the following groups:

1. **Schema completeness:** every chunk has `source_id`, `language`, `document_version`, and location fields appropriate for its source type.
2. **Type consistency:** `page_number`, `version_number`, and `chunk_index` are numeric; `is_current` is boolean; IDs and language tags are strings.
3. **Page correctness:** start page is not greater than end page; page numbers lie within the source's range; multi-page chunks have accurate page ranges.
4. **Section correctness:** `section_path` accurately reflects parent/child headings; chunks do not accidentally inherit the previous section.
5. **Language correctness:** chunk language matches content, especially for bilingual documents.
6. **Version isolation:** `is_current=true` queries do not return chunks from old versions; historical queries can target a specific `document_version`.
7. **Tenant isolation:** tenant A's queries never return tenant B's documents.
8. **Lifecycle correctness:** updating or deleting one `source_id` and version does not affect other documents.
9. **Citation resolution:** search result metadata opens the exact source and location through an authorization-checked backend.

Use a sample corpus containing multi-page PDFs, HTML with nested headings, multilingual documents, and documents with at least two versions. Test both the metadata actually stored in the vector store and the metadata returned from `similaritySearch`, because some adapters may convert types or restrict stored fields.

## 12. Pre-Ingestion Metadata Design Checklist

- [ ] Stable `source_id` independent of file name or temporary URLs.
- [ ] Every chunk retains `source_id`, `document_version`, and access scope metadata.
- [ ] `source_uri` is a safe reference without credentials or signed tokens.
- [ ] Page metadata uses `page_number` and `end_page_number` consistently; physical page numbers are separated from printed labels.
- [ ] Section metadata includes `section_id`, `section_title`, and/or `section_path`.
- [ ] `language` uses standard language tags and is determined at chunk level when needed.
- [ ] Version includes display label, sequence number or clear timestamp, and active status.
- [ ] `Document.id` is unique per chunk and distinguishes document versions and chunking versions.
- [ ] Data type for each metadata key is standardized; no arbitrary nulls or empty strings stored.
- [ ] Filters are tested against a real vector store, covering tenant, language, version, and source.
- [ ] Citations open the exact document, page, and section through an authorization-checked backend.
- [ ] A strategy exists for metadata backfill, re-indexing, replacement, and deletion when the schema changes.

Good metadata design ensures every vector can be traced back to a specific source document, location, and version. When metadata is attached consistently at the chunk level, Spring AI `VectorStore` can filter results by data scope, while the application can present clear evidence and manage document lifecycles in a controlled manner.

## 13. References

- [Spring AI — Document API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html): structure of ID, text/media, and metadata on `Document`.
- [Spring AI — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `DocumentWriter`, and reader-provided metadata.
- [Spring AI — PagePdfDocumentReader API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/reader/pdf/PagePdfDocumentReader.html): how the reader groups pages and sets page metadata keys.
- [Spring AI — Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): filter strings, `FilterExpressionBuilder`, and index partitioning with metadata.
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): storing metadata and executing filters on PostgreSQL JSONB.
- [Spring AI — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): DSL for building structured metadata conditions.
