# Designing Idempotent Data Re-ingestion Without Duplicate Records

An ingestion pipeline often runs multiple times throughout the lifecycle of a knowledge base: initial document loading, scheduled synchronization, handling webhooks that signal source changes, retrying after errors, or recovering after a deployment. If every run generates new IDs for each chunk and calls VectorStore.add without checking the previous state, the same document can produce multiple vector records. These duplicates consume storage, cause repeated search results, increase embedding costs, and make data deletion or updates difficult to control.

Idempotent ingestion design ensures that re-ingesting with the same input produces a final state equivalent to the previous run. When the source changes, the pipeline only updates the affected parts, creates new chunks, and cleans up chunks that no longer exist. To achieve this, you need to manage source identifiers, content fingerprints, parser/chunker/model versions, a manifest of expected chunks, and the status of each write step.

In Spring AI, Document combines content with metadata and VectorStore provides add, delete, and search operations. However, the behavior when calling add on a Document with an existing ID depends on the vector store implementation. Therefore, idempotency must be designed at the pipeline level and verified against the actual backend.

## 1. Why Does Repeated Ingestion Create Duplicate Records?

A simple pipeline typically performs:

1. Read the source document.
2. Split the document into chunks.
3. Create a Document for each chunk.
4. Call EmbeddingModel and write to VectorStore.

If each run generates random IDs or lets Document auto-generate a new ID, the same chunk can be stored under multiple identifiers:

~~~text
Run 1:
id = 9f1a...
content = "The warranty period is twelve months."

Run 2:
id = 4c82...
content = "The warranty period is twelve months."
~~~

The vector store sees two Documents with different IDs, even though the content is identical. Search may return both passages; topK gets occupied by duplicates, and users assume that multiple sources confirm the same information.

Even when IDs are stable, errors can still occur if the backend does not upsert duplicate IDs, if the pipeline writes concurrently from two workers, or if old chunks are not deleted when the document structure changes. Generating deterministic IDs alone is not enough to guarantee idempotency.

## 2. Defining an Idempotent State

An ingestion operation is considered idempotent when re-running the same input and the same processing configuration does not create extra records beyond the expected state. If the source has not changed, subsequent runs should recognize that the data has already been processed and skip unnecessary work.

For example:

| Scenario | Expected Outcome |
|---|---|
| Ingest the same source twice, unchanged | Current chunk count does not increase |
| Retry after a write timeout | No duplicates created; verify IDs before rewriting |
| Content of one section changes | Update or replace the affected chunks |
| A section is deleted | Old chunks of that section are no longer retrieved |
| Parser or chunker changes version | Regenerate the chunk set under the new version and clean up old data |
| Two jobs receive the same source concurrently | Only one job is allowed to publish the active version |
| Job fails mid-way | Can resume or re-run without duplicating data |

Idempotency describes the final state of the workflow, not a requirement that every internal step runs only once. For example, an embedding request may be resent after a timeout; what matters is that the final stored result has no duplicates and the pipeline can determine which operations succeeded.

## 3. Distinguishing Source, Revision, and Chunk

You should not use a single identifier for all levels. A pipeline needs at least three concepts:

- **sourceId:** stable identifier of the document or data source, such as a document code in the business system.
- **sourceRevision:** version, revision, or fingerprint of the source content at a given point in time.
- **chunkId:** identifier of a unit of content after the parser and chunker have processed it.

You can add ingestionRunId to identify a single run, but you should not include a random run ID in chunkId if you want subsequent runs to recognize the same chunk.

| Field | Scope | Used For |
|---|---|---|
| sourceId | Source | Grouping all chunks belonging to the same document |
| sourceRevision | Source version | Detecting when source content changes |
| contentHash | Source or chunk | Comparing normalized content |
| chunkerVersion | Splitting rules | Recognizing chunk boundary changes |
| embeddingModelVersion | Vector | Recognizing embedding space changes |
| chunkLogicalKey | Chunk | Identifying the position/semantics of the chunk |
| chunkId | Chunk | Storage key passed to Document |
| ingestionRunId | Run | Tracking logs, retries, and metrics |

For example, a Markdown file has sourceId policy-refund. When its content changes, a new sourceRevision is created. Chunks can still keep their logical keys by section, while contentHash changes so the pipeline knows it needs to regenerate embeddings.

## 4. Computing Fingerprints to Detect Changes

A fingerprint is a hash value computed from normalized data. It helps the pipeline compare the current source with the previous ingestion without having to re-embed every chunk.

