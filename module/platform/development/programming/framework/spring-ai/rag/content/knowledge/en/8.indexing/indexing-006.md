# Deleting Old Chunks Before or During Document Version Replacement

In a **SPRING_AI_RAG** application, a document is typically split into multiple chunks, embedded, and stored in a vector store. When a source document is edited, replaced with a new version, or revoked, the old chunks must also be handled. Loading new chunks without deleting or deactivating old ones causes the system to retrieve both expired and active content simultaneously. Deleting old chunks too early and then failing to index the new version can leave the application without any evidence for that document.

Therefore, replacing a document version is a multi-step data update workflow: identify chunks belonging to the old version, generate and index the new version, verify the outcome, switch the active serving version, and then clean up old data. Execution order must ensure the system always retains a valid version for retrieval or explicitly reflects that the document is being updated.

This lesson covers managing chunk lifecycles, choosing deletion timing, designing safe updates, handling failures, and synchronizing metadata stores with the vector store in a Spring AI pipeline.

## 1. Why Must Old Chunks Be Handled When Documents Change?

Suppose a document specifying log retention policy is updated from 30 days to 45 days. After re-indexing, the vector store might contain both statements:

- Old chunk: "Application logs are retained for 30 days."
- New chunk: "Application logs are retained for 45 days."

Both chunks strongly match the question "How long are application logs retained?". If the retriever returns both, the chat model might pick the outdated text, blend both versions, or output contradictory answers. Citations might also point to a superseded document.

Scenarios requiring old-chunk handling include:

- Document content is edited or policy is updated.
- A document is replaced by a new version.
- Part of a document is deleted or no longer authorized for use.
- Normalization, chunking, or the embedding model changes, requiring index regeneration.
- A document is revoked, expired, or the data source is no longer authorized for access.

Distinguish **deleting an old version** from **deleting a document completely**. On version replacement, new data becomes active and old data is cleaned up per retention policy. On full revocation, the system must immediately block retrieval, then purge related chunks and copies under data deletion procedures.

## 2. Identifying the Exact Chunks to Delete

Never delete based on text content or a standalone chunk index. Every chunk needs a stable identifier and metadata tracing back to the document, version, and indexing run that produced it.

A metadata schema can include:

| Field | Purpose |
|---|---|
| ``document_id`` | Source document identifier |
| ``document_version`` | Document content version |
| ``index_generation`` | Indexing pass or pipeline generation |
| ``chunk_id`` | Chunk identifier within the document |
| ``source_uri`` | Source location for verification and citations |
| ``content_hash`` | Detects chunk content changes |
| ``embedding_profile`` | Embedding model and configuration |
| ``normalization_profile`` | Text normalization rules |
| ``index_status`` | Status such as STAGED, ACTIVE, or RETIRED |
| ``created_at`` | Timestamp when chunk was indexed |

### 2.1. Designing IDs that do not rely solely on position

If an ID like ``document-123-chunk-4`` is used, the fourth chunk can hold different content after re-splitting. A new indexing pass could overwrite an old chunk before identifying every chunk needing deletion.

IDs can combine document, version, and a content or position key:

```text
document_id / document_version / chunk_key
policy-123 / v3 / 7f3a...
policy-123 / v4 / a92c...
```

For example, ``chunk_key`` can derive from the normalized content hash combined with position or segment identifier. Never use a content hash alone as a global ID if two different documents can contain an identical passage. Identifiers must guarantee chunks from two documents or two versions cannot accidentally overwrite each other.

At index time, record the generated chunk ID list in a catalog or document management database. This list enables exact deletion of old records even when the vector store lacks metadata-filtered delete support.

### 2.2. Storing the document-to-chunk relationship

A catalog can track a structure such as:

| Document | Version | Status | Chunk Count | Timestamp |
|---|---|---|---:|---|
| policy-123 | v2 | RETIRED | 18 | 2026-10-01 |
| policy-123 | v3 | ACTIVE | 21 | 2026-11-10 |
| policy-456 | v1 | ACTIVE | 9 | 2026-11-12 |

The catalog should also store each version's chunk IDs. The vector store serves approximate similarity search; the catalog manages lifecycle, state, and source relationships. Separating these responsibilities prevents the application from guessing what to delete based on search results.

## 3. Choosing When to Delete Old Chunks

Three common approaches exist, each affecting retrieval availability differently during updates.

### 3.1. Delete old first, then write the new version

Workflow:

1. Find all chunk IDs belonging to the currently active version.
2. Delete those IDs from the vector store.
3. Split the new document into chunks.
4. Generate embeddings and write new chunks.
5. Verify counts and retrievability.
6. Mark the new version active.

The advantage is that two versions never appear together in search results once deletion succeeds. This workflow is simple for small experiments or systems that tolerate a window where the document is temporarily unretrievable.

