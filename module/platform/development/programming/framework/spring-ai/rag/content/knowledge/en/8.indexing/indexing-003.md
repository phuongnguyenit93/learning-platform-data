# Generating Stable IDs So Re-ingestion Does Not Create Duplicates

A RAG pipeline may run repeatedly due to retries, scheduled syncs, duplicate events, or restarts after failure. If each run generates random IDs for every chunk, the same content can be written multiple times into the vector store. At retrieval time, duplicates occupy `topK` slots, reducing evidence diversity while inflating storage volume, embedding spend, and operational cost.

To make re-ingestion safe, each chunk needs an identifier computed by a deterministic rule. For the same document and logical chunk, the pipeline must produce the exact same ID across runs. When content changes, the application needs a strategy to update or replace old chunks. In Spring AI, `Document` carries an ID and metadata, and `VectorStore` provides document add and delete operations. Combine these abstractions with an ID convention and application reconciliation logic to achieve *idempotent* ingestion.

## 1. Why Are Stable IDs Needed?

Suppose a policy document is split into 12 chunks and ingested nightly. If each chunk creation calls `UUID.randomUUID()`, the second run may write 12 additional vectors even when content has not changed. After 10 runs, the vector store could hold many copies of the exact same content.

Stable IDs solve record identification across runs. When the pipeline computes the same ID, it knows which indexed record corresponds to the current chunk. The application can then update the record by ID, skip unchanged chunks, or reconcile chunks that disappeared from the source document.

Stable IDs are part of ingestion design and do not automatically guarantee that every vector store overwrites a record on duplicate IDs. What `add` does when an ID already exists depends on the implementation. Verify whether your implementation supports upsert, rejects duplicate IDs, or inserts a new record; if upsert is not supported, the application must use a dedicated update API or a controlled delete-and-reinsert flow.

## 2. Distinguishing Document ID, Chunk ID, and Version

One source can generate many chunks, so distinguish these identifiers:

| Identifier | Scope | Example |
|---|---|---|
| `source_id` | A logical document in the source system | `policy-refund` |
| `source_version` | A content version of the document | Commit SHA or checksum |
| `chunk_key` | A logical content segment within the document | `section-4-refund-eligibility` |
| `chunk_id` | The ID written into the vector store | `rag_8f2a...` |
| `chunk_hash` | Integrity digest of normalized content | SHA-256 of chunk content |
| `index_version` | Version of indexing structure or pipeline | `rag-schema-v3` |

`source_id` should remain stable across file renames or moves. If using a file path as the ID, determine whether the path can change; prefer native IDs from source systems that provide them. `source_version` tells which content version was ingested. `chunk_key` identifies the segment within the document. `chunk_id` is the identifier the vector store uses to track the record.

Do not equate `chunk_id` with `chunk_hash`. Content hashing answers "is this content identical to before?", whereas IDs answer "which logical unit is this?". Two chunks at different positions can have identical text yet must stay distinct because their provenance, access permissions, or surrounding context differ.

## 3. Choosing an ID Generation Strategy

Two common strategies suit different update models.

| Strategy | Conceptual Formula | When Content Changes | What Must Be Managed |
|---|---|---|---|
| Logical-position ID | Hash of tenant + source ID + chunk key | Same chunk key keeps its ID and gets updated; deleted chunks must be reconciled | `chunk_key` must remain stable across parses and splits |
| Versioned ID | Hash of tenant + source ID + source version + chunk key | New version produces new IDs | Active version must be switched and old versions cleaned up |

### Logical-position ID

This strategy fits when you want to update a chunk in place at the same ID. For instance, a section with a stable anchor in Markdown can use `section_id` as `chunk_key`; a record in a source system can use its primary key. When section text changes while logical identity stays intact, the ID remains unchanged and the vector store can update that record if it supports upsert.

Avoid using plain sequential chunk numbers like `chunk-1`, `chunk-2`, `chunk-3` if inserting a paragraph at the top shifts every subsequent number. One small edit would make the pipeline treat all downstream chunks as brand-new records. If the source lacks stable anchors, derive a key from headings and normalized context, accepting that renaming headings or restructuring may generate new IDs and require cleaning up old records.

### Versioned ID

