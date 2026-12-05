# Updating Content or Metadata and Determining When to Regenerate Embeddings

Documents in a semantic search system constantly change: content is edited, publication status is updated, access permissions change, documents are moved to different groups, or the embedding model is upgraded. If every change regenerates embeddings for the entire document, ingestion cost and duration increase unnecessarily. Conversely, skipping changes that affect vector content or forgetting to delete old chunks can leave search results stale and out of scope.

In a Spring AI application, `Document` carries text content and metadata; `EmbeddingModel` turns text into vectors; `VectorStore` stores and retrieves documents along with their vectors. To manage the data lifecycle properly, you must distinguish between content changes, metadata changes, and embedding configuration changes. Each type of change is handled differently.

This article presents how to detect changes, use fingerprints to avoid redundant processing, update metadata without re-embedding when possible, regenerate embeddings when needed, synchronize old and new chunks, and safely manage model transitions.

## 1. Distinguishing Content, Metadata, and Embedding Configuration

A document placed into a vector store usually has three categories of information to track:

| Category | Examples | Directly Affects Vector? |
|---|---|---|
| Embedded content | Extracted text, normalized text, chunk text, prefix, or content prepended to the embedding prompt | Yes |
| Metadata | `sourceId`, `tenantId`, `status`, `visibility`, `publishedAt`, `category`, `sourceUri` | Typically no, unless concatenated into the embedding text |
| Embedding configuration | Provider, model ID/revision, dimensions, preprocessing, normalization, and task prefix | Yes |

Example document:

```java
import java.util.Map;

Document document = new Document(
        "Update the database secret after rotating the password and reinitialize the connection pool.",
        Map.of(
                "sourceId", "runbook-db-credential",
                "tenantId", "tenant-a",
                "status", "PUBLISHED",
                "visibility", "INTERNAL",
                "documentVersion", 4,
                "language", "en"));
```

The text describes the meaning to search for. Metadata describes the source, status, and applicability scope for filtering or managing the document. If only `status` changes from `DRAFT` to `PUBLISHED` and the text content is unchanged, calling the embedding model again is normally unnecessary. If instructions are edited or chunking changes, vectors must be regenerated for the affected passages.

There is an important exception: some pipelines intentionally prepend metadata to text before embedding, such as adding a heading, product name, or document type at the top of a chunk. In that case, changing a field that gets prepended to text also changes the embedding input and requires recomputing the vector for the affected chunks.

## 2. Rules for Deciding Whether Re-embedding Is Required

Identify which part of the pipeline a change impacts before executing an update.

| Change | Re-embedding Needed? | Appropriate Action |
|---|---|---|
| Editing a sentence, paragraph, or document content | Yes, for affected chunks | Re-parse/re-chunk and generate new vectors |
| Source file changed but extracted text is unchanged | Usually no | Update source/check timestamp; verify content hash |
| Changing `status`, `visibility`, or `tenantId` | Typically no | Update metadata and ensure filters/ACLs take effect |
| Changing `sourceUri` or display label | No, if not concatenated into text | Update metadata or source mapping |
| Changing a heading that is prepended to chunk text | Yes, for chunks containing that heading | Regenerate embeddings for affected chunks |
| Changing chunk size, overlap, or chunk boundaries | Yes, for regenerated chunks | Re-chunk and index a new generation or update by ID |
| Changing parser/OCR/normalization in a way that alters text | Yes, for changed content | Re-run extraction/transformation and re-embed |
| Changing embedding model/revision | Yes, entire set needs the new model | Generate new vectors and transition the index in a controlled manner |
| Changing dimensions or task prefix affecting vectors | Yes | Create compatible schema/index and re-embed |
| Changing distance metric or ANN index type | Not necessarily | Rebuild index; old vectors can be kept if the model did not change |
| Changing `topK` or search threshold | No | Update query parameters |

Core rule: re-embed only when the embedding input or vector space changes. If only attributes used for filtering, authorization, or display change, update metadata in the appropriate store.

## 3. Storing Fingerprints to Detect Changes

Comparing file timestamps is not enough to know whether content has changed. A file can be re-uploaded without changing text; conversely, content can change while timestamps are unreliable. Hash-based fingerprints help identify actual changes.

Store multiple fingerprints for distinct purposes:

- `sourceHash`: hash of source bytes or content normalized according to deterministic rules.
- `extractedTextHash`: hash of text after parsing/OCR and normalization.
- `chunkContentHash`: hash of the actual text sent to the embedding model for each chunk.
- `metadataHash`: hash of business metadata that can change.
- `embeddingConfigHash`: hash of model ID/revision, dimensions, preprocessing, and options that affect vectors.
- `chunkingConfigHash`: hash of splitter, chunk size, overlap, and boundary rules.

Separating fingerprints detects cases where the source file changed but extracted text did not, or metadata changed while the embedding input remained identical.

### Example SHA-256 Helper in Java

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class Fingerprints {

    private Fingerprints() {}

    static String sha256(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] bytes = digest.digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(bytes);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }
}
```

This is a simple string hashing helper. When hashing object-shaped metadata or configuration, serialize canonically: stable key ordering, consistent data types, explicit null representation, and never include timestamps that change on every run in the fingerprint. If serialization is unstable, the same object can produce different hashes.

Do not use hashes of metadata containing secrets or sensitive data as a data protection mechanism. Hashes only assist change detection; access control and data protection must be enforced at the security layer.

## 4. Tracking Ingestion State Per Document and Chunk

To know which parts require updates, the system must store processed state. A document state record can include:

| Field | Purpose |
|---|---|
| `sourceId` | Stable source identifier |
| `sourceVersion` | Version or revision of the source |
| `sourceHash` | Detect changes at the source |
| `extractedTextHash` | Detect changes after parsing/OCR |
| `metadataHash` | Detect changes in metadata attributes |
| `embeddingConfigHash` | Identify which configuration produced the vectors |
| `chunkingConfigHash` | Identify chunking rules |
| `ingestionStatus` | Most recent processing status |
| `lastSuccessfulRunId` | Trace the last successful ingestion run |
| `updatedAt` | Timestamp of the latest synchronization |

At the chunk level, store `chunkId`, `chunkContentHash`, `chunkIndex`, `documentVersion`, `embeddingConfigHash`, and active/deleted status. These state records can live in an ingestion management database, a dedicated administrative table, or operational metadata. Not every field needs to be exposed in metadata returned to users.

A single source document can produce many chunks. If you only store a hash at the document level, the system knows the document changed, but not which chunks stayed the same. Chunk-level hashes reduce the number of embeddings needed when the boundaries and contents of most chunks remain unchanged.

## 5. Distinguishing Metadata Changes from Content Changes

Suppose an indexed document has these attributes:

```json
{
  "sourceId": "runbook-db-credential",
  "contentHash": "sha256:abc...",
  "metadataHash": "sha256:111...",
  "embeddingConfigHash": "sha256:model-v2...",
  "status": "DRAFT",
  "visibility": "INTERNAL"
}
```

Later, an editor publishes the document and changes `status` to `PUBLISHED`. If text and embedding configuration did not change, the pipeline only needs to update the corresponding metadata. The chunk vectors still represent the same content.

Conversely, if the editor adds a troubleshooting step to the document, `contentHash` or the hashes of certain chunks will change. Those chunks must be re-embedded and replaced in the vector store. If chunking shifts boundaries, compare the old and new chunk sets to add new chunks, update chunks keeping their IDs, and delete chunks that no longer exist.

Do not use a single hash for both text and metadata. If the hash changes solely because of `status`, the system may unnecessarily re-embed unchanged text. Separating hashes lets the pipeline decide the exact work required.

## 6. Metadata-Only Update: Updating Without Re-embedding

When metadata changes while text remains unchanged, the goal is to update attributes stored alongside the document without calling the embedding provider. Fields that frequently change independently of content include:

- Status values such as `DRAFT`, `PUBLISHED`, `ARCHIVED`.
- `tenantId`, `visibility`, `accessScope`, or permission groups.
- Category tags, owner, source URI, and display information.
- `publishedAt`, `expiresAt`, or effective dates.
- Moderation status and internal flags.

Not every `VectorStore` implementation provides a unified metadata-only update API. `VectorStore.add(...)` typically accepts documents and may generate embeddings for text on write; re-submitting a document via `add` just to edit metadata may trigger new embedding requests depending on the implementation.

Options to consider:

1. Use a dedicated metadata update API if your vector store/provider supports it and does not re-embed.
2. Use a repository or specialized database statement to update metadata by ID while keeping the vector and content columns untouched.
3. If the backend does not support separate metadata updates, you may have to rewrite the document; verify whether the implementation upserts while reusing vectors or still calls the embedding model.

Example of an application-defined abstraction:

```java
import java.util.Map;