A source-level contentHash can be computed from:

- Extracted text content normalized according to stable rules.
- Source attributes that affect searchable content.
- Parser version if parsing output can vary across parser versions.

At the chunk level, chunkHash should reflect the actual content sent to EmbeddingModel, including heading context if the pipeline prepends headings to the chunk. If metadata affects the embedded content, it must also be reflected in the corresponding fingerprint.

Java example for computing SHA-256:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class Fingerprints {

    private Fingerprints() {
    }

    public static String sha256(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] bytes = digest.digest(
                value.getBytes(StandardCharsets.UTF_8)
            );
            return HexFormat.of().formatHex(bytes);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(
                "SHA-256 is unavailable", exception
            );
        }
    }
}
~~~

Normalization must follow clear rules. For example, normalizing newlines from CRLF to LF can avoid treating a line-ending change as a content change. However, do not strip punctuation, whitespace inside code, numbers, or meaningful characters if they alter the embedded content.

Do not compute hashes from metadata that changes per run, such as ingestedAt or ingestionRunId. Including a timestamp in the fingerprint makes the same document always appear new, causing the pipeline to lose its ability to skip unchanged data.

## 5. Choosing a Chunk Identification Strategy

There are two common ways to construct IDs, each serving a different update strategy.

### 5.1. Stable ID Based on Logical Location

The ID is generated from sourceId, tenant, and the chunk's logical key, without including contentHash:

~~~text
tenant-a | policy-refund | section:eligibility
tenant-a | policy-refund | section:processing-time
~~~

When section content changes, the chunk keeps the same ID. The pipeline needs to update the content and embedding at that ID. This approach is convenient when the backend supports upsert or the application has a controlled replacement operation.

Limitation: if the backend does not support upsert, the pipeline must perform delete/add or use a dedicated update API. You need to handle the case where the delete succeeds but the add fails.

### 5.2. ID Tied to Content Fingerprint

The ID is generated from sourceId, logical key, and chunkHash:

~~~text
policy-refund | section:eligibility | hash:ab12...
~~~

When content changes, a new ID is created. The pipeline writes the new chunk, verifies success, and then deletes the old chunk. This approach fits versioned replacement or blue/green strategies, but requires a manifest to know which old IDs must be cleaned up.

### 5.3. Comparing the Two Strategies

| Criterion | Stable ID by Logical Key | ID Tied to Content Hash |
|---|---|---|
| Unchanged content | Keeps ID and can be skipped | Keeps ID if hash is unchanged |
| Changed content | Updates the same ID | Creates a new ID |
| Backend requirement | Needs upsert or replacement mechanism | Needs new add and cleanup of old IDs |
| Rollback | Needs separate copy or history | Can keep the old version until activation completes |
| Cleaning up disappeared chunks | Needs manifest comparison | Needs manifest comparison |
| Best suited for | Sources needing one active copy and a backend with reliable updates | Safely rolling out a new version |

Do not mechanically concatenate sourceRevision into the ID without a cleanup policy for old versions. Doing so creates new IDs on every source change and can leave all old vectors behind.

## 6. Generating Deterministic IDs in Java

If you need a stable string ID from a logical key, you can use a deterministic UUID:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

public final class ChunkIds {

    private ChunkIds() {
    }

    public static String stableId(
            String tenantId,
            String sourceId,
            String chunkerVersion,
            String logicalKey) {

        String key = String.join(
            "|",
            tenantId,
            sourceId,
            chunkerVersion,
            logicalKey
        );

        return UUID.nameUUIDFromBytes(
            key.getBytes(StandardCharsets.UTF_8)
        ).toString();
    }
}
~~~

A UUID generated from the same input string will have the same value. You must normalize how tenantId, sourceId, and logicalKey are formatted before joining them so two representations of the same entity do not produce two different IDs.

Do not use chunkIndex alone as the logical key if the chunker can shift boundaries. Inserting a paragraph at the beginning of a document can shift the index of every subsequent chunk even if their content has not changed. For structured documents, logicalKey can be based on a section ID, normalized heading path, or business ID. For unstructured data, a content hash combined with source position may be more suitable, though you must accept that small edits can generate new IDs.

## 7. Manifest as the Source of Truth for Active Chunks

The pipeline needs to know which chunks a source currently has and which version is published. The manifest stores the expected state to compare against what has been written.

A source-level manifest can include:

| Field | Meaning |
|---|---|
| sourceId | Source identifier |
| sourceRevision | Current source revision |
| sourceHash | Source content fingerprint |
| parserVersion | Parser version |
| chunkerVersion | Splitting rules version |
| embeddingModel | Model that generates vectors |
| activeGeneration | Data generation currently being queried |
| expectedChunkCount | Number of expected chunks |
| completedChunkCount | Number of chunks verified as successfully written |
| ingestionStatus | PENDING, PROCESSING, READY, FAILED, or equivalent status |
| updatedAt | Timestamp when the manifest was updated |

A chunk manifest can store:

- chunkId and chunkLogicalKey.
- chunkHash.
- chunkIndex or source position.
- sourceId and generation.
- embedding/write status.
- timestamp of successful verification.

The manifest can live in a relational database or a durable state store. You should not keep the manifest only in worker RAM because a process can stop mid-way and lose information about which chunks were already written.

## 8. Comparison Workflow Before Generating Embeddings

When a source is received again, the pipeline should check in order:

1. Determine sourceId and tenant from a trusted source.
2. Read the source and compute sourceHash.
3. Compare sourceHash with the current manifest.
4. If the content and parser/chunker/model versions are all unchanged, mark the source as requiring no processing.
5. If there are changes, parse and chunk according to the selected configuration.
6. Compute chunkHash and logical key for each chunk.
7. Compare the new chunk set with the old manifest to classify unchanged, changed, added, and removed chunks.
8. Generate embeddings only for the chunks that require it.
9. Write and verify the new data.
10. Publish the new manifest, then clean up old data according to the chosen strategy.

The key point is skipping embedding when data has not changed. This reduces requests to the provider, token cost, and ingestion time. If you only compare sourceHash and ignore the chunker or embedding model version, the pipeline can keep vectors that no longer match the new configuration.

## 9. Classifying Chunks Across Two Ingestion Runs

Suppose the old manifest contains ID set A and the new manifest after chunking contains ID set B:

- **Unchanged:** identical ID and chunkHash.
- **Changed:** identical logical key but different chunkHash.
- **Added:** present in B but not in A.
- **Removed:** present in A but no longer in B.

For example:

| Logical Key | Old Manifest | New Manifest | Action |
|---|---|---|---|
| section:intro | hash-a | hash-a | Keep unchanged, skip embedding |
| section:eligibility | hash-b | hash-c | Update or replace |
| section:fees | Not present | hash-d | Create new |
| section:old-process | hash-e | Not present | Delete or mark inactive |

If you do not have a stable logical key, you can compare by chunkId or hash. However, changing the chunker can cause many chunks to be classified as added/removed even when the content is similar. Treat chunkerVersion as part of the generation configuration and proactively regenerate the chunk set when the version changes.

## 10. Writing Documents with Explicit ID and Metadata in Spring AI

After determining the chunks to write, create a Document with a stable ID and metadata for traceability:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

Map<String, Object> metadata = new LinkedHashMap<>();
metadata.put("sourceId", sourceId);
metadata.put("sourceRevision", sourceRevision);
metadata.put("chunkId", chunkId);
metadata.put("chunkHash", chunkHash);
metadata.put("chunkIndex", chunkIndex);
metadata.put("generation", generation);
metadata.put("tenantId", tenantId);

Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();
~~~

Then you can send the Document to VectorStore:

~~~java
vectorStore.add(List.of(document));
~~~

An explicitly assigned ID helps the pipeline reconcile and verify records. However, do not assume that calling add with an existing ID always updates the old record. One backend might upsert, while another might reject duplicates or handle them according to its own rules. You must check the implementation and test repeated write behavior before relying on stable IDs.

If the backend does not support upsert in the required manner, you can build a custom adapter that performs a replacement operation or use a new generation strategy. Do not update metadata or content directly in the backend while skipping the embedding regeneration step when the text has changed.

## 11. Two Ways to Replace Data When Chunks Change

### 11.1. Delete Then Re-add

For small sources and backends with reliable delete-by-ID operations, the pipeline can:

1. Identify old IDs that need replacement.
2. Delete the old IDs.
3. Generate embeddings and write the new Documents.
4. Verify the new records.
5. Update the manifest.

The advantage is simplicity and avoiding two versions with the same logical key after completion. The disadvantage is that if the delete succeeds but creating the new records fails, data can temporarily disappear. If you delete the entire source before reloading, a mid-run failure can eliminate all retrievability for that document.

Therefore, you should not delete the entire active generation before the new generation is ready, unless the business accepts a period with missing data.

### 11.2. Write a New Generation Then Switch Active