The risk is that if the embedding service, vector store, or application process fails after deletion, the document has zero chunks left to answer queries. If the old source is not retained or re-indexable, recovery can be difficult. Therefore, use this approach only when retrieval gaps are acceptable and the canonical source is recoverable.

### 3.2. Write the new version first, then delete old

Workflow:

1. Generate chunks and embeddings for the new version.
2. Write new chunks to the vector store.
3. Verify the new version.
4. Switch the application to the new version.
5. Delete old chunks.

The advantage is that old data remains available while new data is prepared. If indexing fails before cutover, the active version continues serving queries.

The risk is that two versions coexist in the vector store. If retrieval does not filter by active version, results can include stale content. You must distinguish version statuses and ensure every query receives only chunks belonging to the serving version. Old-chunk deletion must also be re-runnable if the first attempt fails.

### 3.3. Build a new index, verify, then switch the active version

This approach suits systems prioritizing continuity and explicit state control. The workflow can be represented as follows:

```mermaid
flowchart TD
    A["Receive new document version"] --> B["Generate chunks and embeddings"]
    B --> C["Write to STAGED index area"]
    C --> D["Verify counts, metadata, and retrieval"]
    D --> E{"Meets criteria?"}
    E -- "No" --> F["Keep old version active"]
    E -- "Yes" --> G["Switch active version"]
    G --> H["Query new version only"]
    H --> I["Enqueue old chunks for cleanup"]
    I --> J["Delete old chunks and confirm"]
```

The new version is published only after full writing and verification. Switching active state should be coordinated through an authoritative state store, such as a catalog in a relational database. After switching, cleanup runs in the background.

If the vector store supports aliases, collections, or index generations, build a separate new index and flip the alias. With a single collection, store version in metadata and filter using the catalog. Verify metadata filtering and update capabilities on your vector store.

## 4. Do Not Assume Vector Store and Catalog Operations Form One Transaction

In many systems, the catalog resides in a relational database while vectors live in a separate vector store. A relational database transaction generally does not span writes or deletes in an external vector store service. Thus, never assume ``@Transactional`` rolls back both sides.

For instance, the application executes:

1. Write new chunks to the vector store.
2. Update catalog to ACTIVE.
3. Delete old chunks.

If step 2 succeeds and step 3 fails, old data lingers. If step 1 succeeds and step 2 fails, new chunks exist without being published. These intermediate states must be modeled explicitly.

One solution uses a multi-step resumable workflow:

- Catalog records the update request with a task ID and status.
- Job writes new chunks and saves the list of written IDs.
- Application verifies the new data.
- Catalog flips the active version pointer via a guarded update.
- Cleanup job deletes old IDs and logs results.
- If the process stops midway, a background worker reads state and resumes missing steps.

A transactional outbox can record indexing or deletion requests in the same transaction as catalog changes. A background worker reads events and executes vector store operations. This prevents losing requests if the app crashes right after committing the catalog, though retries and idempotency are still required.

## 5. Designing Version Lifecycle States

A document version can transition through these states:

| State | Meaning | Retrievable? |
|---|---|---|
| RECEIVED | New source received | No |
| PROCESSING | Extracting, normalizing, and chunking | No |
| STAGED | Writing data into the new index | No |
| READY | Written and passed verification | Not yet, awaiting publication |
| ACTIVE | Currently used to answer queries | Yes |
| RETIRED | Superseded | No |
| DELETING | Deleting old chunks | No |
| DELETED | Deleted and verified | No |
| FAILED | Processing failed | No, unless old version remains ACTIVE |

Not every application needs to implement all states. What matters is distinguishing a preparing version, a ready version, an active version, and a version awaiting cleanup.

When switching versions, the catalog should verify the current active version before updating. If two concurrent tasks modify the same document, the later one might accidentally publish a version based on stale state. Use optimistic locking, monotonically increasing version numbers, or locking by ``document_id`` to prevent concurrent update races.

## 6. Filtering Versions at Retrieval Time

Physical deletion can be slow or fail temporarily. Hence, retrieval must ensure RETIRED chunks never enter prompts.

Approaches include:

- Filter by ``document_version`` or ACTIVE status in the vector store if suitable metadata filters are supported.
- Keep active versions in the catalog and validate retrieved results against the catalog before assembling context.
- Use separate collections or index generations per update wave, then swap aliases.
- In multi-tenant systems, combine version filtering with server-side access and tenant filters.

When post-filtering after fetching top-k, old chunks may occupy top slots and get dropped, leaving too few results. Over-fetching candidates, filtering by version, and issuing follow-up queries if evidence is scarce can help; however, vector-store-side filtering is generally more efficient when supported.

