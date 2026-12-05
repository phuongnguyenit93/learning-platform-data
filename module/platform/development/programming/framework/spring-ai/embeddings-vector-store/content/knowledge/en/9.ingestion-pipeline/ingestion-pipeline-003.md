# Enriching Source Metadata and Validating Quality Before Writing

A vector generated from a text passage is only useful when the application knows where that passage came from, which document version it belongs to, and whether it meets quality standards for entering the search index. Storing only text alongside vectors makes it difficult to cite sources, update documents, purge stale data, restrict results by tenant, or investigate why a passage is missing.

In Spring AI, **Document** encapsulates text content and metadata; **EmbeddingModel** generates vectors from text; **VectorStore** stores and retrieves documents by similarity. Source metadata enables managing and tracing individual chunks. Pre-write quality checks prevent empty, malformed, unsourced, duplicate, or over-token-limit data from entering the vector store.

This lesson focuses on two tasks to perform before writing: building structured source and chunk metadata, and verifying that both content and metadata satisfy the application's quality criteria.

## 1. Why Is Source Metadata Needed?

When a document is split into multiple chunks, each chunk becomes an independently retrievable unit. Search results need to answer questions such as:

- Which file, URL, record, or system did this chunk come from?
- Which page, section, line, or position in the source does it occupy?
- Which tenant or access scope does the document belong to?
- Which version of the source was indexed?
- Which parser version and chunking rule produced this chunk?
- When the source changes, which vectors must be updated or deleted?

Source metadata provides the answers to those questions. When RAG responds to users, the application can use metadata to display the document title, source link, page number, or relevant section. When a document changes, identifiers and versions pinpoint the chunks that need replacement.

Metadata also supports filtering results. For example, a query might search only within Vietnamese-language policy documents for the current tenant. Filter conditions must be constructed from an authenticated server-side context; never rely on self-reported tenant or access permissions from the client as an authorization boundary.

## 2. Distinguishing Source-Level and Chunk-Level Metadata

A single source document can produce many chunks. Some attributes are shared across all chunks, while others vary with each passage's position.

| Scope | Common Fields | Purpose |
|---|---|---|
| Source | `sourceId`, `sourceType`, `sourceUri`, `title` | Identify and reopen the source |
| Source | `sourceVersion`, `contentHash`, `updatedAt` | Detect changes and manage versions |
| Source | `tenantId`, `accessScope`, `documentType` | Define data scope and filter conditions |
| Source | `ingestedAt`, `parserVersion` | Track ingestion run and extraction tool |
| Chunk | `chunkId`, `chunkIndex` | Identify and order chunks |
| Chunk | `pageStart`, `pageEnd` or `startLine`, `endLine` | Trace position in the source |
| Chunk | `startOffset`, `endOffset` | Identify character span in normalized text |
| Chunk | `headingPath`, `section` | Preserve structural context |
| Chunk | `chunkerVersion`, `embeddingModel` | Identify how content and vectors were produced |

Not every source type has pages or lines. For Markdown, you can store `startLine` and `endLine`; for PDFs, `pageStart` and `pageEnd` are common; for database records, you can use `recordId` and business identifier fields.

Use consistent field names and data types across the entire pipeline. If the same concept is stored as `sourceId` in one place and `source_id` in another, filters, reports, and update operations become hard to maintain.

## 3. Designing a Purposeful Metadata Schema

A reference schema for a guide document:

~~~json
{
  "sourceId": "spring-ai-guide",
  "sourceType": "markdown",
  "sourceUri": "docs/embedding-guide.md",
  "title": "EmbeddingModel Guide",
  "sourceVersion": "v3",
  "contentHash": "sha256:...",
  "tenantId": "tenant-a",
  "documentType": "technical-guide",
  "language": "en",
  "ingestedAt": "2026-11-28T08:30:00Z",
  "parserVersion": "markdown-parser-2",
  "chunkId": "spring-ai-guide-v3-0004",
  "chunkIndex": 4,
  "startLine": 42,
  "endLine": 58,
  "headingPath": "EmbeddingModel > Generating vectors",
  "chunkerVersion": "semantic-chunker-2",
  "embeddingModel": "configured-embedding-model"
}
~~~