interface DocumentMetadataUpdater {
    void updateMetadata(String documentId, Map<String, Object> metadata);
}
```

`DocumentMetadataUpdater` is not a standard Spring AI API. It is an application boundary implemented via SQL, a repository, or a vector-database-specific API. With PGvector, an `UPDATE` statement can replace JSON metadata by ID without altering the `embedding` column; preserve the exact JSON/JSONB type and metadata schema rules used by `PgVectorStore`.

Illustrative SQL when the schema uses a JSONB `metadata` column and document key `id`:

```sql
UPDATE knowledge_vectors
SET metadata = jsonb_set(
    COALESCE(metadata, '{}'::jsonb),
    '{status}',
    to_jsonb('PUBLISHED'::text),
    true
)
WHERE id = '00000000-0000-0000-0000-000000000001';
```

Actual column types, table name, ID key, and metadata type must match the deployed schema. Some PGvector setups use `json` instead of `jsonb`; in that case adjust the statement and verify casting behavior. Do not run this illustrative SQL if your schema differs.

After a metadata-only update, test filter queries to confirm the document appears or disappears as expected under the new state. For access-permission changes, synchronize promptly and fail closed: until new permissions are confirmed, do not widen access scope.

## 7. When Must Embeddings Be Regenerated?

Embeddings must be regenerated when input text or the representation space changes. Common cases include:

### Document Content Changed

If sentences, paragraphs, tables, or code are modified, vectors of chunks containing that content no longer accurately reflect the new version. The pipeline must parse and compare hashes, then generate embeddings for new or modified chunks.

### Parser or OCR Changed

A new parser version might extract tables, headings, column order, or Vietnamese diacritics differently than before. Even if the source file did not change, `extractedTextHash` can change. If the text sent to the model differs from before, affected parts must be re-embedded.

### Chunking Changed

Changing chunk size, overlap, heading parser, or table-grouping rules can yield different text units. Even when the whole document is unchanged, the new chunk set may differ completely; generate embeddings for new chunks and delete obsolete old chunks.

### Embedding Model or Configuration Changed

Changing provider, model ID/revision, dimensions, task prefix, normalization, or vector-affecting preprocessing requires generating new vectors. Query vectors and document vectors must belong to the same representation space. You cannot update model configuration only on the query side while keeping document vectors from the old model and expect similarity search to stay accurate.

### Metadata Concatenated into Embedding Input Changed

If the pipeline prepends headings, product names, categories, or source descriptions into text before calling `EmbeddingModel`, changing those fields also changes the embedding input. Re-embed affected chunks.

## 8. Re-embedding Only Changed Parts

A small edit does not always require reprocessing the entire corpus. If the pipeline maintains chunk-level IDs and fingerprints, it can determine:

- New chunk: generate embedding and insert.
- Chunk with the same ID whose `chunkContentHash` changed: generate new embedding and update vector.
- Chunk with unchanged text and `embeddingConfigHash`: keep the old vector.
- Old chunk no longer in the new chunk set: delete or mark inactive.
- Chunk with only metadata changes: update metadata via the metadata-only path.

A simple synchronization algorithm:

```text
oldChunks = loadActiveChunks(sourceId)
newChunks = parseAndSplit(source)

for each newChunk:
    if no oldChunk with same stable identity:
        schedule INSERT_AND_EMBED
    else if contentHash or embeddingConfigHash changed:
        schedule RE_EMBED_AND_UPDATE
    else if metadataHash changed:
        schedule METADATA_ONLY_UPDATE
    else:
        schedule SKIP

for each oldChunk not present in newChunks:
    schedule DELETE_OR_TOMBSTONE