For critical documents, create an independent new generation:

1. Generate a new generationId.
2. Write all chunks into the new generation with generationId metadata.
3. Verify record count, IDs, content, and searchability.
4. Update the manifest so the new generation becomes active.
5. Query only the active generation.
6. Delete the old generation after a retention period or once rollback is no longer needed.

This approach reduces the risk of publishing a partially written dataset. Switching active is typically managed in the manifest database or query configuration; do not assume vector writes and manifest updates happen within the same transaction.

The generation filter must be constructed server-side. If a query forgets to filter by generation, users may receive both old and new content. Check every search path, including lookup-by-ID APIs.

## 12. Handling Chunks Removed from the Source

A common bug is only adding or updating new chunks without deleting chunks that disappeared. For example, an old document had five sections, and the new document only has four. If the pipeline only writes the four new chunks, the chunk from the fifth section may still be returned in searches.

The new manifest is the basis for identifying removed chunks:

~~~text
oldChunkIds = {A, B, C, D, E}
newChunkIds = {A, B, D, F}

unchanged = {A, D}
removed   = {C, E}
added     = {F}
~~~

Only delete IDs belonging to the right sourceId and target generation. Do not delete based on chunkIndex alone because multiple sources can share the same indices. If the backend does not support safe filter deletes, retrieve the list of IDs from the manifest and delete in batches.

When a source is completely deleted, create a tombstone in the manifest so the pipeline knows this is a deletion request rather than a source-read error. Then delete or deactivate all chunks for that sourceId, verify no results remain, and record the completion timestamp.

## 13. Managing Job State and Retries

An ingestion job should have clear enough states to resume after failure:

| Status | Meaning |
|---|---|
| DISCOVERED | Source needing processing has been discovered |
| CLAIMED | A worker has claimed ownership to process the source |
| EXTRACTING | Reading and extracting content |
| CHUNKING | Creating chunks and fingerprints |
| EMBEDDING | Calling EmbeddingModel |
| WRITING | Writing to VectorStore |
| VERIFYING | Checking written data |
| READY | New generation has been verified and published |
| FAILED | Error requiring handling or retry |
| SUPERSEDED | Job replaced by a newer revision |

When retrying, it is not always necessary to rerun every step. The pipeline can read the manifest and per-chunk status to skip parts already verified as successful. However, do not rely solely on the state written by a worker before calling the backend; a timeout can occur after Redis or the database succeeded in writing, but before the application received the response.

When it is unclear whether a write succeeded, query by ID to check or use an idempotent backend API before resending. If the backend cannot verify by ID through the common abstraction, a dedicated adapter or administrative query is needed.

## 14. Preventing Two Workers from Processing the Same Source

Two concurrent jobs can read the same old revision, create new generations, and overwrite each other's manifests. You need a claim or locking mechanism keyed by sourceId:

- Use a unique constraint or lease in the job table.
- Use optimistic locking with the manifest revision.
- Use a distributed lock with a TTL if appropriate for the infrastructure.
- Verify that the job still holds the lease before publishing the generation.
- Use sourceRevision to prevent an older job from overwriting the result of a newer revision.

Example claim logic:

~~~text
claim(sourceId, requestedRevision):
    read current manifest and lock
    if another worker holds an active lease:
        return BUSY
    if requestedRevision is older than latest revision:
        return SUPERSEDED
    create lease with ownerId and expiresAt
    return CLAIMED
~~~

A lease needs an expiration time and a renewal mechanism for long-running jobs. When a worker dies, the lease expires so another job can continue. When an old worker comes back after its lease has expired, it must verify its owner token or revision before writing the manifest; it must not continue publishing data based on an expired claim.

Do not use in-memory JVM locks to coordinate multiple instances. Local locks only protect threads within the same process and do not prevent another replica from processing the same source.

## 15. Handling Parser, Chunker, and Embedding Model Changes

Even when the source file has not changed, vector results may still need regeneration when pipeline configuration changes:

| Change | Reprocessing Needed? | Reason |
|---|---|---|
| Parser changes extraction logic | Usually yes | Input text may change |
| Chunker changes size or boundaries | Yes | Chunk set and IDs may change |
| Rules for prepending heading/metadata to text change | Yes | Embedded content changes |
| Embedding model or model version changes | Yes | Vectors belong to a different embedding space |
| Embedding dimensions change | Yes | Vector index/schema is no longer compatible |
| Only descriptive metadata not part of embedding changes | Depends on policy | May only need a metadata update |
| Only ingestedAt changes | No embedding needed | This is operational info, not content |

