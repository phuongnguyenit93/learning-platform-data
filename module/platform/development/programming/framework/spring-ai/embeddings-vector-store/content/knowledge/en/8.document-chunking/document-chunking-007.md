# Inheriting Metadata and Assigning Identifiers to Chunks After Splitting

When splitting a document into multiple chunks for embedding, each chunk must carry enough information to identify which document, version, and location it came from. At the same time, each chunk needs its own ID so the vector store can persist, retrieve, update, and delete the exact record.

In Spring AI, `Document` carries text content, an ID, and metadata. `TokenTextSplitter` or another splitter can turn a single `Document` into many smaller `Document` objects. After splitting, the application must inspect the output metadata and explicitly add the source, version, location, and chunking-rule fields required by the pipeline. For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, this step is essential so search results remain traceable, filters enforce the right scope, and the data lifecycle can be managed cleanly.

## 1. Why Does Each Chunk Need Its Own Metadata and ID?

Suppose a 30-page guide is split into 120 chunks. When the vector store retrieves chunk 45, the application must know which document, version, page or section, tenant, and chunking rule produced it. If metadata existed only on the initial `Document` and was not propagated to each chunk, that information is lost upon storage and retrieval.

IDs serve a separate role. The vector store must distinguish individual chunks even when many chunks belong to the same document. Using `sourceId` as the ID for all chunks causes ID collisions. Generating a new random ID on every run causes the same chunk to be treated as a brand-new record, complicating retries, synchronization, and deletion of stale data.

Two requirements must be met:

- **Inherited metadata:** every chunk carries the required source and access-control metadata from the parent document, plus chunk-specific metadata.
- **Deterministic IDs:** the same input and the same chunking-rule version produce the same chunk ID; different chunks receive different IDs.

## 2. Distinguishing sourceId, Parent Document ID, and chunkId

A pipeline can have three levels of identifiers:

| Identifier | Scope | Example | Purpose |
|---|---|---|---|
| `sourceId` | Business document or original file in the system | `handbook-2026` | Groups all versions and chunks back to a single source |
| `sourceDocumentId` | Document prior to splitting; may represent a file, page, or section | `handbook-2026-v3-page-17` | Traces back to the object passed into the splitter |
| `chunkId` / `Document.id` | A single segment after splitting | `a8f2...` | Uniquely identifies the vector record |

One source can have multiple versions; each version can be read into multiple `Document` instances; each `Document` can yield multiple chunks. Therefore, do not use a single ID field to represent all three levels.

```mermaid
flowchart TD
    S[Source ID: handbook-2026] --> V1[Version 2]
    S --> V2[Version 3]
    V2 --> D1[Source Document: page 17]
    V2 --> D2[Source Document: page 18]
    D1 --> C1[Chunk ID: c-001]
    D1 --> C2[Chunk ID: c-002]
    D2 --> C3[Chunk ID: c-003]
```

If a reader emits one `Document` per page, `sourceDocumentId` can represent the page. If a reader emits one `Document` for the entire file, this field represents the file/version prior to splitting. Standardize the meaning across your application and choose clear metadata names.

## 3. Designing Inherited Metadata

Metadata should hold the information required for provenance, filtering, authorization, and operations. You do not need to copy every field from a source catalog onto every chunk; store only the fields the retrieval pipeline uses regularly.

| Group | Suggested Fields | Purpose |
|---|---|---|
| Source | `sourceId`, `sourceDocumentId`, `sourceTitle`, `sourceUri` | Identify and display the source |
| Version | `sourceVersion`, `contentChecksum` | Distinguish old vs. new content and detect changes |
| Location | `pageNumber`, `section`, `startOffset`, `endOffset` | Point back to the exact spot in the document |
| Chunk | `chunkIndex`, `chunkCount`, `chunkingVersion` | Identify ordering and splitting rules |
| Embedding | `embeddingModel`, `embeddingDimensions` | Track the vector space in use |
| Authorization | `tenantId`, `visibility`, `classification` | Restrict retrieval scope |
| Operations | `ingestionId`, `createdAt`, `parserVersion` | Troubleshooting and reprocessing |

Metadata must be consistent in key names and data types. For instance, `pageNumber` should always be a 1-based integer; `sourceVersion` can be a version string or number, provided it is consistent; `tenantId` should be a stable ID string rather than a mutable display name.

With PGvector, metadata is commonly stored as JSON/JSONB. Include only serializable values supported by the adapter. Avoid stuffing arbitrary Java objects, large binary payloads, or fields not needed for filtering into metadata. Original files and detailed records can be managed in a source catalog or object storage.

Never place secrets such as API keys, passwords, access tokens, or short-lived signed URLs into metadata. Every chunk must retain `tenantId` and any required authorization attributes so filters apply consistently; however, metadata filters do not replace business-layer permission checks.