```

This is pseudocode for orchestration logic, not a Spring AI API. How stable identity is determined affects the ability to recognize unchanged chunks; choose ID rules suited to the document type.

## 9. Designing Stable IDs for Documents and Chunks

Stable IDs let the pipeline update the exact right record and avoid creating duplicates on retries. Several strategies:

| Strategy | Construction | Advantages | Limitations |
|---|---|---|---|
| Source ID + chunk index | `sourceId + chunkIndex` | Simple, easy to trace back | If boundaries shift, content can shift to different indices |
| Source ID + heading/path | `sourceId + sectionPath + localIndex` | Tied to document structure | Headings can be renamed or duplicated |
| Chunk content hash | Hash of normalized chunk text | Recognizes identical content | Identical chunks in two locations can collide if source/path is omitted |
| Source ID + content hash + position | Combines source, hash, and position | Reduces collisions and identifies content | Content edits create new IDs, requiring deletion of old IDs |

No single ID strategy fits all documents. For Markdown, section path and position can be helpful. For database records, the source primary key is a good starting point. For frequently edited content, separate a stable `logicalChunkId` from `contentHash` so you know the same logical unit changed content.

If IDs change on every ingestion, upserts cannot replace old records and the system easily accumulates duplicate chunks. If IDs are too stable without tracking versions, you may overwrite live data before a new indexing pass completes. Define IDs per generation along with a switching mechanism.

## 10. Deleting Old Chunks When Documents Are Edited or Retracted

Adding new chunks alone is insufficient to update a document. When content is removed, corresponding chunks must disappear from search results. Otherwise, users may receive deprecated instructions or content contradicting the current version.

With `VectorStore`, deletion typically uses document IDs per the implementation contract. Illustrative example:

```java
vectorStore.delete(List.of("chunk-id-obsolete-01", "chunk-id-obsolete-02"));
```

Verify actual IDs and adapter semantics. Some backends support deleting by ID, filter, or namespace; behavior can differ. Never delete using a broad filter if the condition could match another tenant's or source's data.

For retracted/unpublished documents, you can:

- Delete vectors if the data is no longer allowed to be retrieved.
- Change metadata `status` to `ARCHIVED` or `INACTIVE` if data must be retained for audit while excluded from regular queries.
- Use a tombstone in ingestion state to ensure subsequent syncs do not reintroduce old content.

If data deletion is required by retention or privacy policy, metadata flagging alone may not suffice; delete data from the vector store, replicas, caches, snapshots, or source systems per applicable policy.

## 11. Handling Updates by Version and Generation

For large documents or chunking/model changes, updating chunks in place can expose users to a mixed state: some new chunks alongside some old chunks. A safer approach uses document versions or index generations.

The workflow can include:

1. Read the new source version and create a new `documentVersion`.
2. Parse, normalize, and chunk into the new generation.
3. Generate embeddings for new chunks and write to the new index area.
4. Verify chunk count, hashes, metadata, dimensions, and searchability.
5. Switch the new generation to active.
6. Only after cutover succeeds, delete or archive the old generation.

```mermaid
flowchart TD
    A["Generation A is ACTIVE"] --> B["Source has changes"]
    B --> C["Create Generation B"]
    C --> D["Parse, chunk, and compare fingerprints"]
    D --> E["Metadata update or re-embed"]
    E --> F["Verify B: data, permissions, retrieval"]
    F --> G{"Meets requirements?"}
    G -- "No" --> H["Keep A, fix or discard B"]
    G -- "Yes" --> I["Switch active to B"]
    I --> J["Keep A during rollback window"]
    J --> K["Clean up A per policy"]
