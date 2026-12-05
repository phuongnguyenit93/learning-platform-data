# Designing sourceId, chunkId, and Back-Links to the Source Document

In a Retrieval-Augmented Generation (RAG) application, a trustworthy answer must be traceable back to the document passages that supported it. To achieve that, every source document and every indexed segment must have a clear identifier, metadata sufficient to pinpoint its location, and a versioning rule. If you store only text and vectors, the application may retrieve semantically similar content, yet struggle to explain where the content came from, which version it belongs to, and whether the user is authorized to open the source document.

With Spring AI, `Document` represents a content unit together with its identifier and metadata. In a RAG pipeline, `Document.id` can serve as the chunk record identifier in the index, while metadata stores `sourceId`, document version, and chunk location. This design links results from `VectorStore` back to the source repository, builds citations, and manages data updates or deletions.

## 1. Why Are Multiple Identifiers Needed?

A single source document can be split into tens or thousands of chunks. Each chunk has its own vector, can be retrieved independently, and can serve as evidence for one or more answers. Therefore, document identifiers and chunk identifiers must represent two distinct levels.

- **`sourceId`** identifies a logical document in the source system. This value remains stable across content updates to the same document.
- **`sourceVersion`** identifies a specific version of the document, such as a version from a document management system, an ETag, or a checksum of normalized content.
- **`chunkId`** identifies a specific segment belonging to a document and version. This is the key for updating, deleting, tracing, and reconciling retrieval results.
- **`vectorRecordId`** is the record identifier managed by the vector store. In a simple design, it may match `chunkId`; if the vector store generates its own IDs or requires multiple records per chunk, store the relationship between the two values.

Do not use the same ID across every level. If `sourceId` is used as the ID for all chunks, segments within the same document may overwrite each other. If the chunk ordinal number is used as a global ID, many documents will all have chunk 0 and chunk 1, causing collisions.

For example, a procedure document `POL-ACCESS` has three versions. `sourceId` is always `POL-ACCESS`; each version has its own `sourceVersion`; each chunk within each version has its own `chunkId`.

| Level | Example | Lifecycle |
|---|---|---|
| Logical document | `POL-ACCESS` | Stable when the document is renamed or its content is updated |
| Source version | `v3` or `sha256:...` | Changes when source content changes |
| Chunk | `chk_8f...` | Belongs to a specific version and segment content |
| Vector record | `vec_...` | Follows the vector store's identification rules |

## 2. Designing a Stable sourceId

`sourceId` should derive from a stable identifier in the system that owns the document. If the document resides in a content management system, you can use the document key or immutable ID issued by that system. If data comes from multiple sources, maintain a mapping table or namespace prefix to prevent two systems from issuing the same ID.

For example:

| Source | Suggested `sourceId` |
|---|---|
| Policy management system | `policy:POL-ACCESS` |
| Technical knowledge base | `kb:article-10482` |
| Customer records | `crm:customer-doc-7781` |
| Document fetched from a public URL | Internal ID registered for that URL |

A URL is not always a good identifier. URLs can change due to migrations, path normalization, query parameters, or redirects. If you use a URL directly as the key, the same document may be treated as two separate sources after its address changes. Keep the internal ID stable and store the current URL in source metadata.

Do not build `sourceId` from a checksum of the full content if you want to preserve document identity across edits. When content changes, the checksum must change; that fits `sourceVersion`, whereas `sourceId` should stay unchanged to show it is still the same logical document.

If the source lacks a stable ID, you can generate an ID when first registering the document and store a mapping between the internal ID and source identifying attributes. Do not regenerate random IDs on every sync, or the application will be unable to recognize existing documents to update or delete the right chunks.

## 3. Designing sourceVersion and chunkId

### 3.1. Source Version

One `sourceId` can have many versions. `sourceVersion` distinguishes snapshots and prevents answering with stale content after a document has been updated. You can use:

- A version number or revision ID from the source system.
- An ETag or revision tag provided by an API.
- A SHA-256 hash of normalized content when the source has no explicit version.

Be explicit about what data the checksum is computed over. If computed before normalization, a minor formatting change could create a new version even though logical content did not change. If computed after normalization, record the extractor/normalizer version to explain differences when the pipeline changes.

### 3.2. Chunk Identifier

`chunkId` must be unique within the index scope and deterministic when the same version is processed repeatedly. One deterministic way to generate the ID is to hash the combination of `sourceId`, `sourceVersion`, chunking algorithm version, chunk ordinal position, and content checksum:

```text
chunkId = SHA256(
    sourceId + sourceVersion + chunkerVersion + ordinal + contentHash
)
```

Including `sourceVersion` in the key prevents chunks from two different versions from being mistaken for the same record. Including `chunkerVersion` distinguishes results when splitting rules change. `ordinal` separates segments with identical text appearing in two different places; `contentHash` detects when content has changed.

Using only `sourceId + ordinal` may not suffice. When a paragraph is inserted at the start of a document, every subsequent ordinal shifts. If you need to keep IDs stable across re-chunking runs, you need a more complex content/position matching strategy. In many RAG applications, the simpler and safer approach is to generate a fresh set of chunks under the new `sourceVersion`, then switch the active index version once ingestion succeeds.

Example hash function in Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(String value) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(value.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(digest);
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 is unavailable", ex);
    }
}

static String createChunkId(
    String sourceId,
    String sourceVersion,
    String chunkerVersion,
    int ordinal,
    String contentHash
) {
    String identity = String.join("\n",
        sourceId,
        sourceVersion,
        chunkerVersion,
        Integer.toString(ordinal),
        contentHash
    );
    return "chk_" + sha256(identity);
}
```

The function above illustrates deterministic ID generation, not a Spring AI API. If the ID is used across systems, standardize field encoding to avoid ambiguity when concatenating strings. Never place sensitive content directly into IDs; use only checksums and non-secret identifiers.

## 4. Metadata for Linking Chunks Back to the Source Document

Each chunk needs enough information for the application to answer three questions: which document the chunk belongs to, which version it belongs to, and where it is located within that document. A suggested metadata schema:

| Metadata | Suggested data type | Purpose |
|---|---|---|
| `sourceId` | string | Logical document identifier |
| `sourceVersion` | string | Indexed source version |
| `chunkId` | string | Content segment identifier |
| `chunkIndex` | integer | Relative position within the version |
| `chunkerVersion` | string | Version of the splitting rules |
| `sourceUri` | string | Address or lookup key for the source document |
| `title` | string | Document title |
| `sectionPath` | string | Heading path, e.g. `4.2/Access policy` |
| `pageNumber` | integer | Page number if the source is paginated |
| `startOffset`, `endOffset` | integer | Character span in normalized text |
| `contentHash` | string | Checksum of chunk content |
| `tenantId`, `accessScope` | string | Attributes used to filter access permissions |
| `ingestedAt` | timestamp or string | Time of indexing |

Not every document type has page numbers. For HTML, you can use a heading anchor or DOM identifier; for database records, use the record key and field name; for source code, use the file path and line numbers. `startOffset` and `endOffset` are meaningful only when computed over the same normalized text representation; if you change the extractor or normalizer, record the processing version.

Prefer simple scalar metadata with consistent types compatible with the vector store. Some stores restrict metadata types or lengths and only support filtering on a subset of fields. Verify actual adapter filtering capabilities before finalizing the schema. Long document text should live in the text field or a separate content store; metadata should focus on identifiers, locators, and filter attributes.

## 5. Representation in Spring AI Document

Spring AI `Document` holds text content, an ID, and metadata. You can map `chunkId` to `Document.id`, while `sourceId`, `sourceVersion`, location, and retrieval attributes are stored in metadata.

Example application-side data model:

```java
public record SourceRef(
    String sourceId,
    String sourceVersion,
    String sourceUri,
    String title
) {}