Do not rely on prompt instructions telling the chat model to ignore old versions. Chat models may still use information placed in context. Version control must happen before prompt construction.

## 7. Example Chunk ID Management with Spring AI

Spring AI provides the ``VectorStore`` abstraction to add and delete documents. ID generation, metadata filtering, and specific capabilities vary by Spring AI version and vector store implementation. The example below illustrates storing per-version chunk IDs in a catalog for exact deletion.

### 7.1. Creating chunks with identifiers and metadata

```java
String documentId = "policy-123";
String version = "v4";

List<Document> chunks = chunker.chunk(sourceText).stream()
        .map(chunk -> {
            String chunkId = documentId + ":" + version + ":" + chunk.key();

            Map<String, Object> metadata = Map.of(
                    "document_id", documentId,
                    "document_version", version,
                    "index_status", "STAGED",
                    "source_uri", sourceUri,
                    "chunk_id", chunk.key()
            );

            return new Document(chunkId, chunk.text(), metadata);
        })
        .toList();

vectorStore.add(chunks);

// Persist the exact generated chunk IDs in the catalog for lifecycle management.
catalog.recordChunkIds(documentId, version,
        chunks.stream().map(Document::getId).toList());
```

This snippet shows structural flow; chunk and catalog types are application-defined. In production, handle cases where vector writes succeed while saving the ID list fails. Persist planned IDs before writing, use stateful tasks, and reconcile against the vector store for recovery.

### 7.2. Deleting an old version using the stored ID list

```java
void deleteVersion(String documentId, String oldVersion) {
    List<String> oldChunkIds =
            catalog.findChunkIds(documentId, oldVersion);

    if (oldChunkIds.isEmpty()) {
        catalog.markVersionDeleted(documentId, oldVersion);
        return;
    }

    vectorStore.delete(oldChunkIds);

    catalog.markVersionDeleted(documentId, oldVersion);
}
```

Deleting by ID tightly scopes the operation. If the vector store supports metadata-filtered deletes, the application can constrain on ``document_id`` and ``document_version``. Verify filter syntax and delete support in your Spring AI implementation. Never delete solely by ``document_id`` once a new version has been written to the same store, as that would wipe the new version as well.

### 7.3. Coordinating controlled version replacement

The code below shows business sequencing. Catalog methods are application APIs, while switching to ACTIVE must happen as a guarded update in the authoritative state store.

```java
public void replaceDocument(
        String documentId,
        String expectedActiveVersion,
        String newVersion,
        String sourceText) {

    // 1. Create and write the new version in an unpublished state.
    List<Document> newChunks =
            chunkFactory.create(documentId, newVersion, sourceText);

    catalog.beginReplacement(
            documentId, expectedActiveVersion, newVersion);

    vectorStore.add(newChunks);
    catalog.recordChunkIds(
            documentId,
            newVersion,
            newChunks.stream().map(Document::getId).toList());

    // 2. Verify the new index before publishing.
    indexVerifier.verify(documentId, newVersion, newChunks);

    // 3. Switch only if the current version still matches the expected version.
    catalog.activateVersion(
            documentId, expectedActiveVersion, newVersion);

    // 4. Clean up old chunks using a retryable job.
    cleanupQueue.enqueue(documentId, expectedActiveVersion);
}
```

This example is not a full distributed transaction. If ``vectorStore.add`` succeeds while catalog saving or verification fails, keep the old version active and record the new version for retry or cleanup. If activating the new version succeeds while old-chunk deletion fails, retrieval filters must still exclude the old version; cleanup can retry later.

Never wrap all these calls inside a single database transaction expecting vector store operations to roll back automatically.

## 8. Error Handling, Retries, and Safe Idempotency

Write or delete calls can time out even after the vector store finishes processing. Re-sending requests without stable identifiers risks duplicate records or accidental deletions.

### 8.1. Making operations re-runnable

- Derive deterministic chunk IDs from document, version, and chunk key.
- Persist replacement task IDs and per-step status.
- Delete using the exact version's ID list.
- When re-deleting an ID that no longer exists, treat that as achieving the desired state if store API and policy permit.
- Do not transition to DELETED merely upon sending a delete request; wait for vector store confirmation or reconciliation.
- Apply bounded retries with backoff, separating transient errors from data or configuration errors.

### 8.2. Recovery scenario table

| Scenario | State to Preserve | Recovery Action |
|---|---|---|
| New version embedding fails | Old version stays ACTIVE | Retry embedding or mark new version FAILED |
| New vector write times out | New version unpublished | Reconcile written IDs, resume missing writes using stable IDs |
| Catalog fails to save chunk IDs | New version not READY | Reconcile by generation or planned IDs and re-save |
| New index verification fails | Old version stays ACTIVE | Keep new version in STAGED/FAILED for investigation |
| ACTIVE transition fails on conflict | Active version unchanged | Re-read catalog, identify newer task, and cancel or refresh plan |
| Old chunk deletion times out | New version stays ACTIVE | Enqueue deletion for retry and reconciliation |
| Application stops mid-workflow | Task state durably stored | Background worker resumes from incomplete step |