```

A generation can be represented by a separate table, separate collection, or `generationId` metadata combined with filtering. If sharing a table, ensure every query always filters for the active generation and never bypasses tenant/authorization conditions.

## 12. Idempotency and Retry Handling

Ingestion can be re-run due to timeouts, worker restarts, or receiving the same event multiple times. An idempotent pipeline given the same source version and configuration must produce the same logical outcome without accumulating duplicates.

Principles:

- Use stable IDs for documents/chunks or generations.
- Store `sourceVersion`, `contentHash`, and `embeddingConfigHash`.
- Mark `INDEXED` only after vector writes and management state are confirmed.
- If a write fails mid-way, retries must recognize which chunks succeeded and which remain incomplete.
- Delete old chunks using an ID list scoped to the right source/generation.
- Record `ingestionRunId` for run traceability.

The embedding provider and database are typically not in the same transaction. The provider may generate embeddings successfully while the database insert fails. Retries may invoke the model again; therefore use reasonable batch sizes, checkpoints, and upsert/idempotency mechanisms. Do not assume the whole pipeline is one atomic transaction.

## 13. Keeping Metadata and Access Permissions Fresh

Metadata such as `tenantId`, `visibility`, `accessScope`, and `status` can determine whether a user is allowed to see a document. Permission changes must be synchronized promptly.

For example, a document moves from `INTERNAL` to `RESTRICTED`. If text and vectors did not change, re-embedding is unnecessary, but the metadata filter must be updated before the document can be retrieved under the new policy. If stale metadata persists, users may continue seeing results whose access was revoked.

Rules to follow:

- Obtain tenant and permissions from a trusted source; never trust client-supplied metadata.
- Synchronize authorization metadata with the authoritative source.
- For permission-narrowing changes, apply immediately or fail closed during synchronization.
- Enforce filters on every query path, including fallbacks, reranking, and caches.
- Do not treat metadata filters as the sole authorization layer; the business layer must still enforce permissions.
- When permissions change, invalidate result caches or query caches that could contain documents whose access was revoked.

Metadata-only updates may not need embeddings, yet they remain security-critical changes and must have their own synchronization SLA.

## 14. When Changing Embedding Models: Controlled Re-indexing

Changing models or revisions can substantially alter the vector for the same passage of text. Do not immediately update query-side model configuration if document vectors were generated by the old model.

A model migration workflow:

1. Select the new model and confirm dimensions, input limits, languages, and cost.
2. Create a new index generation with a compatible schema.
3. Re-run the pipeline over a pinned corpus snapshot.
4. Record model ID/revision and config fingerprint in ingestion state.
5. Run an evaluation set comparing the new model against the baseline.
6. Verify metadata filters, access permissions, latency, and cost.
7. Switch both document embeddings and query embeddings to the new model at the cutover point.
8. Keep the old index for rollback during the defined window.
9. Delete the old index after stability is confirmed and the rollback window expires.

Never mix vectors from old and new models in the same search set without a proven compatibility mechanism. Identical dimensions do not guarantee two embedding spaces are compatible.

## 15. Example Orchestration Deciding Update Actions

You can model the decision with an application service. The state interfaces and metadata updater below are project-defined components; `VectorStore` is the Spring AI abstraction.

```java
enum UpdateAction {
    SKIP,
    METADATA_ONLY,
    RE_EMBED
}

record StoredChunkState(
        String chunkId,
        String contentHash,
        String metadataHash,
        String embeddingConfigHash,
        boolean active) {}

record IncomingChunk(
        String chunkId,
        String contentHash,
        String metadataHash,
        String embeddingConfigHash) {}

class ChunkChangePlanner {

    UpdateAction decide(
            StoredChunkState oldState,
            IncomingChunk incoming) {

        if (oldState == null) {
            return UpdateAction.RE_EMBED;
        }

        if (!oldState.contentHash().equals(incoming.contentHash())
                || !oldState.embeddingConfigHash()
                        .equals(incoming.embeddingConfigHash())) {
            return UpdateAction.RE_EMBED;
        }

        if (!oldState.metadataHash().equals(incoming.metadataHash())) {
            return UpdateAction.METADATA_ONLY;
        }

        return UpdateAction.SKIP;
    }
}
```

This example does not yet handle `DELETE`, because deletions are detected when an old chunk is no longer present in the new chunk set. The orchestration service must diff both sets and construct a separate deletion list. In production, also handle null fingerprints, legacy schema versions, state read failures, and ID changes during chunking.

Overall orchestration flow:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

for (IncomingChunk chunk : incomingChunks) {
    StoredChunkState old = stateRepository.find(chunk.chunkId());
    UpdateAction action = planner.decide(old, chunk);

    switch (action) {
        case SKIP -> metrics.increment("ingestion.skipped");
        case METADATA_ONLY -> metadataUpdater.update(chunk);
        case RE_EMBED -> embeddingWriter.upsert(chunk);
    }
}
```

`stateRepository`, `metadataUpdater`, and `embeddingWriter` are application-defined abstractions separating state, metadata, and embedding updates. `embeddingWriter` can convert a chunk into a `Document` and call `VectorStore.add(...)`; the vector store will then generate embeddings using the configured model. Verify your implementation's ID/upsert semantics to avoid duplicates or unintended re-embeddings.

Deletion is determined by comparing old and new ID sets, then deleting old chunks that no longer appear:

```java
Set<String> currentIds = incomingChunks.stream()
        .map(IncomingChunk::chunkId)
        .collect(Collectors.toSet());

for (StoredChunkState old : oldChunks) {
    if (!currentIds.contains(old.chunkId())) {
        vectorStore.delete(List.of(old.chunkId()));
        stateRepository.markDeleted(old.chunkId());
    }
}
```