The values in this example only illustrate the structure. In a real application:

- **sourceId** must remain stable across ingestion runs of the same source.
- **sourceUri** should be a traceable path or identifier free of tokens, passwords, or sensitive query strings.
- **sourceVersion** can be a business version, a revision from the source system, or a version code managed by the pipeline.
- **contentHash** should be computed from source content normalized under consistent rules to detect content changes.
- **tenantId** and access scope must come from a trusted source or authenticated server-side context.
- **ingestedAt** is the time the pipeline ingested the data, distinct from the source's `updatedAt`.
- **chunkId** must uniquely distinguish each chunk within a source version.

Store only metadata genuinely needed for retrieval, authorization, operations, or auditing. Metadata repeated across many chunks increases storage footprint. Never put full source text, unnecessary personal data, API keys, or operational secrets into metadata.

## 4. Creating Document Metadata in Spring AI

Spring AI uses `Document` to pair text content with metadata. A `Document` can be built after the pipeline extracts, chunks, and resolves the source:

~~~java
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

String chunkId = "spring-ai-guide-v3-0004";
String chunkText = """
    EmbeddingModel generates vectors from input text.
    VectorStore stores vectors along with content and metadata for retrieval.
    """;

Map<String, Object> metadata = new LinkedHashMap<>();
metadata.put("sourceId", "spring-ai-guide");
metadata.put("sourceType", "markdown");
metadata.put("sourceUri", "docs/embedding-guide.md");
metadata.put("title", "EmbeddingModel Guide");
metadata.put("sourceVersion", "v3");
metadata.put("contentHash", "sha256:example-hash");
metadata.put("tenantId", "tenant-a");
metadata.put("language", "en");
metadata.put("ingestedAt", Instant.now().toString());
metadata.put("chunkId", chunkId);
metadata.put("chunkIndex", 4);
metadata.put("startLine", 42);
metadata.put("endLine", 58);
metadata.put("headingPath", "EmbeddingModel > Generating vectors");
metadata.put("chunkerVersion", "semantic-chunker-2");

Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();
~~~

This example builds a `Document` for a Markdown chunk. Other sources can use their respective location metadata. Check the `Document` API of your project's Spring AI version if the builder signature or metadata types differ from this example.

Metadata does not automatically become part of the embedded content. If titles or section names should influence vector semantics, prepend or combine them into `chunkText` before creating the `Document`. Fields such as `sourceUri`, `chunkIndex`, and `ingestedAt` typically serve only traceability or management.

## 5. Validating Required Metadata

Before writing, define which fields are required for each source type. For example:

| Field | Markdown | PDF | Data Record |
|---|---|---|---|
| `sourceId` | Required | Required | Required |
| `sourceType` | Required | Required | Required |
| `sourceUri` or source reference | Required | Required | Source-dependent |
| `sourceVersion` or `contentHash` | Recommended | Recommended | Recommended |
| `tenantId` | If multi-tenant | If multi-tenant | If multi-tenant |
| `chunkIndex` | Required when chunked | Required when chunked | Required when chunked |
| `startLine`, `endLine` | Useful | N/A | N/A |
| `pageStart`, `pageEnd` | N/A | Useful | N/A |
| `recordId` | N/A | N/A | Required if record ID exists |

Do not enforce an identical required schema for every source type. Define schemas per `sourceType`, while keeping common fields like `sourceId`, `sourceVersion`, and `chunkId` consistent so shared management operations work uniformly.

Minimum checks:

1. Required fields are present and non-empty.
2. Values match expected data types.
3. Source and chunk identifiers follow valid formats.
4. Start position is not greater than end position.
5. `chunkIndex` is non-negative and unique within the same source version.
6. Tenant or access scope is derived from a trusted context.
7. Metadata values fall within the size and type limits supported by the backend.

