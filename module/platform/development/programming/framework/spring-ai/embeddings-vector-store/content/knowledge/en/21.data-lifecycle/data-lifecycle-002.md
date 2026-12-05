# Detecting Source Changes Using Identifiers, Timestamps, and Content Hashes

A RAG system often re-ingests documents on a schedule or when a source emits update events. If every run reads, chunks, and generates embeddings for the entire corpus, embedding costs, ingestion time, and load on the vector store rise rapidly. Conversely, relying solely on file modification timestamps can cause the system to miss changed content or trigger unnecessary re-embeddings.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, change detection needs to combine three signals: stable identifiers to know which source is being tracked, timestamps/versions to know how the source reports its own changes, and content hashes to confirm whether the actual data differs. Combined with fingerprints of the parser, chunker, and embedding model, the application can decide precisely which parts need to be re-read, re-chunked, re-embedded, metadata-updated, or deleted from `VectorStore`.

## 1. Why Detect Changes Before Generating Embeddings?

Embedding is more expensive than comparing metadata or computing SHA-256 over downloaded content. With a corpus of hundreds of thousands of chunks, re-embedding everything just because one file changed increases API costs, processing time, and write load on the vector database.

An incremental pipeline needs to answer these questions:

- Is this the same source document the system already knows about?
- Does the source have a new revision, ETag, or modification timestamp?
- Did the raw bytes change, or did only source metadata change?
- Did the parsed text content change?
- Did the chunking rules or embedding profile change?
- Which chunks remain valid, and which need to be added, replaced, or deleted?

No single signal answers all of these questions. IDs establish identity; timestamps and revisions support fast detection; content hashes confirm content changes; chunker/embedding fingerprints determine whether processing results are still compatible.

## 2. Distinguishing Source Identifier from Source Path

`sourceId` is the stable logical identifier of a document in the ingestion system. `sourceUri` is the current location used to download or open the document. These two fields serve different purposes.

For example:

| Field | Example Value | Role |
|---|---|---|
| `sourceId` | `hr-leave-policy-001` | Logical identifier that stays unchanged when a file moves |
| `sourceUri` | `s3://company-docs/hr/leave-policy.pdf` | Address to fetch the current content |
| `sourceRevision` | `rev-42` | Revision provided by the source system |
| `sourceModifiedAt` | `2026-11-27T09:30:00Z` | Time the source reports the content was modified |
| `observedAt` | `2026-11-28T02:00:00Z` | Time ingestion inspected the source |

You should not derive `sourceId` solely from a URL if the URL can change when renaming a file, switching buckets, or moving a document. When the URL changes but the document remains the same entity, the system should keep `sourceId` and update `sourceUri`.

Conversely, two different documents must never share a `sourceId`, even if they have the same filename or identical content. If two independent sources point to identical content, you can additionally use `contentHash` to detect duplicates while keeping each source's identity and access permissions separate.

## 3. Timestamps, Revisions, and ETags as Fast Detection Signals

Data sources can provide several kinds of version information:

- **Revision/version:** version number or revision code managed by the source system.
- **Last-Modified/updatedAt:** timestamp when the source reports its latest update.
- **ETag:** validator representing a resource version in HTTP or storage APIs.
- **ObservedAt:** timestamp when the ingestion application observed the source state.

For example, with HTTP, a client can send `If-None-Match` with the stored ETag. If the server returns `304 Not Modified`, the application can skip downloading and processing the content. If the server returns new content with a new ETag, the application downloads it and computes hashes to verify.

Timestamps are useful for prioritizing which sources to inspect, but should not be the sole proof that content is unchanged:

- Some filesystems only store modification times with one-second precision.
- Files can be copied or restored while preserving old timestamps.
- Clocks between the source system and ingestion can drift.
- Content may change without the source system updating metadata properly.
- Timestamps can change from a re-save operation even when content did not change.

Therefore, use revision or ETag as an optimization signal on the fetch path; use content hashes to confirm downloaded content. `observedAt` must be recorded by ingestion itself and must not be confused with `sourceModifiedAt`.

## 4. Using SHA-256 to Identify Content

SHA-256 is a cryptographic hash function that produces a fixed-size 256-bit digest from any input. Given identical input bytes, the digest is identical; changing part of the content typically produces a different digest. SHA-256 can be used to detect whether a source or chunk has changed without comparing full text strings in the database.

At least three hash types should be distinguished:

| Hash | Input Data | Purpose |
|---|---|---|
| `rawContentHash` | Raw bytes fetched from the source | Detect whether the actual file/object changed |
| `extractedTextHash` | Text after parsing and normalization | Detect whether content meaningful to embedding changed |
| `chunkHash` | Text of each chunk after chunking | Identify which chunks actually need re-embedding |

You can add `metadataHash` to detect changes in source attributes such as tenant, ACL, publication status, or effective date. Do not fold all metadata fields into the content hash if you want to distinguish metadata updates from content updates.

### Computing SHA-256 for Source Bytes in Java

`MessageDigest` in Java provides the API for hash functions such as SHA-256. For large files, read using a buffer instead of loading all bytes into memory:

```java
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ContentHasher {

    private ContentHasher() {}

    public static String sha256(InputStream input)
            throws IOException, NoSuchAlgorithmException {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        byte[] buffer = new byte[8192];
        int bytesRead;

        while ((bytesRead = input.read(buffer)) != -1) {
            digest.update(buffer, 0, bytesRead);
        }

        return HexFormat.of().formatHex(digest.digest());
    }
}
```

The method above returns a 64-character hex string. The `InputStream` is managed by the caller; if opening a file directly, use try-with-resources to close the stream after computing the hash.

### Computing Hashes for Extracted Text

Raw byte hashes and parsed text hashes serve different purposes. For example, a PDF file might change internal metadata or compression without changing its extracted text. When you only care about embeddings, `extractedTextHash` helps avoid re-embedding when the parser's output text remains identical.

```java
import java.nio.charset.StandardCharsets;
import java.text.Normalizer;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public static String hashExtractedText(String text)
        throws NoSuchAlgorithmException {
    String canonicalText = Normalizer.normalize(text, Normalizer.Form.NFC)
        .replace("\r\n", "\n")
        .replace('\r', '\n');

    byte[] bytes = canonicalText.getBytes(StandardCharsets.UTF_8);
    byte[] hash = MessageDigest.getInstance("SHA-256").digest(bytes);
    return HexFormat.of().formatHex(hash);
}
```

Normalization must be clearly defined and kept stable across versions. The example above only normalizes Unicode NFC and line endings; it does not strip punctuation, alter letter casing, or collapse whitespace. Do not strip information that can affect meaning, especially in code, tables, and legal documents. If you change canonicalization rules, increment the corresponding fingerprint version.

## 5. Fingerprints for Parser, Chunker, and Embedding Model

Unchanged content does not guarantee that current vectors are still valid. Processing output also depends on parser, chunker, and embedding model configuration.

Store separate fingerprints:

| Fingerprint | Components to Include | When Changed |
|---|---|---|
| `parserFingerprint` | Parser name/version, OCR version, extraction options, normalization version | Source may need to be re-parsed |
| `chunkerFingerprint` | Chunker name/version, size, overlap, separators, heading/table/code rules | Need to re-chunk and reconcile old chunks |
| `embeddingFingerprint` | Provider, model ID/version, dimensions, input formatting, normalization | Need to generate new embeddings for affected chunks |
| `metadataSchemaVersion` | Field names, data types, and metadata rules | May need to update metadata or indexes/filters |

For example, `embeddingFingerprint` can be computed from a canonical configuration string:

```text
provider=openai
model=text-embedding-model-x
modelRevision=2026-10
dimensions=1536
inputTemplate=plain-text-v2
```

Then hash this canonical string into a fingerprint. Do not store only the model name if the provider can update the underlying model without changing its name; store the revision or snapshot date if the provider exposes one.

## 6. Deciding Whether Reprocessing Is Required

Combine identity, timestamp, revision, hashes, and fingerprints to classify changes:

| Condition | Classification | Action |
|---|---|---|
| `sourceId` does not exist yet | New source | Fetch, parse, chunk, embed, and write new records |
| Revision/ETag and raw hash unchanged | Unchanged | Skip content processing; update `observedAt` if needed |
| Raw hash changed, extracted text hash unchanged | Source representation changed | Update raw hash/timestamp; no need to re-embed text |
| Extracted text hash changed | Content changed | Re-chunk, compare chunk hashes, and embed only differing chunks |
| Metadata hash changed, content hash unchanged | Metadata changed | Update metadata/ACL per backend capability; no new embeddings |
| Chunker fingerprint changed | Splitting rules changed | Re-chunk the entire source and reconcile chunk IDs |
| Embedding fingerprint changed | Vector space changed | Re-embed all chunks belonging to the new profile |
| Source deleted or access revoked | Source no longer valid | Tombstone, stop serving, and delete associated chunks |