Store parserVersion, chunkerVersion, embeddingModel, and related configuration in the manifest. A pipeline fingerprint can be computed from these versions to determine whether the current generation is still valid.

When changing the embedding model, do not mix old and new vectors in the same index if they do not share the same representation space. Create a new generation or index, re-embed documents, test retrieval, and then shift traffic.

## 16. Application-Level Ingestion Orchestrator Example

The example below illustrates the orchestration structure, not a built-in Spring AI API. The repository, manifest, and vector store adapter components are implemented by the application:

~~~java
public IngestionOutcome ingest(Source source) {
    SourceManifest current = manifestRepository.find(source.id());

    String sourceHash = fingerprintService.hashSource(source);
    String pipelineVersion = pipelineConfig.fingerprint();

    if (current != null
            && current.sourceHash().equals(sourceHash)
            && current.pipelineVersion().equals(pipelineVersion)
            && current.status() == IngestionStatus.READY) {
        return IngestionOutcome.unchanged(source.id());
    }

    Lease lease = ingestionLock.claim(
        source.id(),
        source.revision()
    );

    if (!lease.acquired()) {
        return IngestionOutcome.busy(source.id());
    }

    try {
        List<PreparedChunk> desiredChunks =
            chunkPipeline.prepare(source);

        ChunkPlan plan = chunkPlanner.compare(
            current,
            desiredChunks
        );

        Generation generation =
            generationService.prepare(source, plan);

        generationService.writeChangedChunks(generation, plan);
        generationService.verify(generation, plan);
        generationService.activate(generation);
        generationService.cleanupSuperseded(source.id(), generation);

        return IngestionOutcome.completed(
            source.id(),
            generation.id()
        );
    } finally {
        ingestionLock.release(lease);
    }
}
~~~

In a real implementation, you need to handle lease expiration, exceptions, retries, manifest persistence, and per-chunk verification. The finally block only illustrates releasing the lock; if the worker no longer owns the lease, the release operation must check the owner token so it does not delete a new worker's lease.

The key part of the orchestrator is comparing sourceHash and pipelineVersion before calling embedding. When unchanged, the pipeline exits early. When changed, it plans the expected chunk set, writes and verifies the new generation, and only then publishes it.

## 17. Verification Checkpoints After Writing

A completed add call does not mean the entire pipeline is complete. You must verify:

- Every expected chunk has the correct ID.
- Stored content matches normalized chunkText.
- Metadata has the correct sourceId, sourceRevision, generation, and chunkHash.
- Vectors are indexed with the correct dimensions.
- No IDs exist outside the current manifest.
- Deleted chunks are no longer retrieved.
- Sample queries find the new content and do not return old versions.

With PGvector, you can use read-only queries by ID or source metadata to reconcile. With Redis, you can use the Search index or an appropriate administrative API by ID. Maintain a dedicated verification adapter per backend because the VectorStore abstraction does not guarantee a common API for reading Documents by ID.

If writing in batches, the backend may partially succeed before the batch reports an error. Persist results per chunk or re-verify all expected IDs before retrying. Do not assume batch add is atomic across all vector stores.

## 18. Measuring Effectiveness and Detecting Duplicates

Track these metrics:

| Metric | Meaning |
|---|---|
| sourceIngestCount | Number of sources received for processing |
| unchangedSourceCount | Number of sources skipped due to no changes |
| chunkExpectedCount | Number of expected chunks |
| chunkUnchangedCount | Number of reused chunks |
| chunkAddedCount | Number of new chunks |
| chunkUpdatedCount | Number of changed chunks |
| chunkRemovedCount | Number of chunks needing cleanup |
| embeddingRequestCount | Number of embedding generation requests |
| vectorWriteCount | Number of write operations |
| retryCount | Number of retries |
| duplicateDetectedCount | Number of duplicate records detected |
| generationVerifyFailureCount | Number of generations failing verification |

An unchanged source should have embeddingRequestCount close to zero after the initial ingestion, unless cache or model rules require reprocessing. If sourceHash and pipelineVersion are identical yet the chunk count in the store keeps growing after every run, IDs may be unstable or the backend may not handle duplicate IDs as expected.

Duplicates can be detected by the combination of sourceId, generation, chunkHash, or logicalKey. Do not use identical content across the entire store as an automatic deletion criterion, because two independent documents can legitimately contain the same paragraph.

## 19. Testing Idempotency