Avoid using `Map.of` when a field may be null because `Map.of` rejects null values. Normalize input data or omit optional fields before constructing metadata.

## 6. Validating Content Quality Before Writing

Valid metadata is not enough if chunk content is empty, truncated, or missing context. Check content across multiple layers:

### 6.1. Basic Content

- Text is neither null nor blank.
- Content retains meaningful characters after trimming and normalization.
- Contains no null characters or abnormal encoding corruption sequences.
- Does not consist solely of repeated headers/footers, navigation menus, or formatting characters.
- Contains no secrets such as passwords, tokens, or private keys before storing and embedding.

Do not strip numbers, conditions, exceptions, or technical terms simply because they look hard to read. Those details can determine the meaning of the document.

### 6.2. Post-Extraction Completeness

Cross-check extraction results against the source:

- Do page counts or record counts match expectations?
- Are there unexpectedly blank pages or abruptly cut-off passages?
- Are tables, headings, lists, and footnotes preserved?
- Are there replacement characters or Unicode errors?
- For structured documents, has the count of important sections or rows dropped unexpectedly?

If the source is a scanned PDF, OCR is required whenever text inside images falls within the search scope. A text-only parser may return empty content even when text is visually present on the page.

### 6.3. Length and Token Limits

Embedding providers typically enforce input limits in tokens rather than characters. Count tokens using a tokenizer matching the model and ensure chunks stay below the limit with headroom for prepended titles or context.

If a chunk exceeds the limit, split along semantic boundaries or route it to a review/reprocessing state. Never silently truncate to the first N characters, as doing so can drop conditions or exceptions at the end of a passage.

### 6.4. Chunk Structural Quality

- Chunks preserve necessary headings or context.
- Lists preserve ordering and parent-child relationships.
- Code blocks preserve syntax, indentation, and language tags.
- Tables preserve mappings between column headers and cell values.
- Offsets or page numbers accurately reflect source positions.
- There are no abnormal gaps or unintended duplicate chunks outside intentional overlap.

## 7. Checking Consistency Between Metadata and Content

Some errors only surface when comparing the two datasets:

- Metadata records `language` as `vi`, yet the extracted content belongs to another language.
- Metadata records `page` as 5, yet the chunk actually comes from page 6.
- Metadata `headingPath` points to one section while the content belongs to another.
- `chunkIndex` is duplicated or chunk ordering does not match source positions.
- `sourceVersion` changed, yet `contentHash` still points to the old content.
- Metadata `tenant` does not match the authenticated tenant of the source.

Validate relationships that can be verified automatically. For descriptive attributes such as `title` or `language`, use dedicated rules or review steps; do not assume every field can be verified by simple string matching.

## 8. Building a Pre-Write Validator

Rules can be grouped into a validator so the pipeline only forwards valid chunks to the storage step:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record ValidationIssue(
        String code,
        String field,
        String message) {
}

public class ChunkQualityValidator {

    private final int maxInputTokens;

    public ChunkQualityValidator(int maxInputTokens) {
        this.maxInputTokens = maxInputTokens;
    }

    public List<ValidationIssue> validate(
            String text,
            Map<String, Object> metadata,
            int tokenCount) {

        List<ValidationIssue> issues = new ArrayList<>();

        if (text == null || text.isBlank()) {
            issues.add(new ValidationIssue(
                "EMPTY_CONTENT", "text", "Chunk has no content"));
        }

        if (metadata == null) {
            issues.add(new ValidationIssue(
                "MISSING_METADATA", "metadata", "Missing metadata"));
            return issues;
        }

        requireText(metadata, "sourceId", issues);
        requireText(metadata, "sourceType", issues);
        requireText(metadata, "chunkId", issues);
        if (!hasText(metadata.get("sourceVersion"))
                && !hasText(metadata.get("contentHash"))) {
            issues.add(new ValidationIssue(
                "MISSING_SOURCE_REVISION",
                "sourceVersion/contentHash",
                "Requires sourceVersion or contentHash"));
        }

        Object chunkIndex = metadata.get("chunkIndex");
        if (!(chunkIndex instanceof Integer index) || index < 0) {
            issues.add(new ValidationIssue(
                "INVALID_CHUNK_INDEX",
                "chunkIndex",
                "chunkIndex must be a non-negative integer"));
        }

        if (tokenCount <= 0 || tokenCount > maxInputTokens) {
            issues.add(new ValidationIssue(
                "TOKEN_LIMIT",
                "text",
                "Token count is invalid or exceeds limit"));
        }

        if (text != null && text.indexOf(0) >= 0) {
            issues.add(new ValidationIssue(
                "NULL_CHARACTER",
                "text",
                "Content contains null character"));
        }

        return issues;
    }

