# Metadata for Version, Language, Effective Time, and Status

In the **SPRING_AI_RAG** module, every document segment inserted into the vector store must carry enough information for the system to determine which document it belongs to, which version it is, what language it is written in, and whether it is permitted for answering at the current time. This information is stored in the metadata of Spring AI's `Document`, then used to filter retrieval results, manage the document lifecycle, verify sources, and explain answers.

Metadata directly affects both the quality and safety of RAG. If the vector store returns a passage from a draft, an expired version, the wrong language, or another tenant, the model can still generate a fluent answer based on that passage. Therefore, metadata must follow clear conventions, be validated upon ingestion, and be enforced consistently during retrieval.

## 1. Where Does Metadata Live in the Document Model?

In Spring AI, `Document` is an object carrying text or media content, a unique identifier, and a metadata map. For text documents, the content resides in `text`; attributes such as `document_id`, `version`, `language`, `status`, and `valid_from_epoch_ms` reside in `metadata`.

A source document is usually split into multiple chunks before writing to the vector store. Consequently, each indexed `Document` typically represents **one chunk**, while metadata repeats certain document-level attributes so each chunk can be filtered independently. The chunk ID must be unique within the vector store; `document_id` maintains the stable identifier of the logical document.

```mermaid
flowchart TB
    S[Source document] --> V[Version and lifecycle info]
    S --> C[Split into chunks]
    V --> M[Document-level metadata]
    C --> D1[Document chunk 0]
    C --> D2[Document chunk 1]
    C --> D3[Document chunk n]
    M --> D1
    M --> D2
    M --> D3
    D1 --> I[Vector store]
    D2 --> I
    D3 --> I
```

Example of creating a `Document`:

```java
Document chunk = Document.builder()
        .id("tenant-42:POLICY-ACCESS:v3:c0007")
        .text("Users must authenticate before accessing the API...")
        .metadata("tenant_id", "tenant-42")
        .metadata("document_id", "POLICY-ACCESS")
        .metadata("document_version", "3.0")
        .metadata("version_seq", 3)
        .metadata("language", "vi-VN")
        .metadata("status", "PUBLISHED")
        .metadata("chunk_index", 7)
        .build();
```

`Document.builder()` requires `text` or `media` content before calling `build()`. Metadata is represented as `Map<String, Object>`; prefer simple scalar values such as strings, numbers, and booleans to maximize compatibility with vector databases. Never put `null` values in the metadata map. See [Spring AI Document API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html).

## 2. Designing a Consistent Metadata Schema

Standardize field names using `snake_case`, use consistent data types across all chunks, and clearly define which fields are required. The following table is a reference schema for a multi-tenant, multilingual, versioned knowledge base:

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `tenant_id` | String | Yes | Organization or customer scope owning the data; determined server-side |
| `access_group` | String | Optional | Simple access group if the vector store adapter supports filtering on this field |
| `document_id` | String | Yes | Stable identifier of the logical document across versions |
| `document_version` | String | Yes | Display version label, e.g. `3.0` or `2026-04` |
| `version_seq` | Integer | Yes | Monotonically increasing sequence number for comparing versions |
| `language` | String | Yes | BCP 47 language tag of the chunk, e.g. `vi-VN`, `en-US` |
| `status` | String | Yes | Publication and lifecycle status of the version |
| `valid_from_epoch_ms` | Number | Yes | Effective start time in UTC epoch milliseconds |
| `valid_until_epoch_ms` | Number | Yes | Effective end time, exclusive by convention |
| `published_at_epoch_ms` | Number | Yes when published | Timestamp when the system approved/published the version |
| `ingested_at_epoch_ms` | Number | Yes | Timestamp when the pipeline ingested data into the system |
| `chunk_index` | Integer | Yes | Chunk position within the document version |
| `chunk_count` | Integer | Yes | Total chunk count of the version at indexing time |
| `document_type` | String | Yes | Document category, e.g. `POLICY`, `MANUAL`, `FAQ` |
| `source_ref` | String | Yes | Reference key for the application to look up the source document and location |
| `source_checksum` | String | Recommended | Hash of source content to detect changes |

Fields such as `title`, `section`, `page`, `author`, or `department` can be added when needed for display, filtering, or citation. Keep the schema small and purposeful. Metadata replicated across every chunk increases index size and participates in filter evaluations; you do not need to copy the entire business record into the vector store.