This strategy fits when you want to keep the old index intact while preparing a new version—such as switching embedding models, changing chunking rules, or performing a large re-index. Because the ID includes `source_version` or `index_version`, records from the new version do not overwrite the live serving version.

The application must track the active version and apply matching filters at retrieval time. After validating the new version, switch active status to the new version and then clean up old data. Without a version switch and cleanup step, both versions will appear together in search results.

## 4. Generating Deterministic IDs via Hashing

A common approach builds IDs from normalized identifier components and hashes them with SHA-256. Never embed sensitive content directly in an ID; IDs should be opaque values, while source details belong in access-controlled metadata.

Java example:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class ChunkIds {

    private ChunkIds() {}

    public static String stableId(
            String tenantId,
            String sourceId,
            String chunkKey) {

        String canonical = part(tenantId)
            + part(sourceId)
            + part(chunkKey);

        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(canonical.getBytes(StandardCharsets.UTF_8));

            // 128 bits from SHA-256, represented as 32 hex characters.
            return "rag_" + HexFormat.of().formatHex(digest, 0, 16);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static String part(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ID component must not be blank");
        }
        return value.length() + ":" + value;
    }
}
```

The `part` helper prefixes each component with its length to prevent concatenation ambiguity. The same tuple of `tenantId`, `sourceId`, and `chunkKey` always yields the same output. Using the first 128 bits of SHA-256 keeps IDs compact; if your system requires a different length or format, adjust to vector store limits and collision policies. At massive scale or under strict identity requirements, use the full 256-bit hash.

Inputs must be normalized consistently. For example, if `sourceId` can differ in casing or Unicode normalization, define a canonicalization rule before hashing. Never normalize in a way that alters the source system's identifier semantics.

## 5. Attaching IDs to a Spring AI Document

Spring AI's `Document` holds an ID, content, and metadata. Construct `Document` with a deterministic ID rather than letting each ingestion run generate a new random ID.

```java
String chunkId = ChunkIds.stableId(
    tenantId,
    sourceId,
    chunkKey
);

Document document = new Document(
    chunkId,
    chunkText,
    Map.of(
        "tenant_id", tenantId,
        "source_id", sourceId,
        "source_version", sourceVersion,
        "chunk_key", chunkKey,
        "chunk_hash", chunkHash,
        "index_version", "rag-schema-v3",
        "embedding_model", embeddingModelName
    )
);

vectorStore.add(List.of(document));
```

This example uses the `Document` constructor accepting ID, text, and metadata; check the API signature for your project's Spring AI version. `chunkHash` can be the SHA-256 of normalized content, used to detect unchanged chunks. `sourceVersion` and `embeddingModelName` must reflect the actual ingestion run's data.

When writing multiple chunks, assemble a list of `Document` objects and call `vectorStore.add(documents)` in batches. Choose a batch size aligned with embedding provider and vector store limits. If a batch fails midway, retrying with the same IDs targets the exact records needing updates—provided the implementation supports upsert semantics or duplicate IDs are handled accordingly by the application.

## 6. Stable IDs Are Not Enough: Reconciling Disappeared Chunks

Suppose a document has three chunks: A, B, and C. On the next ingestion, content is edited and only A and B remain. If the application only writes A and B with stable IDs, chunk C still lingers in the vector store. Therefore, ingestion must know the desired ID set for the document after each run and compare it against the managed ID set.

A reconciliation workflow can consist of:

1. Read and normalize the source, identifying `source_id` and `source_version`.
2. Build chunks, `chunk_key`, deterministic IDs, and `chunk_hash` for each chunk.
3. Write or upsert all desired chunks.
4. Confirm write operations succeeded per vector store policy.
5. Compare the desired ID set against the previous version's manifest.
6. Delete IDs that no longer exist in the updated document.
7. Update the manifest once all required operations finish.

Example of ID set reconciliation:

```java
Set<String> desiredIds = newDocuments.stream()
    .map(Document::getId)
    .collect(Collectors.toSet());

Set<String> previouslyIndexedIds = manifestRepository
    .findChunkIds(tenantId, sourceId);

Set<String> staleIds = new HashSet<>(previouslyIndexedIds);
staleIds.removeAll(desiredIds);