    private void requireText(
            Map<String, Object> metadata,
            String key,
            List<ValidationIssue> issues) {

        Object value = metadata.get(key);
        if (!(value instanceof String stringValue)
                || stringValue.isBlank()) {
            issues.add(new ValidationIssue(
                "REQUIRED_METADATA",
                key,
                "Missing required string value"));
        }
    }

    private boolean hasText(Object value) {
        return value instanceof String stringValue
            && !stringValue.isBlank();
    }
}
~~~

This validator illustrates a basic rule set. In a production application, **tokenCount** must be calculated using a `TokenCounter` compatible with the embedding model; **maxInputTokens** must come from the model's configuration. You can add checks for `sourceUri`, `tenantId`, page or line range types, `contentHash`, and `sourceType`-specific rules.

The validator returns a list of issues rather than a plain boolean. This lets the pipeline know exactly which field failed and return actionable errors to operators.

## 9. Writing Only Chunks That Pass the Quality Gate

After validation, the pipeline can classify outcomes:

| Outcome | Action |
|---|---|
| Fully valid | Allow forwarding to the vector write step |
| Missing optional metadata | Populate from a trusted source if available, or log missing field per policy |
| Missing required metadata | Reject chunk and record the reason |
| Empty content or extraction error | Route source to reprocessing queue |
| Exceeds token limit | Re-chunk or reject |
| Duplicate by ID and version | Skip if unchanged or perform controlled update |
| Unverified tenant/permissions | Reject write until a trusted context is available |

Example write flow:

~~~java
List<ValidationIssue> issues =
    qualityValidator.validate(chunkText, metadata, tokenCount);

if (!issues.isEmpty()) {
    ingestionFailureStore.record(chunkId, issues);
    return;
}

Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();

vectorStore.add(List.of(document));
~~~

This snippet demonstrates the quality gate principle: only issue a write when zero validation errors remain. **ingestionFailureStore** is an application-built component for persisting failure states and reasons; it is not a built-in Spring AI API.

For large batches, record status per chunk or per batch so failed portions can be reprocessed. Do not assume an `add` call for a list of documents is atomic across every vector store. If an entire document version must be published together, design a staging/version mechanism and flip its active status only after confirming all chunks succeeded.

## 10. Detecting Duplicates and Supporting Safe Re-Ingestion

A source may be ingested multiple times due to sync schedules, retries, or user re-uploads. Without identifiers and hashes, a vector store can end up with multiple copies of the same chunk.

A stable identifier key can be constructed from:

- `sourceId`;
- `sourceVersion` or `contentHash`;
- `chunkerVersion`;
- `chunkIndex` or source position.

Example logical key:

~~~text
sourceId = spring-ai-guide
sourceVersion = v3
chunkerVersion = semantic-chunker-2
chunkIndex = 4

chunkId = spring-ai-guide:v3:semantic-chunker-2:4
~~~

When re-ingesting:

1. If `sourceVersion` and `contentHash` are unchanged, skip re-generating embeddings.
2. If the source changed, identify new chunks, modified chunks, and removed chunks.
3. Generate embeddings for chunks requiring updates.
4. Store the new version according to the system's consistency strategy.
5. Delete or invalidate vectors belonging to the old version once no longer referenced.

Never use `chunkIndex` alone as a global ID because many documents have chunk 0. Also avoid using only the text hash as a unique identifier if identical content can appear across multiple sources or tenants.