### Separating Document Identifiers from Chunk Identifiers

`document_id` identifies the logical document, e.g. `POLICY-ACCESS`. `document_version` identifies a version of that document, e.g. `3.0`. `Document.id` identifies a specific chunk, e.g. `tenant-42:POLICY-ACCESS:v3:c0007`.

Do not reuse the same `Document.id` for every chunk of a document. Nor should you use `document_id` alone as the chunk ID, because multiple versions and multiple chunks will overwrite or collide depending on how the vector store handles duplicates. Chunk IDs should be deterministic across re-ingestions of the same version and chunking rule; this enables exact deletion or replacement when re-indexing.

### Choosing Data Types for Metadata

Vector stores map metadata to their own native types and filter engines. To minimize differences across adapters, prefer:

- Strings for identifiers, display versions, language tags, statuses, and document types.
- Integers for version sequence numbers, chunk indexes, and epoch timestamps.
- Booleans for simple flags such as `is_public`, when business logic genuinely requires them.

Avoid storing nested objects, arbitrary collections, or large JSON strings in a single metadata field. If complex multi-group access control is needed, manage those relationships in a dedicated authorization system or catalog; place only essential, supported filter attributes in the vector store.

## 3. Document Version Management

A logical document can have multiple versions over time. For example, access policy `POLICY-ACCESS` has an active version `2.0`, and then the organization approves version `3.0` effective July 1, 2026. The system must store both versions so current queries select the active version while historical queries can explain the rules in effect on an earlier date.

Treat published versions as immutable. When content changes, create a new revision with a new `version_seq`, split into chunks, and re-index. Never edit an old version's content in place while keeping the same version number; doing so destroys answer reproducibility and evidence traceability.

Example with two versions:

| document_id | document_version | version_seq | valid_from | valid_until |
| --- | --- | ---: | --- | --- |
| `POLICY-ACCESS` | `2.0` | 2 | 2025-01-01T00:00:00Z | 2026-07-01T00:00:00Z |
| `POLICY-ACCESS` | `3.0` | 3 | 2026-07-01T00:00:00Z | 9999-12-31T23:59:59.999Z |

For the same `document_id`, tenant, and language, effective intervals of published versions must not overlap if business rules require only one active version at any point in time. The start timestamp of the new version should align with the end timestamp of the old version so no unintended gap occurs.

### New Version Publishing Workflow

```mermaid
flowchart TD
    A[Receive new document] --> B[Create DRAFT revision]
    B --> C[Validate content and metadata]
    C --> D[Split chunks and generate embeddings]
    D --> E[Verify index and run test retrieval]
    E --> F{Approved?}
    F -->|No| G[Keep DRAFT or return for edits]
    F -->|Yes| H[Publish version]
    H --> I[Update effective interval]
    I --> J[Monitor retrieval results]
```

The actual sequence should be orchestrated by a catalog or operational database acting as the source of truth. The vector store is a search projection. A publishing workflow can load chunks into a staging scope, verify chunk counts and embeddings, and then flip status or promote them into the active query index. If replacing multiple chunks is not atomic in the vector store, implement a controlled publish mechanism so queries never observe a half-old, half-new state.

Spring AI's `VectorStore` provides operations to add, search, and delete documents; in-place metadata updates, upserts, and atomicity depend on the adapter. Do not assume every vector store shares a uniform metadata-update API. When an adapter does not support safe in-place updates, delete the old revision's chunks by controlled IDs or filters and then add the complete new chunk set.

## 4. Distinguishing Valid Time from System Record Time

Two time concepts are frequently confused:

- **Valid time** indicates when content applies in the business domain. For example, a policy is effective starting July 1, 2026.
- **System record/transaction time** indicates when the system received, ingested, or published the information. For example, a new version is entered on June 20, 2026, but scheduled to take effect on July 1, 2026.

`published_at_epoch_ms` and `ingested_at_epoch_ms` do not replace `valid_from_epoch_ms` or `valid_until_epoch_ms`. A document can already be published yet not yet effective. Similarly, a retroactive amendment may be recorded today while taking effect on an earlier date; if the domain permits this, store both record time and valid time for auditability.

### Interval Convention

Use the half-open interval **[valid_from, valid_until)**:

- `valid_from` is included in the effective interval.
- `valid_until` is excluded from the effective interval.
- Two adjacent versions can share the same end/start boundary without overlapping at the transition instant.