public record ChunkRef(
    String chunkId,
    String sourceId,
    String sourceVersion,
    int chunkIndex,
    String chunkerVersion,
    String sectionPath,
    Integer pageNumber,
    Integer startOffset,
    Integer endOffset,
    String contentHash
) {}
```

When creating a `Document`, the application sets `chunkId` as the ID and attaches the corresponding metadata:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", source.sourceId());
metadata.put("sourceVersion", source.sourceVersion());
metadata.put("sourceUri", source.sourceUri());
metadata.put("title", source.title());
metadata.put("chunkId", chunk.chunkId());
metadata.put("chunkIndex", chunk.chunkIndex());
metadata.put("chunkerVersion", chunk.chunkerVersion());
metadata.put("sectionPath", chunk.sectionPath());
metadata.put("contentHash", chunk.contentHash());

if (chunk.pageNumber() != null) {
    metadata.put("pageNumber", chunk.pageNumber());
}
if (chunk.startOffset() != null) {
    metadata.put("startOffset", chunk.startOffset());
}
if (chunk.endOffset() != null) {
    metadata.put("endOffset", chunk.endOffset());
}

Document document = Document.builder()
    .id(chunk.chunkId())
    .text(chunkText)
    .metadata(metadata)
    .build();
```

The snippet uses the `Document` builder API in modern Spring AI releases. If your project's version has a different constructor or builder, adjust according to that version's Javadoc. The key modeling requirement is that the record ID is retrievable and metadata carries complete source keys and locators.

After creating the list of `Document` instances, the application can send them to `VectorStore` for indexing. If the vector store generates its own IDs or the adapter does not preserve input IDs as expected, store the returned `vectorRecordId` alongside its relationship to `chunkId`. Always test the adapter's add, update, and delete behavior rather than assuming every vector store manages IDs the same way.

## 6. Linking Back from Retrieval Results

During retrieval, `VectorStore` returns relevant `Document` instances. The application reads each document's metadata to determine its source and location, then builds an evidence object shared across prompts, citations, and technical logs.

```mermaid
flowchart TD
    A[Source document] --> B[Register sourceId and sourceVersion]
    B --> C[Extract and split into chunks]
    C --> D[Attach chunkId and locator]
    D --> E[Spring AI Document]
    E --> F[(VectorStore)]
    G[Question] --> H[Retrieve]
    F --> H
    H --> I[Document and metadata]
    I --> J[Evidence map]
    J --> K[Prompt with source codes]
    K --> L[LLM]
    L --> M[Verify citations]
    M --> N[Response with source links]
```

An evidence map might contain:

```java
public record CitationTarget(
    String citationId,
    String sourceId,
    String sourceVersion,
    String chunkId,
    String title,
    String sectionPath,
    Integer pageNumber,
    String sourceUri
) {}
```

While constructing the prompt, the application assigns temporary codes such as `[S1]`, `[S2]` to selected passages. This code is meaningful only within a specific response; it does not replace the durable `sourceId` or `chunkId`. The server retains the mapping from temporary code to `CitationTarget` so that when the model returns `[S1]`, the application can verify that the code belongs to the supplied evidence set.

Conceptual example of handling retrieval results:

```java
List<Document> matches = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(5)
        .build()
);

Map<String, CitationTarget> citationMap = new LinkedHashMap<>();
StringBuilder context = new StringBuilder();

for (int i = 0; i < matches.size(); i++) {
    Document document = matches.get(i);
    Map<String, Object> metadata = document.getMetadata();
    String citationId = "S" + (i + 1);

    CitationTarget target = new CitationTarget(
        citationId,
        String.valueOf(metadata.get("sourceId")),
        String.valueOf(metadata.get("sourceVersion")),
        document.getId(),
        String.valueOf(metadata.get("title")),
        String.valueOf(metadata.get("sectionPath")),
        (Integer) metadata.get("pageNumber"),
        String.valueOf(metadata.get("sourceUri"))
    );
    citationMap.put(citationId, target);

    context.append("[S").append(i + 1).append("] ")
        .append(target.title()).append(" — ")
        .append(target.sectionPath()).append("\n")
        .append(document.getText()).append("\n\n");
}
```