Timestamps can help skip downloading if the source supports reliable conditional requests. Once new content is downloaded, however, hashes are how you confirm the data actually changed. Never use a newer timestamp alone to conclude that re-embedding is required.

## 7. Manifest as the Source State Ledger

Do not use the vector store as the sole place to manage ingestion state. Vector stores are optimized for storing vectors and searching; the pipeline needs a separate manifest or source catalog to record revisions, hashes, fingerprints, generations, and processing status.

Minimal relational schema example:

```sql
CREATE TABLE source_manifest (
    source_id text PRIMARY KEY,
    source_uri text NOT NULL,
    source_revision text,
    source_modified_at timestamptz,
    observed_at timestamptz NOT NULL,
    raw_content_hash char(64),
    extracted_text_hash char(64),
    parser_fingerprint char(64),
    chunker_fingerprint char(64),
    embedding_fingerprint char(64),
    metadata_schema_version text,
    metadata_hash char(64),
    active_generation_id text,
    status text NOT NULL,
    last_error text
);

CREATE TABLE chunk_manifest (
    source_id text NOT NULL REFERENCES source_manifest(source_id),
    generation_id text NOT NULL,
    chunk_key text NOT NULL,
    chunk_id text NOT NULL,
    chunk_hash char(64) NOT NULL,
    chunk_ordinal integer NOT NULL,
    status text NOT NULL,
    PRIMARY KEY (source_id, generation_id, chunk_key),
    UNIQUE (generation_id, chunk_id)
);
```

`source_manifest` stores the overall state of the source; `chunk_manifest` stores the chunk list for each generation. The schema can be extended to record retry counts, lease owner, ingestion job ID, model profile, or deletion time. The manifest should reside in the application's transactional database so status updates and concurrency locks can be updated reliably.

When writing the manifest, PostgreSQL supports `INSERT ... ON CONFLICT DO UPDATE` to insert or update a record by unique key. This is an atomic upsert at the single-statement level when using an appropriate unique constraint; it does not turn the entire pipeline of fetching, embedding, and writing vectors into a single transaction.

## 8. Generating Stable IDs for Chunks

A chunk's ID should remain stable across runs if the chunk still represents the same unit of content. You can build `chunkKey` from `sourceId` and a logical anchor such as heading path, page range, or block ID provided by the parser. `chunkKey` is the logical identity of the passage; `chunkId` is the physical ID the vector store uses to identify a document.

If updating in place only, `chunkId` can be derived directly from `chunkKey`. If using generation cutover and keeping both old and new versions simultaneously, the physical ID must include `generationId`, otherwise the two versions will collide on the same ID in the vector store.

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

String chunkKey = sourceId + "|" + headingPath + "|" + blockId;

// Use this key for in-place updates without keeping two generations in parallel.
String stableChunkId = UUID.nameUUIDFromBytes(
    chunkKey.getBytes(StandardCharsets.UTF_8)
).toString();