Store timestamps as UTC epoch milliseconds in metadata for numeric range queries. Meanwhile, the business catalog can store `Instant` or timezone-aware timestamps for auditing and display. If effective dates follow an organization's timezone, convert the local start-of-day to `Instant` using the configured `ZoneId` before storing. Never use timezone-less local datetimes as system-wide filter keys.

For open-ended versions with no end date, vector store metadata still needs a filterable value. You can use a conventional far-future sentinel such as `253402300799999` milliseconds corresponding to `9999-12-31T23:59:59.999Z`, and document this convention clearly in the schema. In the business catalog, the end field can still be represented as unbounded. Never insert `null` into the `Document` metadata map.

## 5. Standardizing Language Metadata

Store language as BCP 47 language tags, for example:

| Tag | Meaning |
| --- | --- |
| `vi` | Vietnamese, region unspecified |
| `vi-VN` | Vietnamese (Vietnam) |
| `en` | English, region unspecified |
| `en-US` | English (United States) |
| `en-GB` | English (United Kingdom) |

Do not invent arbitrary codes like `vn`, `eng`, or `Vietnamese` once the system adopts BCP 47. Normalize tags at ingestion time so `vi-vn`, `vi_VN`, and `vi-VN` do not fragment into distinct values. You can use `Locale.forLanguageTag(...).toLanguageTag()` after validating input.

If a document contains multiple languages, determine language at the chunk level. For instance, in a bilingual document with Vietnamese and English sections, each chunk should carry its respective `language`. If language is stored only at the document level, a `language == 'vi-VN'` filter might wrongly exclude Vietnamese chunks or return English chunks when the user needs Vietnamese.

Exact locale filtering can reduce recall when documents store `vi` while queries filter on `vi-VN`. The application can implement an intentional fallback strategy: search `vi-VN` first, then fall back to `vi` if evidence is lacking. With strong multilingual embedding models, cross-lingual retrieval followed by relevance ranking is also an option, though it must be evaluated against real query sets. Never drop language filters randomly, as results may mix incompatible translations.

## 6. Document Status Management

Status indicates whether a document is allowed to participate in standard retrieval. A reference enum:

| Status | Meaning | Included in standard retrieval? |
| --- | --- | --- |
| `DRAFT` | Being authored or awaiting approval | No |
| `PUBLISHED` | Approved and applicable within its effective interval | Yes, if time and permission conditions hold |
| `WITHDRAWN` | Retracted due to error, policy change, or legal reasons | No |
| `ARCHIVED` | Retained for historical lookup/auditing | No; only via authorized historical workflows |

`PUBLISHED` does not mean currently effective. A published version with `valid_from` in the future must wait until its effective date; a version past `valid_until` must not be used for current questions either. Status and effective interval must be checked together.

`DELETED` is typically a catalog lifecycle action or tombstone audit marker. Once a deletion request is approved, the application must delete corresponding vectors and replicas per retention policies. Never leave a `DELETED` chunk in the index hoping the prompt will ignore it. If proof of deletion must be kept, record an audit event in the appropriate audit store.

Typical status lifecycle:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PUBLISHED: Approve
    DRAFT --> WITHDRAWN: Cancel draft
    PUBLISHED --> WITHDRAWN: Withdraw
    PUBLISHED --> ARCHIVED: End circulation
    WITHDRAWN --> ARCHIVED: Retain in archive
    ARCHIVED --> [*]