Cleanup jobs must be safely repeatable without harming the active version. If deleting by filter, restrict the filter by document, version, and generation to avoid deleting new data.

### 8.3. Preserving rollback capability

Avoid deleting the old version immediately after switching ACTIVE if the application needs a window to validate new-version quality. Retain old data in RETIRED state for a policy-defined grace period while ensuring retrieval excludes it from prompts.

If content errors are discovered in the new version, flip the active pointer back to the old version while it still exists. Rollbacks should log reason, actor or job, and before/after versions. After the rollback window expires, cleanup physically deletes the old data.

## 9. Partial Document Updates and Deleting Unmatched Chunks

Not every update requires replacing the entire document. If only one section changed, the application can compare hashes of normalized chunks:

- Chunks with matching ID and hash: can be retained if chunking rules, embedding profile, and semantic metadata are unchanged.
- Chunks with changed content: generate new embeddings and replace corresponding records.
- Chunks absent from the new version: add to deletion list.
- Newly introduced chunks: generate embeddings and add to index.

However, edits near the start of a document can shift chunk boundaries, changing many downstream chunks even after a minor edit. When chunking relies on position or fixed size, compare content-plus-context hashes and verify metadata. If document structure or chunking profile changes substantially, re-indexing the whole document is usually easier to control.

Never reuse an old vector solely because text looks similar. If the embedded input text changed due to added headings, updated semantic metadata, or changed normalization rules, regenerate vectors for affected chunks.

## 10. Observing Deletions and Verifying Outcomes

An update workflow is trustworthy only when you can track what was added, published, retired, and deleted.

Record the following details:

- Document ID, old version, and new version.
- Task ID and indexing generation.
- Expected, successfully written, and verified chunk counts.
- Start/end timestamps for each stage.
- Target chunk IDs to delete, deleted IDs, and retry counts.
- Current ACTIVE status in the catalog.
- Errors from the embedding service, vector store, or catalog.
- Elapsed time from new version publication until old data is fully purged.

Useful metrics:

| Metric | Meaning |
|---|---|
| Indexing success rate | Share of indexing tasks completing successfully |
| Replacement duration | Time from receiving new version until publication |
| Cleanup lag | Delay from retiring an old version until deletion finishes |
| Stale chunk count | Old chunks still lingering in the vector store |
| Duplicate version retrieval | Frequency of queries returning chunks from multiple versions of the same document |
| Retry count | Number of retries across writes or deletes |
| Active chunk count | Chunks currently eligible for retrieval per catalog |

Logs need correlation IDs linking ingest, embedding, vector writes, ACTIVE switches, and cleanup. Avoid logging document text or personal data unnecessarily; use IDs and minimal metadata for diagnostics.

### 10.1. Post-replacement checks

Before closing the task, verify:

1. Catalog designates exactly one ACTIVE version for the document.
2. The new version has the expected chunk count or variances are explained.
3. Test queries locate the new content using representative questions.
4. Results contain no chunks from RETIRED versions.
5. Citations point to the new source and version.
6. Tenant and access-control filters remain enforced.
7. Old-chunk deletion completed or has a clear retry state.
8. Process can recover or resume if interrupted.

Never check only vector count in the store. A matching count does not prove chunks belong to the right document, version, or remain retrievable.

## 11. Strategy Selection Guidelines

- **Simple experiments, downtime acceptable:** delete old first then ingest new, provided the canonical source can always be re-indexed.
- **Applications requiring continuous retrieval:** write new version, verify, then switch ACTIVE; clean up old versions via background job.
- **Large-scale re-indexing:** build a new index generation, verify, and switch alias or active pointer.
- **Frequent partial updates:** track chunk IDs/hashes and replace only changed parts when chunking rules and metadata are stable.
- **Data requiring on-demand deletion:** disable retrieval immediately, then purge vectors, stored content, caches, and copies per policy.

Regardless of approach, establish a single authoritative state source for active versions, store chunk lists per version, and build retryable cleanup jobs. With Spring AI, ``VectorStore`` offers a unified integration point for add and delete operations, whereas filtering, updates, aliases, and consistency guarantees depend on the specific vector store. Verify implementation capabilities before finalizing operational workflows.

A well-designed version replacement process keeps RAG retrieving currently valid content, prevents mixing stale and fresh evidence, and recovers cleanly when an indexing or cleanup step fails. That directly improves answer reliability and the explainability of data sources used by the application.