// Use a generation-scoped ID if blue-green cutover is needed.
String generationScopedKey = chunkKey + "|generation=" + generationId;
String generationChunkId = UUID.nameUUIDFromBytes(
    generationScopedKey.getBytes(StandardCharsets.UTF_8)
).toString();
```

With PGvector defaulting to UUID for the ID column, a deterministic UUID derived from a stable key ensures the same chunk within the same generation gets the same ID across ingestion runs. If the backend supports text IDs, you can use `chunkKey` directly or a hash of the key. The ID type must be compatible with the vector store in use.

Do not use `chunkHash` alone as the ID if you want to update the same chunk in place. When content changes, the hash changes and a new ID is created, leaving the old chunk behind unless there is a reconciliation delete step. Separate them:

- `chunkId`/`chunkKey`: logical identity of the content location.
- `chunkHash`: fingerprint of the current content at that location.

In the manifest, keep `chunkKey` stable across generations and store a separate physical `chunkId` per generation. That is why the example schema uses the unique constraint `(generation_id, chunk_id)`; the vector store ID must be unique within the index and can be derived from `sourceId + generationId + chunkKey`.

If the chunker splits by ordinal, `sourceId + chunkerVersion + ordinal` is simple, but inserting content at the start of a document can cascade ID changes to every subsequent chunk. Anchoring by heading, block ID, or stable page/section usually preserves IDs better. When chunking rules change substantially, create a new generation instead of forcing old IDs to match at all costs.

## 9. Comparing Chunk-Level Hashes to Reduce Embedding

After detecting that `extractedTextHash` changed, not every chunk necessarily needs re-embedding. You can re-chunk the document and compare `chunkHash` by `chunkKey`:

1. Chunk key still exists and hash is unchanged: keep the existing vector.
2. Chunk key still exists and hash changed: generate a new embedding and replace content/vector per the update strategy.
3. New chunk key: generate an embedding and write a new record.
4. Chunk key no longer in the new manifest: mark stale and delete after the new generation is verified.

For example:

| Chunk Key | Old Hash | New Hash | Decision |
|---|---|---|---|
| `policy/eligibility` | `a91...` | `a91...` | Do not re-embed |
| `policy/approval` | `b42...` | `c77...` | Re-embed |
| `policy/payment` | — | `d13...` | Add new |
| `policy/legacy-note` | `e21...` | — | Delete after cutover |

As a result, a small edit in a document only triggers embeddings for the chunks that actually differ, provided the parser and chunker maintain stable boundaries.

## 10. Metadata-Only Updates vs. Content Updates

Content changes and metadata changes must be handled differently:

- If `contentHash` is unchanged while `tenantId`, `visibility`, `status`, or ACL changes, vectors do not need recomputing.
- If text changes, a new embedding must be generated for the modified chunk.
- If `sourceUri` changes while `sourceId` and content remain unchanged, update provenance only.
- If `sourceModifiedAt` changes while hashes stay unchanged, update the timestamp in the manifest and optionally document metadata.

Spring AI `VectorStore` provides `add`, `delete`, and in current versions `upsert` for `EmbeddedDocument` with caller-supplied vectors. `add(List<Document>)` typically generates embeddings automatically, whereas `upsert` writes caller-supplied vectors and performs replace-by-ID on supporting backends. The behavior of `add` on duplicate IDs depends on the implementation; do not assume every backend upserts.

If you only need to update metadata and the backend lacks a dedicated metadata update API, the application may need to read/rewrite the record by ID or use a native client. If content changed and requires a new embedding, you can delete the old ID and `add` the new document, or generate the embedding yourself and use `upsert` if the backend supports it. A delete followed by an add is not atomic by default; plan to avoid retrieval gaps.

## 11. Generation Replacement to Avoid Half-Old, Half-New States

For multi-chunk documents, deleting the old version before writing the new one can cause queries to miss the document during ingestion. Overwriting chunks one by one can also leave a partial state if a batch fails.

A safer approach is using generations:

1. Read the source's current `activeGenerationId`.
2. Create `newGenerationId` and write all new chunks with the new generation metadata.
3. Verify chunk count, hashes, metadata, and sample queries.
4. Within a source catalog transaction, switch the active pointer to the new generation if the source revision is still the revision that was processed.
5. Queries always filter by the active generation.
6. Delete the old generation after a retention period or once you are sure no requests still use it.

```mermaid
flowchart TD
    A[Read source revision and active generation] --> B[Fetch, hash, parse, chunk]
    B --> C[Compare chunk hashes]
    C --> D[Write new generation]
    D --> E[Verify count, metadata, and retrieval]
    E --> F{Source revision still current?}
    F -->|Yes| G[Switch active generation]
    F -->|No| H[Discard new generation / retry]
    G --> I[Queries read only active generation]
    I --> J[Clean up old generation]
```

The `generationId` metadata must be added to every chunk. At query time, the application retrieves the active generation from the manifest and combines this filter with tenant/ACL filters. Do not allow clients to pass arbitrary generation IDs.

Example of creating a `Document` with a generation-scoped ID and storing fingerprints in metadata:

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

Document chunk = new Document(
    generationChunkId,
    chunkText,
    Map.of(
        "sourceId", sourceId,
        "sourceRevision", sourceRevision,
        "generationId", generationId,
        "chunkKey", chunkKey,
        "chunkHash", chunkHash,
        "chunkerFingerprint", chunkerFingerprint,
        "embeddingFingerprint", embeddingFingerprint
    )
);

// add() asks the store to generate embeddings from text.
vectorStore.add(List.of(chunk));
```

After the new generation is verified and the active pointer has switched, fetch the old generation's `chunkId` list from the manifest and delete by ID:

```java
vectorStore.delete(staleChunkIds);
```

This example assumes `staleChunkIds` contains only IDs belonging to the right source and generation to clean up. Do not build a deletion list using a broad filter if the index is shared across multiple sources or tenants.