The deletion snippet illustrates orchestration; `oldChunks`, `stateRepository`, and repository return types belong to the application. For large volumes, batch IDs instead of deleting one chunk at a time. Fingerprints in the example are assumed normalized and non-null; production code must explicitly handle legacy state records or missing hashes.

## 16. Monitoring the Data Lifecycle

To operate effectively, measure not only documents ingested, but also documents skipped, metadata-updated, and re-embedded.

Useful metrics:

- Sources checked and sources with changes.
- New, unchanged, metadata-updated, re-embedded, and deleted documents/chunks.
- Ratio of chunks with changed `contentHash` to total chunks.
- Embedding requests, tokens, and cost by model.
- Parse, chunk, embedding, and database write durations.
- Retry counts, provider errors, database errors, and incomplete batches.
- Count of stale chunks or uncleaned generations.
- Access-permission metadata synchronization latency.

Logs should include `sourceId`, `documentVersion`, `chunkId`, `ingestionRunId`, and the chosen action. Avoid logging full document contents or sensitive data.

## 17. Testing Update Rules

Test scenarios distinguishing metadata-only changes from content changes:

| Scenario | Expected Outcome |
|---|---|
| Content and metadata unchanged | Skip, do not call embedding |
| Only `status` changed | Metadata update, do not call embedding |
| Only `visibility` changed | Update permission/filter metadata immediately; do not re-embed if field is not in embedding text |
| Text of one chunk changed | Re-embed that chunk |
| New chunk appeared | Generate embedding and insert |
| Old chunk disappeared | Delete or tombstone the exact ID |
| Chunking config changed | Diff new/old chunk sets, create and delete differences |
| Model revision changed | Re-embed full scope of new index generation |
| Provider fails mid-batch | Checkpointed retry, no duplicates created |
| Metadata update fails | Do not mark new version complete; permissions must fail closed if affected |

You can mock `EmbeddingModel` or the writer in unit tests to assert call counts. Integration tests should use a dedicated test vector store/PGvector instance to verify actual vectors, metadata, and filter results. When evaluating model or chunking changes, re-run a versioned evaluation set.

## 18. Common Mistakes

- **Using one hash for both content and metadata:** metadata edits cause unnecessary re-embedding.
- **Relying solely on timestamps:** misses changes or reprocesses unchanged files.
- **Calling `VectorStore.add` for metadata-only updates:** may generate new embeddings even though text is unchanged.
- **Failing to synchronize authorization metadata promptly:** documents with revoked access still appear in results.
- **Only inserting new chunks:** chunks removed from the source remain in the vector store.
- **Using random IDs on every ingestion:** creates duplicates instead of updating existing records.
- **Keeping chunk index as the sole ID when boundaries shift:** content can be assigned wrong IDs and stale state.
- **Switching models on the query path only:** query vectors become incompatible with current document vectors.
- **Changing dimensions while keeping old schema:** writes or searches fail.
- **Lacking generations/rollback:** a failed reindex can disrupt all retrieval.
- **Not storing config fingerprints:** difficult to determine which model and pipeline produced a vector.

## 19. Recommended Implementation Workflow

1. Store source state, extracted content, metadata, and embedding configuration separately.
2. Compute stable fingerprints for source, text, metadata, chunking, and embedding configuration.
3. Parse/chunk the new source and compare against indexed state.
4. Skip unchanged chunks.
5. Update metadata via a dedicated API or appropriate repository when text is unchanged.
6. Re-embed chunks whose content or embedding configuration changed.
7. Delete/tombstone old chunks that no longer belong to the active document.
8. Persist state only after write operations are confirmed.
9. For model or major structural changes, create a new generation and cut over after evaluation.
10. Monitor embeddings saved, stale chunks, synchronization errors, and retrieval quality.

Good data lifecycle management ensures the vector store accurately reflects current document versions and metadata. In Spring AI, use `Document` to carry text with metadata, `EmbeddingModel` to generate vectors when embedding input changes, and `VectorStore` to store and retrieve. Separate content fingerprints from metadata, use stable IDs, update metadata through a dedicated path when possible, and re-embed only what is necessary. When changing models or chunking at scale, build a new generation, evaluate, and cut over in a controlled manner to preserve retrieval quality and rollback capability.