Test the following cases against a real backend or compatible test container:

1. Ingest a source for the first time and record the chunk count.
2. Re-ingest the exact same source; the active chunk count does not increase.
3. Simulate a timeout after the backend has written; retry creates no duplicates.
4. Modify one paragraph; only the affected chunks are regenerated or replaced.
5. Delete a section; old chunks are no longer found.
6. Change chunkerVersion; a new generation is created and the old generation is cleaned up according to policy.
7. Change embeddingModel; vectors are regenerated in the new space.
8. Two workers receive the same sourceId concurrently; only one worker publishes the active version.
9. Job fails after partial writes; the next run resumes and converges to the expected manifest.
10. Delete the source; a tombstone leads to deleting all chunks belonging to that source.

Do not compare record counts alone. Compare the ID set, hashes, metadata, generation, and search results. Two stores with the same record count can still hold wrong content or leftover old chunks.

## 20. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Generating random UUIDs on every ingestion | Same chunk creates multiple records | Use deterministic IDs from logical keys |
| Assuming VectorStore.add always upserts | Retries may be rejected or create duplicates | Check semantics per backend |
| Comparing only sourceHash | Misses parser, chunker, or model changes | Also compare pipelineVersion |
| Using chunkIndex as the sole ID | Edits at the start of a document shift IDs | Use a more stable logical key |
| Not storing a manifest | Unknown which old chunks need deletion | Persist the published set of IDs and hashes |
| Only adding new chunks | Deleted chunks remain retrievable | Diff old set against desired set |
| Deleting old data before writing new data | Failed jobs can make documents vanish | Use generations and activate after verification |
| Blindly retrying after timeout | Unknown whether the previous operation succeeded | Check by ID before retrying |
| Locking only within the JVM | Workers on other replicas still run concurrently | Use a shared lease/lock |
| Publishing manifest before writes finish | Queries see a generation missing data | Activate only after verify |
| No tombstone | Source is deleted but vectors remain | Model deletion as a lifecycle event |

## 21. Safe Repeated Ingestion Workflow

~~~mermaid
flowchart TD
    A["Receive source event"] --> B["Claim lease by sourceId"]
    B --> C["Read source and compute sourceHash"]
    C --> D{"Hash and pipelineVersion unchanged?"}
    D -->|Yes| E["Mark unchanged and finish"]
    D -->|No| F["Parse and create expected chunks"]
    F --> G["Compute chunkId and chunkHash"]
    G --> H["Compare old and new manifests"]
    H --> I["Generate embeddings for changed chunks"]
    I --> J["Write new generation"]
    J --> K["Verify IDs, content, metadata, and search"]
    K --> L{"Generation valid?"}
    L -->|No| M["Record error and retry with control"]
    L -->|Yes| N["Activate new manifest"]
    N --> O["Clean up old chunks/generation"]
    O --> P["Mark READY and release lease"]
    M --> Q["Keep old generation active"]
~~~

This workflow ensures old data can still serve searches while the new generation is being prepared. If the source is unchanged, the pipeline does not need to generate embeddings or rewrite vectors. If there are changes, only the necessary chunks are processed, and old data is cleaned up only after the new version has been verified.

## 22. Principles for Applying in Spring AI

When designing data re-ingestion without creating duplicate records, apply the following:

1. Create a stable sourceId and distinguish sourceRevision from ingestionRunId.
2. Compute sourceHash and chunkHash from rule-based normalized content.
3. Track parserVersion, chunkerVersion, and embeddingModel in the manifest.
4. Use a logical key or content hash to generate deterministic chunk IDs.
5. Compare the old manifest with the expected chunk set to identify unchanged, changed, added, and removed items.
6. Generate embeddings only for content or configuration that actually changed.
7. Do not assume VectorStore.add has identical upsert semantics across all backends.
8. Verify IDs, content, metadata, and retrievability before publishing a generation.
9. Clean up old chunks and handle tombstones when a source or section is deleted.
10. Use leases, optimistic locking, or a shared coordination mechanism to prevent competing ingestions.
11. Retry based on verified state rather than blindly resending after timeouts.
12. Monitor chunk counts, embedding requests, duplicate records, and verification failures.

An idempotent ingestion pipeline does more than avoid calling add twice. It manages the expected state of each source, knows what data already exists, what has changed, and what must be removed. By combining fingerprints, manifests, stable IDs, backend verification, and controlled generation publishing, a Spring AI application can repeatedly synchronize documents without bloating the vector store with duplicate records.