## 4. Is Metadata Automatically Inherited After Splitting?

Behavior depends on the splitter and library version. Some transformers preserve the input `Document`'s metadata, but applications should not rely on that assumption without verifying. Custom splitters, normalization steps, or intermediate mappers may construct new `Document` instances and drop metadata fields.

A safe workflow:

1. Read the `Document`'s metadata before splitting.
2. Run the splitter to obtain raw chunks.
3. Inspect each chunk's metadata.
4. Copy source metadata into the chunk's metadata.
5. Overwrite or add chunk-specific fields such as `chunkIndex`, `chunkCount`, and `chunkingVersion`.
6. Generate the chunk ID from agreed-upon identity components.
7. Validate outputs before calling `VectorStore.add(...)`.

When combining metadata, start from the source document's metadata, then merge metadata produced by the splitter. Finally, reset application-managed keys such as `sourceId`, `sourceVersion`, `tenantId`, and `chunkIndex` to verified values to prevent unintended overwrites.

## 5. Example of Inheriting Metadata After TokenTextSplitter

The following example splits a source `Document`, copies metadata onto each chunk, and adds identifying fields. For simplicity, each call processes one source document; if a document spans multiple pages, pass `pageNumber` in each source document's metadata.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.HexFormat;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

public class MetadataAwareChunker {

    private final TokenTextSplitter splitter = new TokenTextSplitter();

    public List<Document> split(
            Document source,
            String sourceId,
            String sourceDocumentId,
            String sourceVersion,
            String chunkingVersion) {

        List<Document> rawChunks = splitter.apply(List.of(source));
        List<Document> chunks = new ArrayList<>(rawChunks.size());

        for (int index = 0; index < rawChunks.size(); index++) {
            Document rawChunk = rawChunks.get(index);

            Map<String, Object> metadata = new HashMap<>(source.getMetadata());
            metadata.putAll(rawChunk.getMetadata());

            // Application-managed source fields are re-applied after merging.
            metadata.put("sourceId", sourceId);
            metadata.put("sourceDocumentId", sourceDocumentId);
            metadata.put("sourceVersion", sourceVersion);
            metadata.put("chunkIndex", index);
            metadata.put("chunkCount", rawChunks.size());
            metadata.put("chunkingVersion", chunkingVersion);

            Object pageNumber = metadata.getOrDefault("pageNumber", "none");
            String contentHash = sha256(rawChunk.getText());
            metadata.put("contentHash", contentHash);
            String identity = canonicalIdentity(
                sourceId,
                sourceVersion,
                String.valueOf(pageNumber),
                chunkingVersion,
                Integer.toString(index),
                contentHash
            );

            String chunkId = sha256(identity);
            chunks.add(new Document(chunkId, rawChunk.getText(), metadata));
        }

        return List.copyOf(chunks);
    }