## 11. Monitoring Ingestion Quality

Each ingestion run should produce a report showing how much content was processed and why items were dropped:

| Metric | Meaning |
|---|---|
| `sourceCount` | Number of sources received |
| `extractedDocumentCount` | Number of sources extracted successfully |
| `chunkCount` | Total chunks generated |
| `validChunkCount` | Number of chunks passing the quality gate |
| `rejectedChunkCount` | Number of rejected chunks |
| `duplicateChunkCount` | Number of chunks identified as duplicates |
| `overLimitChunkCount` | Number of chunks exceeding token limits |
| `embeddedChunkCount` | Number of chunks embedded |
| `storedChunkCount` | Number of chunks stored successfully |
| `processingDuration` | Processing duration |

Metrics must be reconciled. For example, if `validChunkCount` exceeds `embeddedChunkCount`, a state should explain the unembedded chunks. If `embeddedChunkCount` exceeds `storedChunkCount`, investigate storage failures. Never mark a source complete while required chunks remain unprocessed.

Record the model, tokenizer, parser, chunker, and metadata schema versions. When retrieval quality drops after a change, this information pinpoints which pipeline configuration produced the active vectors.

## 12. Protecting Metadata and Source Data

Metadata can contain internal paths, tenant IDs, classification tags, or links to source systems. Apply these principles:

- Store only fields required for retrieval and operations.
- Never store tokens, passwords, API keys, or secrets in metadata.
- Never trust client-supplied `tenantId`, `accessScope`, or permissions.
- Build filter conditions from authenticated server-side identities and permissions.
- Enforce authorization on every retrieval path, including lookups by ID.
- Sanitize URLs to avoid storing credentials in query strings.
- Apply retention and deletion policies to both vectors and metadata.
- Restrict logging; prefer IDs, hashes, counts, and error codes over logging full sensitive text.

Metadata is not an encryption or anonymization mechanism. Storing vectors does not remove the obligation to protect source content.

## 13. Ingestion Flow with Metadata and Quality Gate

A processing flow can be organized as follows:

~~~mermaid
flowchart TD
    A["Receive source"] --> B["Resolve sourceId and sourceVersion"]
    B --> C["Extract and normalize content"]
    C --> D["Create chunks and source positions"]
    D --> E["Enrich source-level and chunk-level metadata"]
    E --> F["Validate content, tokens, and metadata"]
    F --> G{"Quality gate passed?"}
    G -->|No| H["Record errors and queue for reprocessing"]
    G -->|Yes| I["Generate embeddings"]
    I --> J["Write Document to VectorStore"]
    J --> K["Reconcile stored chunk count"]
    K --> L["Mark ingestion version complete"]
~~~

Preserve `sourceId` and version across every step. When errors occur, the pipeline can pinpoint the exact source or chunk to reprocess. When stored successfully, metadata lets the application retrieve content, apply filters, and navigate users back to the exact source location.

## 14. Principles for Applying This in Spring AI

When adding source metadata and pre-write quality checks, apply the following principles:

1. Define a shared metadata schema alongside schemas specific to each source type.
2. Distinguish source-level attributes from chunk-level attributes.
3. Use `sourceId`, `sourceVersion`, `contentHash`, and `chunkId` for tracing, updates, and preventing duplicate ingestion.
4. Retain source positions such as page, line, or offset for citations.
5. Check for empty content, extraction failures, chunk structure issues, and token limits.
6. Validate data types, required fields, and metadata sizes against backend limits.
7. Derive tenant and access permissions from a trusted server-side context.
8. Only pass a `Document` through the quality gate when zero required errors remain.
9. Track per-chunk status and reconcile counts before marking ingestion complete.
10. Track parser, chunker, metadata schema, and embedding model versions so data can be reproduced.

In Spring AI, **Document** is where content and metadata are combined before **VectorStore** persists them. Source metadata makes results traceable and version-managed; quality gates stop invalid data from entering the vector store. Together, these two pieces form the foundation of a reliable and maintainable ingestion pipeline.