Generation cutover temporarily requires extra storage because old and new versions coexist. In return, the application can verify the new version before publishing and roll back by switching the active pointer back to the previous generation if errors occur.

## 12. Handling Deleted Sources or Revoked Access

If a source is no longer available, do not immediately treat a single HTTP error or timeout as a deletion event. Distinguish between them:

- `404` confirms the source does not exist per the source system's contract.
- `403` or an ACL change may mean the application no longer has read permission.
- Timeout, DNS, or network errors only indicate the check attempt failed.
- A scan missing a source could be due to pagination or synchronization glitches.

For confirmed deletion events, write a tombstone in the manifest, exclude the source from queries immediately per security policy, and then delete chunks by ID. For ACL changes, update metadata filters or delete vectors that are no longer permitted. If physical deletion takes time, have a mechanism to block retrieval during the interim; never let revoked content continue appearing in RAG.

## 13. Retries, Batches, and Concurrency Handling

A `VectorStore.add` batch can fail after the backend has already written part of the data. Retries must rely on stable IDs and actual backend semantics. `VectorStore.upsert` in Spring AI 2.1 replaces by ID on supporting implementations, though not every backend implements it; verify before using.

Operational principles:

- Use an ingestion job ID and source revision to identify the run.
- Lock or lease by `sourceId` to prevent two workers from processing the same source concurrently.
- Use an optimistic check: publish a generation only if the source revision still equals the processed revision.
- Retry with the same chunk IDs after ambiguous errors; never generate new random IDs on each retry.
- Persist batch status and checkpoints to know which parts have been verified.
- Bound batch sizes by token limits, rate limits, and backend capacity.
- Do not mark a manifest `ACTIVE` before vectors and metadata are verified.

A simple state machine:

| Status | Meaning |
|---|---|
| `DISCOVERED` | Source needing inspection was found |
| `FETCHED` | Source bytes fetched and metadata retrieved |
| `UNCHANGED` | Hashes/fingerprints unchanged, no content processing needed |
| `PROCESSING` | Parsing, chunking, and writing vectors |
| `VERIFIED` | New data verified in the vector store |
| `ACTIVE` | New generation published |
| `FAILED` | Processing failed, eligible for retry |
| `TOMBSTONED` | Source deleted or access revoked |
| `PURGED` | Associated chunks deleted |

## 14. Example Change Classification in Java

You can separate change detection logic from vector writing using an explicit result type:

```java
public enum ChangeKind {
    NEW_SOURCE,
    UNCHANGED,
    RAW_ONLY_CHANGED,
    METADATA_ONLY_CHANGED,
    CONTENT_CHANGED,
    PARSER_CHANGED,
    CHUNKER_CHANGED,
    EMBEDDING_PROFILE_CHANGED,
    SOURCE_DELETED
}

public record SourceFingerprint(
    String sourceId,
    String sourceRevision,
    String rawContentHash,
    String extractedTextHash,
    String metadataHash,
    String parserFingerprint,
    String chunkerFingerprint,
    String embeddingFingerprint
) {}

public static ChangeKind classify(
        SourceFingerprint previous,
        SourceFingerprint current) {

    if (previous == null) {
        return ChangeKind.NEW_SOURCE;
    }

    if (!previous.embeddingFingerprint().equals(current.embeddingFingerprint())) {
        return ChangeKind.EMBEDDING_PROFILE_CHANGED;
    }

    if (!previous.parserFingerprint().equals(current.parserFingerprint())) {
        return ChangeKind.PARSER_CHANGED;
    }

    if (!previous.chunkerFingerprint().equals(current.chunkerFingerprint())) {
        return ChangeKind.CHUNKER_CHANGED;
    }

    if (!previous.extractedTextHash().equals(current.extractedTextHash())) {
        return ChangeKind.CONTENT_CHANGED;
    }

    if (!previous.metadataHash().equals(current.metadataHash())) {
        return ChangeKind.METADATA_ONLY_CHANGED;
    }

    if (!previous.rawContentHash().equals(current.rawContentHash())) {
        return ChangeKind.RAW_ONLY_CHANGED;
    }

    return ChangeKind.UNCHANGED;
}
```

This example illustrates priority order. In production code, handle nulls, revisions, source deletion, and cases where legacy data lacks fingerprints. When the parser fingerprint changes, re-parse the source first and then compare the extracted text hash; only chunks whose content actually changed need re-embedding if the chunker and embedding profile remain the same.

## 15. End-to-End Incremental Ingestion Flow

A workflow can be organized as follows:

1. **Discover:** retrieve the list of source IDs and URIs from the source system.
2. **Check version:** read revision, ETag, and timestamp; use conditional requests if the source supports them.
3. **Fetch:** download source bytes when needed and compute `rawContentHash`.
4. **Parse:** extract text, normalize per the parser version, and compute `extractedTextHash`.
5. **Classify:** compare fingerprints with the current manifest to decide the action.
6. **Chunk:** if needed, split content and compute `chunkHash` for each chunk.
7. **Diff:** compare chunk keys/hashes to determine keep, add, replace, and delete sets.
8. **Write:** generate embeddings for new/changed chunks and write in batches with stable IDs.
9. **Verify:** check counts, IDs, metadata, and sample retrieval.
10. **Publish:** update active generation and fingerprints in the manifest.
11. **Cleanup:** delete old chunks/generations after cutover and retention.
12. **Observe:** record metrics, errors, embedding costs, skipped chunks, and updated chunks.

The key point is that hash comparison happens before calling the embedding provider. If the source is unchanged, the pipeline does not need to generate new vectors. If only one chunk changed, the remaining chunks can keep their existing vectors.

## 16. Testing Change Detection

Write test cases covering both change signals and processing decisions:

| Scenario | Expected Outcome |
|---|---|
| Same source ID, revision/hash unchanged | No re-parse/re-chunk/re-embed |
| Timestamp changed but raw hash unchanged | Update observed/source timestamp; no re-embed |
| Raw hash changed, extracted text hash unchanged | No re-embed; update provenance |
| Extracted text hash changed in one section | Re-embed only chunks with changed hashes |
| Parser fingerprint changed | Re-parse source, then compare extracted text hash |
| Metadata/ACL changed, content hash unchanged | Update metadata and verify access permissions |
| Chunker fingerprint changed | Create new chunk generation and reconcile stale chunks |
| Embedding fingerprint changed | Re-embed all chunks under the new profile |
| Source URI changed while source ID stays same | Update URI; preserve logical identity |
| Confirmed source deletion | Tombstone, block retrieval, and purge chunks |
| Mid-batch timeout | Retry using stable IDs without creating unintended duplicates |
| Two workers process the same source | Lease/version check prevents publishing stale results |
| ACL revoked during ingestion | New generation is not published if authorization is no longer valid |

Also measure embedding call count, tokens, unchanged/changed/added/removed chunk counts, parse/chunk/embed/write durations, and retry counts. These metrics show whether hash-based incremental ingestion actually reduces costs.

## 17. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Comparing timestamps only | Misses changes or reprocesses unnecessarily | Use revision/ETag as hints and hashes for confirmation |
| Using URL as source ID | Moving a file creates a new source and duplicate vectors | Separate source identity from source URI |
| Hashing metadata into the content hash | ACL changes trigger re-embedding even when text is unchanged | Separate content hash and metadata hash |
| Hashing only the whole document | A minor edit re-embeds every chunk | Hash per chunk and diff by chunk key |
| Using chunk hash as the sole ID | Content changes create new IDs, easily leaving old chunks behind | Separate logical chunk ID from content hash |
| Using ordinals without versioning the chunker | Inserting text at the top shifts IDs of subsequent chunks | Use structural anchors or a new generation |
| Assuming `add` always upserts | Some backends fail on duplicate IDs or behave differently | Check semantics; use upsert when backend supports it |
| Updating chunks individually and publishing immediately | Queries may see a half-old, half-new state | Write a new generation, verify, then switch active pointer |
| Deleting on temporary timeout/404 | May accidentally delete valid source data | Distinguish transient errors from confirmed deletion events |

## 18. Conclusion

Effective change detection requires coordinating stable source identifiers, revisions/timestamps/ETags, and content hashes. `sourceId` preserves identity across moves; timestamps and ETags enable fast detection; SHA-256 verifies raw bytes and extracted text; chunk hashes ensure only passages that actually changed get re-embedded. Parser, chunker, and embedding model fingerprints determine when re-parsing, re-splitting, or re-embedding is needed. Combining manifests, stable chunk IDs, generation cutover, retries, and tombstones keeps the vector store verifiably synchronized with sources, cuts embedding costs, and prevents stale data from surfacing in retrieval.

## Official References

- [Spring AI VectorStore API — add, upsert and delete](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI VectorStore API 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI: Using Your Own Embeddings and Upsert](https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/)
- [Java MessageDigest API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/security/MessageDigest.html)
- [PostgreSQL INSERT and ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html)