```

Never allow arbitrary users to set `status` to `PUBLISHED`. Only server-side approval workflows or authorized roles may publish. If content is withdrawn urgently, there must be a mechanism to block retrieval immediately and synchronize deletion/marking with the vector store.

## 7. Creating Documents with Full Metadata in Spring AI

The example below builds an approved chunk for writing to the vector store. Assume `revision` is a validated domain object, `tenantId` comes from the server, and `chunkText` is the segmented content. A sentinel end timestamp is used when the version is open-ended.

```java
import java.time.Clock;
import java.time.Instant;
import java.util.HashMap;
import java.util.IllformedLocaleException;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public class DocumentIndexer {

    private static final long OPEN_ENDED_VALID_UNTIL =
            Instant.parse("9999-12-31T23:59:59.999Z").toEpochMilli();

    private final VectorStore vectorStore;
    private final Clock clock;

    public DocumentIndexer(VectorStore vectorStore, Clock clock) {
        this.vectorStore = vectorStore;
        this.clock = clock;
    }

    public void indexPublishedChunk(
            DocumentRevision revision,
            String tenantId,
            String chunkText,
            int chunkIndex,
            int chunkCount,
            Instant publishedAt) {

        Locale locale;
        try {
            locale = new Locale.Builder()
                    .setLanguageTag(revision.language())
                    .build();
        }
        catch (IllformedLocaleException ex) {
            throw new IllegalArgumentException("Invalid BCP 47 language tag", ex);
        }
        if (locale.getLanguage().isBlank()) {
            throw new IllegalArgumentException("Invalid BCP 47 language tag");
        }

        if (tenantId == null || tenantId.isBlank()
                || chunkText == null || chunkText.isBlank()
                || chunkCount <= 0 || chunkIndex < 0 || chunkIndex >= chunkCount) {
            throw new IllegalArgumentException("Invalid tenant or chunk input");
        }

        long validUntil = revision.validUntil() == null
                ? OPEN_ENDED_VALID_UNTIL
                : revision.validUntil().toEpochMilli();

        if (!revision.validFrom().isBefore(Instant.ofEpochMilli(validUntil))) {
            throw new IllegalArgumentException("valid_from must be before valid_until");
        }

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", tenantId);
        metadata.put("document_id", revision.documentId());
        metadata.put("document_version", revision.version());
        metadata.put("version_seq", revision.versionSeq());
        metadata.put("language", locale.toLanguageTag());
        metadata.put("status", "PUBLISHED");
        metadata.put("valid_from_epoch_ms", revision.validFrom().toEpochMilli());
        metadata.put("valid_until_epoch_ms", validUntil);
        metadata.put("published_at_epoch_ms", publishedAt.toEpochMilli());
        metadata.put("ingested_at_epoch_ms", this.clock.instant().toEpochMilli());
        metadata.put("chunk_index", chunkIndex);
        metadata.put("chunk_count", chunkCount);
        metadata.put("document_type", revision.documentType());
        metadata.put("source_ref", revision.sourceRef());
        if (revision.sourceChecksum() != null && !revision.sourceChecksum().isBlank()) {
            metadata.put("source_checksum", revision.sourceChecksum());
        }

        String chunkId = tenantId + ":" + revision.documentId()
                + ":v" + revision.versionSeq() + ":c" + chunkIndex;

        Document document = new Document(chunkId, chunkText, Map.copyOf(metadata));
        this.vectorStore.add(List.of(document));
    }
}
```

`DocumentRevision` here is an application domain type, not a built-in Spring AI class. It can be represented as a Java record:

```java
import java.time.Instant;