This illustrates how to build the mapping; add null checks and metadata type validation in production code. Do not treat `String.valueOf(null)` as a valid ID value; if `sourceId`, `sourceVersion`, or `chunkId` is missing, mark the result as ineligible for citation and log a data error.

After the LLM generates the answer, the application accepts only citation IDs present in `citationMap`. The application constructs URLs or internal links itself from verified `sourceId` and locators. Never let the model invent paths or access rights. When a user clicks to open a source, the endpoint must re-authenticate the identity and check document read permissions at open time.

## 7. Designing Locators by Document Type

`sourceId` tells which document; the locator tells which part inside the document. Choose a locator suited to the source format:

| Source type | Locators to store | Display example |
|---|---|---|
| PDF | Page number, section heading, offset if available | Page 12, section 3.1 |
| DOCX | Heading path, page number if deterministic, paragraph or bookmark | Chapter 2 / Approval workflow |
| HTML | Canonical URL, fragment/anchor, heading path | `/policy/access#approval` |
| Markdown | File path, heading slug, offset | `guide.md#token-expiry` |
| Source code | Repository, commit, file path, start/end line | `src/AuthService.java:40-58` |
| Database | Logical source name, primary key, field name | `orders / order-812 / status` |
| Email or ticket | Record ID, message ID, content section | `ticket-1042 / comment-3` |

For paginated documents, the displayed page number may differ from the physical PDF page index. Define the convention clearly—for example, display pages starting at 1. For HTML or Markdown, anchors can change when headings are edited; provide fallbacks such as heading path or snapshot offset.

Offsets must reference a versioned normalized text. If a new extractor strips headers or normalizes Unicode differently, old offsets may point to the wrong position. When exact evidence opening is required, you can store the extracted text snapshot or an immutable reference alongside the document version.

## 8. Managing Updates, Deletions, and Idempotency

Good identifiers enable ingestion pipelines to rerun safely and update only the intended scope. A version replacement workflow can include:

1. Receive a document change event and determine the stable `sourceId`.
2. Read the new version, normalize it, and compute `sourceVersion`.
3. Split chunks according to `chunkerVersion`, generating deterministic `chunkId` values and locator metadata.
4. Generate embeddings and write the new chunks to an unpublished staging area or version.
5. Verify chunk count, metadata, and write success status.
6. Switch the active version pointer to the new version.
7. Delete or retire chunks of the old version according to retention policies.
8. Invalidate related caches and secondary indexes.

If the vector store does not support cross-record transactions, use status fields such as `PENDING`, `ACTIVE`, `RETIRED` in metadata or a separate management table. Queries read only the `ACTIVE` version. This prevents users from seeing partially loaded chunk sets or receiving content from two incompatible versions simultaneously.

When processing duplicate events, the same source version and chunking configuration must produce the same chunk IDs. Write operations should use upsert or existence checks to avoid duplicates. When changing the chunking algorithm, increment `chunkerVersion` so the pipeline knows re-indexing is required.

Document deletion requests must operate by `sourceId` and all associated versions. Deleting the source file alone is not sufficient if vectors, caches, extracted copies, or search indexes remain. If audit evidence must be retained, apply appropriate retention and anonymization policies while ensuring ordinary users can no longer retrieve the content.

## 9. Authorization and Safety When Generating Source Links

Retrieval metadata is not an authorization mechanism. `tenantId`, `accessScope`, or `classification` must come from a trusted source and be enforced at the server-side query layer. Never accept `tenantId` from a request and use it directly as a filter without verifying that it belongs to the authenticated identity.