// Run only after the desired chunks have been successfully written.
if (!staleIds.isEmpty()) {
    vectorStore.delete(new ArrayList<>(staleIds));
}

manifestRepository.replaceChunkIds(
    tenantId, sourceId, desiredIds, sourceVersion
);
```

`manifestRepository` is an application-built component storing relationships between sources, versions, and indexed chunks. This snippet assumes `newDocuments` succeeded before reconciliation; in production, verify each batch outcome and update the manifest only after write/delete states are confirmed. `VectorStore` exposes deletion by a list of IDs, though you should verify your implementation's behavior.

Manifests are typically stored in a relational database or durable state store. Useful fields include `tenant_id`, `source_id`, `source_version`, `chunk_id`, `chunk_key`, `chunk_hash`, `index_version`, `embedding_model`, `status`, and timestamps. Manifests help manage document deletion, retries, crash recovery, and auditing which chunks belong to a source version.

## 7. Handling Content Changes and Update Strategies

When chunk content changes, desired behavior depends on the ID strategy:

| Scenario | Logical-position ID | Versioned ID |
|---|---|---|
| Content unchanged | Keep ID; skip embedding if `chunk_hash` matches | Keep ID since source version is unchanged |
| Chunk content changed | Keep ID and upsert if provider supports it | Generate new ID for the new version |
| Chunk removed from source | Delete old ID via manifest | Delete old-version records after version switch |
| New chunk added | Generate new ID from new `chunk_key` | Generate ID inside the new version |
| Embedding model changed | Create new index or namespace; never mix incompatible vectors | Create new index version and switch after verification |

If only a few chunks change, upserting by logical ID saves cost. If splitting logic or the embedding model changes, creating a new versioned index is usually safer because old and new vectors may be incompatible or inhabit different representation spaces.

A safe version cutover workflow: build all new chunks in a new namespace/collection; verify counts, sample retrieval, and metadata; switch query config to the new version; then delete the old version per retention policy. If collections cannot be swapped atomically, store `active_index_version` in config storage and filter queries by the active version.

## 8. Retries, Concurrency, and Consistency

In distributed systems, the same event can be delivered multiple times. A worker might lose connectivity after the vector store finishes writing but before the application receives the response. On retry, the application does not know whether the prior attempt succeeded. Deterministic IDs help retries target the same record, but this is only safe when ID-based writes have update semantics or are guarded by matching logic.

If two jobs ingest the same `source_id` across two different versions simultaneously, they can overwrite or delete each other's data. Use per-source locking, optimistic locking via `source_version`, or ingestion job leases. Before deleting stale chunks, a job must confirm it still owns the active update version.

Do not assume the vector store and manifest repository share a single transaction. If vector writes succeed but the manifest update fails, the next run must reconcile and repair state. If the manifest updates first and vector writes fail, the system could lose track of uncreated records. Storing intermediate states such as `PROCESSING`, `INDEXED`, `RECONCILIATION_PENDING`, and `FAILED` aids recovery.

A practical pattern is to write vectors first, verify results, and then commit the manifest. If stale-ID deletion fails, retain `RECONCILIATION_PENDING` to retry deletion without re-embedding already-succeeded chunks. For full-version updates, write to a new namespace and flip the active pointer upon completion to avoid serving a half-old, half-new index.

## 9. Handling Document Deletion and Access Control

When a source document is deleted or access is revoked, remove all associated chunks from both the vector store and the manifest. Use `source_id` together with `tenant_id` to scope precisely. Even if an implementation supports deletion by metadata filter, verify filter syntax and semantics; manifests containing explicit ID lists usually make deletion more verifiable.

IDs are not an authorization mechanism. Including a tenant in an ID or hashing from a tenant does not replace retrieval filters. Every chunk still needs access-control metadata, and queries must enforce permission filters derived from server-side authenticated identity. Never let clients supply `tenant_id` directly to access vectors.

If identical content is shared between two tenants, decide whether one vector can be shared or separate indexing is required. Shared IDs complicate deletion and ownership tracking. A simpler, safer design scopes identifiers per tenant and manages each tenant's lifecycle independently.

## 10. Verifying Idempotent Ingestion

Do not merely verify that `add` throws no errors. Verify outcomes across repeated runs and source modifications.

| Test Scenario | Expected Outcome |
|---|---|
| First ingestion of a document | Creates expected chunk IDs and matching manifest |
| Re-ingest same source, same version | Identical IDs; no growth in logical record count or duplicate chunks |
| Re-ingest after job timeout when prior write may have succeeded | Retry converges on the exact desired ID set |
| Edit content inside one chunk | Chunk updates in place or creates new version per strategy |
| Add a section | Creates IDs only for new chunks; unchanged chunks keep IDs if keys are stable |
| Delete a section | Removed chunk IDs are deleted after remaining chunks succeed |
| Delete entire document | All IDs belonging to the source are deleted and manifest is marked deleted |
| Two jobs process the same source concurrently | Locking/versioning prevents the older job from deleting the newer job's data |
| Change embedding model or index schema | New data lands in a compatible index and transitions in a controlled manner |

Check logical record counts in the vector store, ID lists in the manifest, and retrieval outputs. For providers that do not easily list IDs, the manifest plus ID/metadata queries serve as primary verification evidence. Log expected chunks, written chunks, deleted stale IDs, skipped unchanged chunks, and retry counts.

## 11. Optimizing Embedding Cost and Operations

Stable IDs allow comparing `chunk_hash` before calling the embedding model. If content and embedding configuration have not changed, the application can skip embedding and vector re-writes. However, content hashes must be computed after stable normalization steps; if normalization rules change, identical source text may yield a different hash.

When deciding to skip embedding, also compare embedding model version, vector dimensions, preprocessing rules, and `index_version`. The same text with a new embedding model still needs fresh vectors. If access metadata or source URI changes while text remains identical, update metadata alone if the vector store supports it; never skip permission updates just because `chunk_hash` matches.

Useful operational metrics include:

- Counts of new, modified, unchanged, and deleted chunks per run.
- Retry rate and failed batch write rate.
- Duplicate IDs or collisions detected.
- Time spent on embedding, vector writes, and manifest reconciliation.
- Number of documents in `RECONCILIATION_PENDING` or `FAILED` state.
- Estimated embedding cost based on tokens actually sent to the provider.

Do not log sensitive content when diagnosing IDs. Log masked `source_id` or chunk IDs, versions, counts, and processing states. For hash-derived IDs, never treat IDs as secrets or auth tokens; possessing an ID must never grant document read access.

## 12. Implementation Workflow in a Spring AI Application

An ingestion flow can be structured as follows:

```mermaid
flowchart TD
    A[Read source and identify source_id] --> B[Normalize and compute source_version]
    B --> C[Parse and split chunks]
    C --> D[Generate chunk_key and chunk_hash]
    D --> E[Compute deterministic chunk_id]
    E --> F[Compare against manifest]
    F --> G[Embed and upsert needed chunks]
    G --> H[Verify write success]
    H --> I[Reconcile and delete stale IDs]
    I --> J[Commit manifest and status]
```

At the orchestration level, application code can keep these core steps:

```java
IngestionPlan plan = ingestionPlanner.plan(source);

List<Document> documentsToWrite = plan.changedChunks().stream()
    .map(this::toDocumentWithStableId)
    .toList();

if (!documentsToWrite.isEmpty()) {
    vectorStore.add(documentsToWrite);
}

verifyIndexedChunks(plan.changedChunks());
deleteStaleChunks(plan.staleChunkIds());
manifestRepository.commit(plan);
```

`IngestionPlan`, `ingestionPlanner`, `toDocumentWithStableId`, `verifyIndexedChunks`, and `deleteStaleChunks` are application-defined logic. `VectorStore.add` is the Spring AI abstraction for adding documents; verify whether your implementation upserts by ID and use a provider-specific API if required. `manifestRepository.commit` runs only after necessary writes and reconciliations are confirmed.

When implementing, start with a small document and inspect IDs across two consecutive runs. Next, test editing, adding, and deleting a section; simulate a failure after writing vectors but before committing the manifest; finally, test two competing jobs on the same source. Only when every case converges on the exact desired chunk set without duplicates or lingering revoked content can the pipeline be considered reliably idempotent for production operations.