public record DocumentRevision(
        String documentId,
        String version,
        int versionSeq,
        String language,
        Instant validFrom,
        Instant validUntil,
        String documentType,
        String sourceRef,
        String sourceChecksum) {
}
```

In production code, additionally validate `tenantId`, `documentId`, `versionSeq`, `chunkIndex`, `chunkCount`, and `sourceRef`; verify `chunkIndex` is in range; and confirm `validUntil` is strictly after `validFrom`. The example injects a `Clock` so ingestion timestamps can be deterministic in tests. If metadata needs to change after writing, perform it through a controlled update/reindex workflow.

The example uses a `HashMap` to add optional fields conditionally, then calls `Map.copyOf` to produce an unmodifiable metadata map containing no `null` values. When an optional attribute has no value, omit the field rather than passing `null`.

## 8. Filtering Retrieval by Tenant, Language, Status, and Validity

Metadata is only valuable when applied consistently during retrieval. For a current-state query, conditions typically include:

1. `tenant_id` equals the tenant determined from the security context.
2. `status` equals `PUBLISHED`.
3. `language` matches the locale selected by the language policy.
4. `valid_from_epoch_ms` is less than or equal to the query timestamp.
5. `valid_until_epoch_ms` is greater than the query timestamp.

Spring AI provides `SearchRequest` and `FilterExpressionBuilder` to construct metadata filters. For example:

```java
import java.time.Instant;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class KnowledgeRetriever {

    private final VectorStore vectorStore;

    public KnowledgeRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> searchCurrentKnowledge(
            String question,
            String authenticatedTenantId,
            String language,
            Instant asOf) {

        long timestamp = asOf.toEpochMilli();
        FilterExpressionBuilder b = new FilterExpressionBuilder();

        var filter = b.and(
                b.eq("tenant_id", authenticatedTenantId),
                b.and(
                        b.eq("status", "PUBLISHED"),
                        b.and(
                                b.eq("language", language),
                                b.and(
                                        b.lte("valid_from_epoch_ms", timestamp),
                                        b.gt("valid_until_epoch_ms", timestamp)
                                )
                        )
                )
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .filterExpression(filter)
                .build();

        return this.vectorStore.similaritySearch(request);
    }
}
```

`authenticatedTenantId` must originate from the server-side authenticated identity. Never extract `tenant_id`, `status`, effective date, or permission groups from the user's question and use them directly as filter criteria. `FilterExpressionBuilder` helps express typed conditions; actual supported operators and filtering capabilities still depend on the vector store adapter. Check your adapter's documentation and run integration tests against the exact vector database in use. See [Spring AI Vector Store metadata filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html).

### Point-in-Time Historical Queries

Some business workflows need to answer “On March 15, 2025, which rule was in effect?”. In that case, `asOf` is the requested point in time, not the time the system received the question. Tenant and access-control filters must still be enforced while filtering the effective interval at `asOf`.

Historical queries may need to view `ARCHIVED` versions as well, but only through a dedicated, permission-checked API or policy. Never drop the `status` filter for all requests just to support history. You can define a historical-mode filter allowing `PUBLISHED` and `ARCHIVED`, then verify audit permissions before calling the vector store.

## 9. Language, Metadata, and Source Citation

When retrieval returns a `Document`, the application can read metadata to identify the document, version, language, and chunk position. For example:

```java
for (Document result : results) {
    Map<String, Object> metadata = result.getMetadata();

    String documentId = (String) metadata.get("document_id");
    String version = (String) metadata.get("document_version");
    String language = (String) metadata.get("language");
    Number chunkIndexValue = (Number) metadata.get("chunk_index");
    int chunkIndex = chunkIndexValue.intValue();
    String sourceRef = (String) metadata.get("source_ref");

    // Use sourceRef and validated fields to look up the display source.
}
```

The application should map `source_ref` to a title, section, page, and URL the user is allowed to open. Do not send internal paths or sensitive metadata to the model just to generate citations. The model can receive a short source tag such as `[S1]`; after generating the answer, the application validates that tag and maps it back to the real source. Verify that citations point to the exact document and version that were retrieved.

If an answer combines multiple languages, record the language of each chunk and the requested output language. An English chunk retrieved for a Vietnamese question may still be helpful when using a strong multilingual embedding model, but the UI should clearly display the source language and never label a translation as original verbatim text.

## 10. Data Protection and Metadata Integrity

Metadata can contain tenant identifiers, source paths, permission group codes, or business details. These fields must be protected like application data:

- **Assign from trusted sources**: `tenant_id`, `status`, `published_at`, and permission groups are produced by the backend or approval workflow. Never allow uploaded files or end users to set access-control fields themselves.
- **Apply filters before the model sees data**: only pass chunks that have passed tenant, permission, status, and validity checks into the prompt. Never rely on system prompts to ask the model to exclude wrong-tenant data.
- **Re-check permissions when opening sources**: holding a valid citation does not automatically mean the user can access the source URL. The document-viewing endpoint must verify permissions independently.
- **Limit logged metadata**: never write sensitive content, tokens, personal data, or URLs containing credentials to logs. Use reference IDs and request IDs for investigation.
- **Preserve change history**: record who approved, when it was published, checksums, and withdrawal events in an audit log or catalog; vector metadata is only a search projection.

In particular, never treat `status == 'PUBLISHED'` as an authorization mechanism. Publication status only states that the document is approved for use; `tenant_id` and ACLs determine who is allowed to access it. A published document may still be restricted to a specific group of users.

## 11. Updating, Withdrawing, and Synchronizing the Index

Metadata changes when a document is edited, translated, published, expired, or withdrawn. Clearly define which system is the source of truth:

1. The business catalog stores the logical document, versions, statuses, languages, effective intervals, permissions, and checksums.
2. The pipeline builds chunks and embeddings from a specific revision.
3. The vector store holds chunk content along with normalized metadata for search.
4. When a revision is published, update the catalog and index via a workflow that can recover if a step fails.
5. When withdrawing or deleting, block retrieval immediately per policy and delete/mark corresponding chunks; verify with a post-operation query.

Never update metadata only in the catalog and assume the vector store picked up the change. If the adapter does not support updating metadata fields, re-index the chunks. Nor should you delete a catalog record while leaving old embeddings in the index; that data can continue appearing in retrieval results.

For large repositories, run periodic reconciliation jobs: compare revisions allowed for retrieval in the catalog against IDs and checksums in the vector store; detect missing chunks, orphaned chunks, unprocessed expired versions, and invalid metadata. Bulk deletion operations should scope filters by tenant and revision, log outcomes, and run post-deletion verification.

## 12. Testing the Metadata Schema

Test metadata at two layers: unit tests for normalization/validation logic and integration tests for real vector store filtering behavior.

| Scenario | Test data | Expected outcome |
| --- | --- | --- |
| Active current version | `PUBLISHED`, timestamp within `[valid_from, valid_until)` | Allowed in retrieval |
| Not yet effective | `valid_from` greater than query timestamp | Excluded from retrieval |
| Expired | `valid_until` less than or equal to query timestamp | Excluded from retrieval |
| Draft | `status = DRAFT` | Absent from standard queries |
| Withdrawn | `status = WITHDRAWN` | Absent from standard queries |
| Wrong tenant | `tenant_id` differs from security context | Never returned |
| Wrong language | `language` outside allowed locale/fallback | Excluded or surfaced only per defined multilingual strategy |
| Adjacent versions | Old `valid_until` equals new `valid_from` | Only one version matches right at the boundary timestamp |
| Overlapping versions | Two versions active concurrently for one document and locale | Validation detects conflict prior to publish |
| Missing or wrong-typed metadata | Missing `document_id`, `status`, or non-standard date string | Ingestion rejected or quarantined |
| Duplicate chunk ID | Same tenant, document, version, and chunk index | Conflict detected or handled idempotently per policy |

An essential time-boundary test verifies exact values at `valid_from` and `valid_until`: at `valid_from`, the version is active; at `valid_until`, the version has expired. Fix a `Clock` in unit tests instead of relying on `Instant.now()`.

## 13. Observing Metadata in the RAG Pipeline

When an answer is wrong, you need to determine which version, language, and status the selected chunks belonged to. Emit structured logs with request ID, result count, chunk ID, `document_id`, `document_version`, `language`, `status`, effective interval, and filter reason. You can log retrieval scores for ranking analysis, without treating those scores as content reliability.

Useful metrics include:

- Rate of chunks filtered out due to status or effective time.
- Rate of queries finding no documents in the primary locale and falling back.
- Count of detected version overlaps, missing metadata, or orphaned chunks.
- Filter/retrieval latency, selected chunk count, and context token count.
- Rate of citations mapping cleanly back to the right source and version.

Avoid logging full metadata maps if they contain internal paths, usernames, or sensitive attributes. Log only operationally required fields, and apply appropriate log access controls and retention limits.

## 14. Recommended Implementation Workflow

When designing metadata for a Spring AI knowledge base, follow this sequence:

1. Define logical document identifiers, versioning rules, and deterministic chunk IDs.
2. Standardize metadata schema, data types, language tags, and status dictionary.
3. Explicitly define valid time, transaction time, timezone handling, and the `[from, until)` interval convention.
4. Establish trusted sources for tenant, access permissions, and publication status.
5. Build validators to reject missing metadata, wrong types, invalid time ranges, or overlapping revisions.
6. Attach metadata to every chunk before writing to the vector store.
7. Construct filters for tenant, status, language, and effective time in every RAG query.
8. Test boundary timestamps, versions, languages, tenants, and lifecycle transitions against the real vector store.
9. Implement audited workflows for publishing, withdrawing, archiving, deleting, and reconciling the index.
10. Monitor metadata of retrieved chunks to explain and improve answers.

Well-designed metadata enables every RAG answer to trace back to the right document, version, language, and effective date. When schemas are standardized and filters are enforced at the retrieval layer, a Spring AI application has a solid foundation for generating domain-accurate answers while protecting data boundaries.

## References

- [Spring AI — Document API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html): `Document` identity, content, and metadata.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, metadata filters, and filter operations.
- [Spring AI — FilterExpressionBuilder API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html): typed DSL for building metadata filter expressions.