    private static String sha256(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    private static String canonicalIdentity(String... parts) {
        StringBuilder identity = new StringBuilder();
        for (String part : parts) {
            identity.append(part.length()).append(':').append(part);
        }
        return identity.toString();
    }
}
```

This example uses a `HashMap` to create a mutable copy rather than mutating the source document's metadata map directly. Metadata from the raw chunk is merged first; then application-managed source and chunk fields are set explicitly. `sourceDocumentId` is passed in as a stable identifier managed by the source catalog or ingestion job; do not use a random ID regenerated every time a `Document` is constructed. `canonicalIdentity` length-prefixes each component before its value so two different field combinations cannot produce the same concatenated string due to delimiter characters. `contentHash` is also stored in metadata to aid inspection and reconciliation.

`HexFormat` has been available since Java 17. If your project runs on an older Java version, convert the byte array to a hex string using an equivalent helper. Verify the `Document(id, text, metadata)` constructor and splitter API against your project's Spring AI version.

## 6. Designing Stable Chunk IDs

Stable IDs allow the same input to be recognized consistently across re-runs. An identity formula might combine:

```text
chunkId = SHA-256(
  sourceId
  + sourceVersion
  + pageNumber/section
  + chunkingVersion
  + chunkIndex
  + contentHash
)
```

Each component plays a distinct role:

- `sourceId`: separates data from two different documents even if their text is identical.
- `sourceVersion`: distinguishes updates to the source content.
- `pageNumber` or `section`: prevents collisions when chunk indexes reset per page/section.
- `chunkingVersion`: distinguishes chunking configurations or algorithms.
- `chunkIndex`: distinguishes two chunks with identical text within the same scope.
- `contentHash`: ensures the ID changes when chunk content changes even if all other location fields stay the same.

The code above yields deterministic IDs for the same source, version, location, chunking configuration, index, and content. If the source text or splitting rules change, the ID changes. This is desirable behavior when re-indexing a new version.

Avoid `UUID.randomUUID()` if you want idempotent retries: every run generates a new ID and risks creating duplicate records. Random UUIDs can still work if the system maintains an ID mapping registry and manages retries separately.

### Index-Based vs. Content-Based IDs?

IDs containing `chunkIndex` are simple to implement and distinguish duplicate text chunks. However, inserting a paragraph near the start of a document shifts indexes for all subsequent chunks, producing many new IDs. IDs based purely on content hashes keep IDs stable when a chunk moves, yet two identical chunks in the same document would collide.

Choose based on your requirements:

| Strategy | Advantage | Trade-off |
|---|---|---|
| `sourceId + version + index` | Simple, deterministic, and distinguishes positions | ID changes when chunk order shifts |
| `sourceId + version + contentHash` | Preserves ID when a chunk moves with unchanged text | Identical chunks require an occurrence/position suffix |
| `sourceId + version + section + offset + contentHash` | Adds location details for provenance | Offsets change if preceding content is edited |
| Random ID + registry | Flexible with custom ID management workflows | Must persist mappings and handle idempotency outside the splitter |

For versioned document ingestion, `sourceId + sourceVersion + chunkingVersion + chunkIndex + contentHash` is an easy-to-control starting point. For systems needing stable IDs across minor edits, consider anchoring on heading/section, offset, or content fingerprints while checking for collisions.

## 7. Chunking Version as Part of Identity

Whenever you change chunk size, overlap, tokenizer, heading-preservation rules, or structural splitting algorithms, the resulting chunks may change even if the source file stays the same. Always record `chunkingVersion` or a configuration fingerprint.

Example metadata:

```java
metadata.put("chunkingVersion", "token-800-overlap-100-v2");
metadata.put("chunkSize", 800);
metadata.put("chunkOverlap", 100);
metadata.put("splitter", "TokenTextSplitter");
```

These numbers illustrate one configuration. Record the exact values actually running in your splitter. If you alter the configuration while keeping `chunkingVersion` unchanged, IDs may fail to reflect the new split and stale data becomes hard to separate. You can store both a human-readable version and a configuration hash for exact checks.

Similarly, when changing the embedding model or vector dimensionality, record `embeddingModel` and `embeddingDimensions` in metadata or the source catalog. Changing embedding models generally requires regenerating vectors; never mix incompatible vectors in the same search space.

## 8. Validating Metadata Before Writing to VectorStore

Before calling `vectorStore.add(chunks)`, verify key data invariants:

- Every chunk has a non-empty `Document.id` that is unique within the batch.
- Every chunk has `sourceId`, `sourceVersion`, and `chunkingVersion`.
- `chunkIndex` is within valid bounds and `chunkCount` matches the batch/splitting scope.
- Location metadata such as `pageNumber`, `section`, and `startOffset` is preserved when present in the source.
- Authorization metadata such as `tenantId` was not dropped during splitting.
- Chunk text is non-empty and within the embedding model's limits.
- Metadata is serializable as required by the vector store.

Minimal validation example:

```java
public void validateChunks(List<Document> chunks) {
    Set<String> ids = new HashSet<>();

    for (Document chunk : chunks) {
        if (chunk.getId() == null || chunk.getId().isBlank()) {
            throw new IllegalArgumentException("Chunk ID is required");
        }
        if (!ids.add(chunk.getId())) {
            throw new IllegalArgumentException("Duplicate chunk ID: " + chunk.getId());
        }
        if (chunk.getText() == null || chunk.getText().isBlank()) {
            throw new IllegalArgumentException("Chunk text is empty: " + chunk.getId());
        }

        Map<String, Object> metadata = chunk.getMetadata();
        for (String required : List.of(
                "sourceId", "sourceVersion", "chunkIndex", "chunkingVersion")) {
            if (!metadata.containsKey(required) || metadata.get(required) == null) {
                throw new IllegalArgumentException(
                    "Missing metadata " + required + " in " + chunk.getId()
                );
            }
        }
    }
}
```

This snippet requires importing `Set`, `HashSet`, and the other types used. Depending on source type, you may also require `pageNumber`, `tenantId`, or `sourceDocumentId`. Define metadata schemas per document type instead of enforcing a required field that does not fit every source.

Call `VectorStore.add` only after validation passes:

```java
validateChunks(chunks);
vectorStore.add(chunks);
```

Do not inspect only the first chunk or assume every chunk shares identical metadata. A defect in a single chunk can break filters, citations, or authorization for part of your dataset.

## 9. Inherited Metadata for Filtering and Authorization

Metadata does more than display sources. Fields such as `tenantId`, `documentType`, `visibility`, or `classification` can be used in `SearchRequest` to restrict the result set.

```java
SearchRequest request = SearchRequest.builder()
    .query("Service deployment procedure")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a' && documentType == 'guide'")
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Filter expressions must be constructed from server-verified context. If `tenantId` is dropped during splitting, chunks may fail to match filters; if assigned the wrong tenant, data could leak across boundaries. Consequently, checking authorization metadata is a mandatory step when preparing chunks.

Metadata filters do not replace ACLs on their own. The backend must still verify read permissions on the source document before returning excerpts or generating links. In multi-tenant systems, never let clients submit arbitrary filter expressions directly.

## 10. Updating, Retrying, and Deleting Chunks by ID

Deterministic IDs ensure retries of the same version produce identical IDs, but they do not guarantee that `add` behaves as an upsert. Behavior when an ID already exists depends on the specific vector store and adapter. Read your adapter's documentation and design an explicit update flow.

A version replacement workflow might look like this:

1. Create a new `sourceVersion` and regenerate chunks with the corresponding `chunkingVersion`.
2. Validate metadata and IDs for all chunks.
3. Load the new chunks into the vector store.
4. Verify record counts and test queries against representative content.
5. Switch the source catalog to the newly published version.
6. Delete the old version's chunk IDs using the adapter's supported delete API.

To avoid retrieval gaps, load and verify the new version before switching the published status. During transition, filters should restrict results to the authorized published version.

During retries, stable IDs help recognize identical chunks. Still, handle cases where a batch partially succeeds, a request times out after the database commits, or an adapter lacks upsert support. Record processed IDs and use appropriate delete/replace operations to prevent duplicate records.

## 11. Testing Metadata Inheritance and Chunk Identity

Test chunk properties rather than checking only result counts:

| Case | Expected Outcome |
|---|---|
| Split a source document with metadata | Every chunk retains `sourceId`, `sourceVersion`, and `tenantId` |
| One source document yields multiple chunks | Each chunk has a distinct ID and its own `chunkIndex` |
| Re-run with identical input and config | Chunks have identical IDs and matching metadata |
| Chunk content changes | `contentHash` changes and a new ID is generated |
| Source version increments | New version chunk IDs differ from old version IDs |
| Chunking version changes | IDs reflect the new splitting configuration |
| Chunks with identical text | IDs remain distinct due to index or occurrence |
| Missing required metadata field | Validation blocks before calling `VectorStore.add` |
| Search with tenant filter | Only chunks with matching tenant metadata are returned |

For stored data, run reconciliation checks counting chunks by `sourceId` and `sourceVersion`, scanning for duplicate IDs, detecting missing metadata, and comparing expected versus actual chunk counts. These checks are especially helpful after changing splitters or re-running ingestion.

## 12. Common Pitfalls

| Symptom | Possible Cause | Fix |
|---|---|---|
| Chunks lack `sourceId` | Splitter or mapper constructs new `Document` instances without copying metadata | Merge source metadata into every chunk after splitting |
| Multiple chunks share the same ID | Using `sourceId` as chunk ID | Generate unique IDs from source/version/location/content |
| Retries create duplicate records | Generating random UUIDs on every run | Use deterministic IDs or an ID registry and handle upserts explicitly |
| Many IDs change after editing the start of a document | IDs depend on `chunkIndex` | Consider anchoring on section, offset, or content fingerprints |
| Filters return missing results | Filter metadata was not inherited or has wrong data type | Inspect per-chunk metadata and enforce metadata schemas |
| Another tenant's chunk appears | Tenant metadata misassigned or server-side filter not applied | Verify tenant server-side, validate metadata, and enforce ACLs |
| Failed to delete old chunks | Chunk ID list not tracked or assuming `add` is upsert | Persist source-version-chunk mappings and use the adapter's delete API |
| Old and new chunks appear together | Published version not switched or version filter omitted | Manage version state and filter by active version |

## 13. Key Takeaways

- `sourceId`, `sourceDocumentId`, and `chunkId` represent three distinct identifier levels.
- Verify actual metadata after splitting; explicitly copy source metadata onto every chunk.
- Every chunk needs a distinct ID derived deterministically from source, version, location, chunking configuration, and content.
- Record `chunkingVersion` to distinguish runs produced under different splitting settings.
- Validate IDs, source metadata, tenant metadata, and content before calling `VectorStore.add(...)`.
- Stable IDs assist retries, but do not automatically guarantee that an adapter performs upserts.
- When updating or deleting, track the full set of chunk IDs per source and version.

When metadata is inherited completely and chunk IDs are designed consistently, Spring AI can store, search, cite, update, and delete individual passages while preserving full lineage back to the source document.