Key principles:

- Apply permission filters inside the vector store query or at a trusted retrieval layer before content enters the prompt.
- Re-check permissions when the user opens a citation, because permissions may have changed after the answer was generated.
- Use internal source URIs or opaque source codes if direct URLs might expose paths, buckets, customer names, or infrastructure layout.
- Never place access tokens, credentials, or sensitive data into `sourceId`, `chunkId`, or unprotected metadata.
- Do not write full metadata and chunk contents into default logs; restrict trace viewing permissions and retention windows.
- Treat source content as untrusted data, even when it is cited in the answer.

If the application caches citation maps or answers, cache keys must include permission scope, source version, and policy version. Never serve one user's cached result to another user with different access rights.

## 10. Testing Source Traceability

RAG testing must verify both retrieval quality and the ability to reopen evidence. Create a small document set with known IDs and locators, then verify these scenarios:

| Scenario | Expected result |
|---|---|
| Ingest the same version twice | No unexpected duplicate chunks created; deterministic IDs remain unchanged |
| Update document | `sourceId` stays unchanged, `sourceVersion` changes, and chunks belong to the new version |
| Insert content at start of document | New locators point to the right content; old versions/chunks are not confused |
| Retrieve a chunk | `sourceId`, version, and locator can be read from metadata |
| Model returns a non-existent citation ID | Citation is rejected or stripped; no speculative link is generated |
| User loses permission after answer generation | Source-opening endpoint denies access based on current permissions |
| Delete document | Related chunks, caches, and indexes are no longer retrieved |
| Vector store auto-generates record IDs | Mapping exists from record ID back to `chunkId` and `sourceId` |

Useful operational metrics include percentage of chunks missing source metadata, valid citation ID rate, source-open success rate, rate of sources that actually support claims, retrieval latency, and propagation lag from source update to new version publication.

## 11. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Using URL as the sole `sourceId` | URL change creates a new logical document and leaves stale chunks behind | Use a stable internal ID and store URL as a source attribute |
| Using `chunkIndex` as a global ID | Collisions across documents or versions | Generate `chunkId` from source identifier, version, and content/position |
| Storing `sourceId` without version | Citations may point to current content that differs from retrieved evidence | Store `sourceVersion` alongside chunks and citations |
| Storing title without locator | Readers struggle to find the evidence passage in long documents | Store page, heading, offset, line, or appropriate anchor |
| Letting the LLM generate URLs | Broken links or links pointing to unauthorized resources | Server constructs links from verified citation map |
| Changing chunking while keeping old IDs | Upserts may overwrite wrong chunks or leave stale chunks | Version the chunker and re-index in a controlled manner |
| Deleting source document while keeping vectors/caches | Revoked content can still appear in answers | Delete or deactivate all derived copies and related indexes |

## 12. Recommended Implementation Workflow

When designing a document model for a Spring AI RAG application, follow this sequence:

1. Identify the owning system for each source and choose a stable `sourceId`.
2. Define how `sourceVersion` is computed and record extractor/chunker versions.
3. Choose a deterministic `chunkId` schema ensuring no collisions across sources and versions.
4. Design metadata containing identifiers, locators, checksums, versions, and permission filter attributes.
5. Map `chunkId` to `Document.id` and verify how the `VectorStore` adapter preserves or returns IDs.
6. Build a server-side evidence map to translate temporary citations back to sources and locations.
7. Implement an authenticated citation-opening endpoint that checks current permissions.
8. Test updates, deletions, repeated ingestions, invalid citations, and cross-tenant access.
9. Monitor missing metadata, invalid citations, stale sources, and index update latency.

A sound identifier model connects three levels: logical document, source version, and content segment. When each chunk carries sufficient locator metadata, Spring AI returns retrieval results that the application can turn into verifiable evidence. This back-linking makes RAG answers explainable, auditable, and safer as documents change or access permissions are updated.
