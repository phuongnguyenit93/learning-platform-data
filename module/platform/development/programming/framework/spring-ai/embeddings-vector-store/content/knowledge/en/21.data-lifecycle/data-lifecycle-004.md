# Deleting Removed Source Passages and Reconciling Residual Data

When a source document is modified, replaced, or deleted, chunks generated from the old version may remain in the vector store. Users continue finding content removed from the source, outdated information, or passages no longer permitted for use. This is residual data (orphan or stale data), and it degrades both retrieval quality and retention compliance.

To handle this properly, the ingestion pipeline must know which source each chunk came from, which version it belongs to, and which manifest manages it. After each complete sync, the system compares the expected chunk set against stored chunks, deletes invalid IDs, and reverse-checks to detect vectors lacking management records. When deleting an entire document, you need a tombstone workflow, immediate retrieval blocking, deletion by ID, backend verification, and tracking of copies across caches, secondary indexes, replicas, and backups.

Spring AI provides deletion operations in VectorStore, but does not automatically manage the lifecycle of data sources. The application must build manifests, identification rules, synchronization, retries, and verification tailored to backend characteristics. This lesson focuses on Spring AI embeddings/vector store systems, where content, embeddings, and metadata are all derived data that must be managed consistently.

After this lesson, you will be able to:

- Identify stale chunks and orphan vectors after a source changes or is deleted.
- Design a manifest to reconcile sources, versions, chunks, and vector IDs.
- Use stable IDs and content hashes to accurately detect changes.
- Build a reconciliation workflow that can be re-run safely.
- Delete removed chunks by ID and verify residual data.
- Use tombstones to block retrieval while awaiting physical deletion.
- Handle full syncs, incremental syncs, and out-of-order events.
- Protect data when ingestion fails mid-way or the backend has eventual consistency.
- Track deletions across secondary indexes, caches, replicas, backups, and logs.

## 1. Why Do Old Chunks Remain After a Source Changes?

Suppose document policy-v4 has 12 chunks. An update reduces the document to 9 chunks because three passages were removed. If the pipeline only calls add for the 9 new chunks without reconciling against the old manifest, the three old chunks remain in the vector store. Similarity search can still return those passages.

Similarly, if a file is removed from the source repository while the pipeline only processes remaining files, vectors of the missing file stay in the index. This is a common bug when ingestion only has an add/update path without reconciliation and deletion steps.

| Source Change | Derived Data State | Required Action |
|---|---|---|
| Content unchanged | Chunks and embeddings remain valid | Keep as-is, avoid re-embedding |
| A passage changed | Old chunk may no longer be valid | Write new chunk and delete old ID |
| Chunking changed | Chunk boundaries and count changed | Reconcile all IDs of the document |
| Document deleted | All chunks belonging to the document become stale | Tombstone and delete all chunks |
| Source access revoked | Users must no longer see content | Block retrieval immediately, then delete per policy |
| Source temporarily unreachable | Unknown whether source was deleted | Do not treat access errors as deletion signals |
| Sync only read partially | Inventory is incomplete | Do not run mark-and-sweep on a failed snapshot |

You must distinguish "source no longer exists" from "could not read source in this run." Timeouts, pagination errors, permission errors, or temporary source API outages are not proof that a document was deleted.

## 2. Identifying the Source of Truth and Reconciliation Units

Before deleting, determine which system is the source of truth. That could be object storage, a CMS, a Git repository, a business database, or a document management system.

A data model should distinguish:

| Identifier | Scope | Example |
|---|---|---|
| source_id | Logical source stable across versions | handbook/security-policy |
| source_version | Version or revision of the source | revision 42 |
| document_id | Document within a version | handbook/security-policy@42 |
| chunk_id | A chunked passage | handbook/security-policy@42#chunk-07 |
| content_hash | Fingerprint of normalized content | SHA-256 |
| ingestion_run_id | A single source processing run | run-2026-11-29-001 |
| tenant_id | Data scope | tenant-42 |

Do not use random vector IDs without storing a reverse mapping back to source_id and document_id. Without knowing which source a vector belongs to, precise deletion and auditing become difficult or impossible.

### 2.1. Manifest as the Derived Data Ledger

The manifest records the chunks the pipeline expects to be stored. It answers:

- Which sources have been ingested?
- Which version was processed successfully?
- Which chunk IDs belong to that version?
- Which hashes have been embedded?
- Which chunks are active, pending delete, or deleted?
- Which backend did the last reconciliation verify?

Example relational manifest structure:

~~~sql
CREATE TABLE ingestion_source (
    tenant_id          varchar(100) NOT NULL,
    source_id          varchar(500) NOT NULL,
    current_version    varchar(200),
    current_run_id     varchar(100),
    lifecycle_state    varchar(30) NOT NULL,
    updated_at         timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, source_id)
);

CREATE TABLE ingestion_chunk (
    tenant_id          varchar(100) NOT NULL,
    source_id          varchar(500) NOT NULL,
    document_id        varchar(500) NOT NULL,
    chunk_id           varchar(700) NOT NULL,
    source_version     varchar(200) NOT NULL,
    content_hash       char(64) NOT NULL,
    lifecycle_state    varchar(30) NOT NULL,
    ingestion_run_id   varchar(100) NOT NULL,
    indexed_at         timestamptz,
    deleted_at         timestamptz,
    PRIMARY KEY (tenant_id, chunk_id)
);

CREATE INDEX ingestion_chunk_source_idx
    ON ingestion_chunk (tenant_id, source_id, lifecycle_state);
~~~

This is an illustrative schema. You can use a different database or an object-based manifest, but ensure reverse lookup from source_id to all chunk_id values is fast and accurate.

### 2.2. Metadata in Document

Every Document saved to VectorStore should carry sufficient metadata for tracing and deletion:

~~~java
Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata("tenant_id", tenantId)
    .metadata("source_id", sourceId)
    .metadata("document_id", documentId)
    .metadata("source_version", sourceVersion)
    .metadata("content_hash", contentHash)
    .metadata("ingestion_run_id", runId)
    .metadata("lifecycle_state", "ACTIVE")
    .build();
~~~

Not every metadata field needs to be returned to users. Store fields needed for filtering, auditing, and reconciliation in the backend payload/metadata, while restricting exposure back to the presentation layer.

The manifest is the authoritative ledger; metadata in the vector store is a copy serving queries and reconciliation. Do not rely solely on vector store metadata to decide whether a source was deleted, because the very data needing deletion may be corrupted or missing metadata.

## 3. Choosing a Chunk Identification Strategy

Stable IDs help identify the exact data needing updates or deletion.

### 3.1. ID by Chunk Position

Example:

    chunk_id = source_id + document_id + chunk_index

Pros:

- Easy to generate and look up.
- Same position usually keeps the same ID across ingestion runs.
- Easy to upsert new content into the same ID.

Cons:

- Inserting a passage at the start of a document can shift positions of all subsequent chunks.
- The ID does not indicate whether content changed.
- Changing chunking strategy can cause many old IDs to no longer correspond.

If using position-based IDs, you still must store content_hash and compare manifests to know which chunks actually changed.

### 3.2. ID by Content Hash

Example:

    chunk_id = hash(source_id + normalized_chunk_content)

Pros:

- Identical content can produce the same ID within the same source scope.
- Content changes generate a new ID.
- Can avoid re-embedding unchanged passages.

Cons:

- Identical content in two different locations can be unintentionally merged.
- Changing normalization alters IDs.
- Hash alone cannot represent order or position.

You can combine source_id, document_id, section path, chunk index, and content hash to form a suitable identifier. Do not use a global content hash as the ID if two independent sources need separate lifecycles.

### 3.3. Storing Both Identity and Fingerprint

A practical model typically uses:

- chunk_id: stable logical identifier of the chunk within the source.
- content_hash: determines whether chunk content changed.
- source_version: identifies the source revision.
- chunking_version: identifies the splitting algorithm version.
- embedding_model_version: identifies the vector space.

When the chunking strategy or embedding model changes, the pipeline must treat it as a versioned regeneration of derived data rather than silently mixing old and new vectors.

## 4. Reconciling via Set Comparison

For a complete ingestion of a source, you can express:

- Expected: set of chunk IDs produced from the current source snapshot.
- Existing: set of chunk IDs marked active in the manifest.
- Missing: IDs present in Expected but not yet in the manifest/backend.
- Stale: IDs present in Existing but no longer in Expected.
- Unchanged: IDs present in both sets with unchanged content_hash.
- Changed: IDs present in both sets with differing content_hash.

| Group | Condition | Action |
|---|---|---|
| Unchanged | Same ID and same hash | Keep vector, do not re-embed |
| New | Only in Expected | Embed and write new |
| Changed | Same ID, different hash | Upsert new vector or create new version |
| Stale | Only in Existing | Delete old vector after snapshot is validated |
| Missing in backend | Manifest says active but missing in backend | Rewrite or flag error for retry |
| Orphan in backend | Backend has vector unknown to manifest | Quarantine, investigate, then delete per policy |

Example:

~~~text
Existing = {c1, c2, c3, c4, c5}
Expected = {c1, c2, c4, c6}

Unchanged = {c1, c2, c4}
Stale     = {c3, c5}
New       = {c6}
~~~

In this example, c3 and c5 must be excluded from results after confirming the new snapshot is complete. c6 must be written to the store. There is no need to regenerate embeddings for c1, c2, and c4 if both hashes and embedding profile are unchanged.

### 4.1. Single-Source Reconciliation Workflow

1. Acquire a lock or lease for tenant_id + source_id to prevent two jobs from processing the same source concurrently.
2. Read a consistent snapshot of the source and retrieve source_version.
3. Verify snapshot completeness: full pagination, no parser errors, unclipped file, and all required sections read.
4. Chunk content using an explicit chunking_version.
5. Build the Expected set along with content_hash.
6. Read the Existing manifest for source_id.
7. Compute Unchanged, New, Changed, and Stale.
8. Write New/Changed to VectorStore in bounded batches.
9. Verify new IDs were accepted by the backend and are queryable per the store's consistency model.
10. Update the manifest and transition data state per the publishing policy.
11. Delete Stale by ID or move to tombstone prior to physical deletion.
12. Reconcile the manifest against the backend again, record the reconciliation result, and release the lease.

Do not delete Stale before knowing the new snapshot is complete. If the parser halts mid-document and only produces 4 out of 10 chunks, treating the remaining 6 chunks as stale will erase valid data.

### 4.2. Mark a Run Complete Only After Conditions Are Met

An ingestion run is considered complete only when:

- The source was fully read at a defined snapshot/version.
- All required pages, objects, or records were traversed.
- Parsing and chunking completed.
- All required upsert batches succeeded or had their error states handled.
- The manifest can accurately determine the Expected set.
- Execution can resume or roll back if a subsequent step fails.

Record run statuses such as STARTED, SNAPSHOT_COMPLETE, INDEXED, RECONCILING, COMPLETED, or FAILED. Only a qualifying run may trigger the Stale deletion step.

## 5. Bidirectional Reconciliation: Manifest to Vector Store and Back

Comparing Expected against the manifest alone is insufficient. The manifest write may succeed while the vector write fails, or vectors may be created before the process crashes prior to updating the manifest.

Verify in both directions:

**Manifest → VectorStore**

- Does every ACTIVE chunk in the manifest exist in the backend?
- Do source_id, document_id, version, and hash metadata match?
- Are vector dimensions and embedding profile correct?
- Were any chunks lost due to write errors, compaction, or manual intervention?

**VectorStore → Manifest**

- Are there vectors whose chunk_id is absent from the manifest?
- Are there vectors belonging to a TOMBSTONED or DELETED source?
- Are there multiple records with the same logical chunk ID or same content hash?
- Are there vectors from old ingestion runs that are no longer active?

If the backend does not support efficient full-data scans, maintain a strong inventory/manifest and use a native client or export/administrative API for periodic audit tasks. Do not assume similarity search can uncover all orphans; a vector unrelated to a query may never appear in topK.

## 6. Deleting Stale Chunks with Spring AI VectorStore

Spring AI VectorStore provides delete-by-ID operations. When the manifest already knows the list of chunk_id values, deleting by ID is explicit and tightly scoped:

~~~java
import java.util.List;

import org.springframework.ai.vectorstore.VectorStore;

public class StaleChunkDeleter {

    private final VectorStore vectorStore;

    public StaleChunkDeleter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteStaleIds(List<String> staleChunkIds) {
        if (staleChunkIds == null || staleChunkIds.isEmpty()) {
            return;
        }

        vectorStore.delete(staleChunkIds);
    }
}
~~~

For large lists, split into batches respecting backend and client limits. Record batch ID, count of IDs sent, error count, and retry state. Do not send a huge list that increases timeout risk or exceeds request limits.

Some implementations also support deleting with a metadata Filter.Expression. This is useful when deleting by source_id, tenant_id, or version, but you must verify the integration and backend implement that expression properly. When the manifest already has concrete IDs, delete-by-ID is usually easier to audit.

Do not use vector similarity to select data for deletion. A semantically close query is not proof that low- or high-scoring vectors belong to the same source. Deleting with loose conditions can wipe another source's data.

### 6.1. Repeatable Batch Deletes

A delete command can time out after the backend has already processed part of it. Therefore, retries must be safe:

- Resending the same ID list must not create new data.
- Already-deleted IDs must be treated as having reached the desired state.
- If the backend returns "not found," handle according to SDK semantics instead of treating every case as an unrecoverable error.
- Persist per-batch state to resume after restarts.
- Do not mark the entire source DELETED if any batch remains unverified.

### 6.2. Filter-Based Deletion Requires Strict Scoping

Example filter logic to delete a source:

~~~text
tenant_id = tenant-42
AND source_id = handbook/security-policy
AND source_version = revision-42
~~~

Always bind the tenant or appropriate ownership scope. Before calling native delete-by-filter, test the filter with a count query or dry-run if the backend supports it. Persist the deletion criteria generated from the manifest; never accept raw filters from users.

## 7. Deleting an Entire Source: Tombstone First, Purge Later

When a source is deleted or has access revoked, there are two distinct goals:

1. Prevent the data from appearing in retrieval immediately.
2. Physically delete derived data according to timelines and policies.

A tombstone bridges the gap between these two goals. It is a state record indicating the source/document is no longer allowed to be served, even while vectors have not yet been removed from the backend.

### 7.1. Suggested Lifecycle States

| State | Meaning | Retrieval |
|---|---|---|
| ACTIVE | Source and chunks are permitted for use | Allowed if user has permission |
| UPDATE_PENDING | Building a new version | Serve old active version or block per policy |
| DELETE_PENDING | Deletion requested, awaiting purge | Blocked immediately |
| PURGING | Deleting vectors and associated copies | Blocked |
| DELETED | Verified primary backend no longer contains data | Blocked |
| RETAINED | Subject to legal hold or retention exception | Blocked from retrieval if policy requires, retained within permitted storage scope |

A tombstone should store tenant_id, source_id, last source_version, deletion event ID, reason/policy code, requested_at, purge deadline, status, and verification results. Avoid storing sensitive content inside tombstones.

### 7.2. Deletion Flow

~~~mermaid
flowchart TD
    A[Receive source deletion event] --> B[Verify tenant, source, and event version]
    B --> C[Set tombstone / DELETE_PENDING]
    C --> D[Block retrieval and old ingestions]
    D --> E[Read chunk IDs from manifest]
    E --> F[Batch delete in VectorStore]
    F --> G[Verify vectors and metadata]
    G --> H[Clean caches, lexical index, and derived copies]
    H --> I{Remaining data to purge?}
    I -->|Yes| J[Retry or create remediation task]
    J --> F
    I -->|No| K[Mark DELETED and save audit]
~~~

The tombstone must be written before starting the purge. If vectors are deleted first and the tombstone is written afterward, a concurrent retrieval request could return data during the transition window.

### 7.3. Do Not Delete Tombstones Too Early

Tombstones prevent stale events or job retries from re-writing a deleted source. Retain tombstones at least across the window where any of these can occur:

- Delayed or retried event delivery.
- In-flight ingestion jobs.
- Unprocessed queue backlogs.
- Replicas or indexes that have not converged yet.
- Backups/restores that could reintroduce old data.

Remove tombstones only according to a defined retention policy and after downstream systems have mechanisms preventing old data from reappearing.

## 8. Avoiding Race Conditions Between Updates and Deletes

A dangerous scenario:

1. Job A reads source version 10 and begins embedding.
2. User deletes the source; job B writes a tombstone for version 11 and deletes vectors.
3. Job A finishes slowly and upserts vectors for version 10 after the purge.

The result is resurrected deleted data. Version fencing is required:

- Every source has a monotonically increasing revision or sequence.
- Jobs hold a source lease or lock while reconciling.
- Before publishing/upserting and before deleting, verify the event version is still the current version.
- Tombstones have a version higher than all prior ingestion runs.
- Upserts from a version lower than the tombstone/current version are rejected.

Logic example:

~~~java
if (event.sourceVersion() < sourceState.latestVersion()) {
    return; // Ignore late-arriving event
}

if (sourceState.lifecycleState().equals("DELETE_PENDING")
        || sourceState.lifecycleState().equals("DELETED")) {
    return; // Prevent stale ingestion from resurrecting the source
}

// Continue ingesting and publishing if the version is still valid.
~~~

This is pseudocode; state checks and updates must execute atomically in the manifest database, such as via transactions and optimistic locking. In-memory checks before calling VectorStore are insufficient to guard against two concurrent workers.

### 8.1. Using an Outbox or Event Log

If the source database and vector store are two independent systems, there is no shared distributed transaction. You can use a transactional outbox:

1. Within the source transaction, update source state and write the deletion/update event to the outbox.
2. A worker reads the outbox and updates the vector store.
3. Record progress or results in the manifest.
4. Retry incomplete events.
5. Mark the event complete once purge/reconcile is verified.

Events require an idempotency key and source version. An outbox prevents scenarios where the source transaction commits without sending the event, or an event is emitted before the source transaction commits.

## 9. Full Synchronization and Mark-and-Sweep

When a source does not emit reliable deletion events, you can run a full inventory:

- Mark: record every source/document seen in a complete snapshot.
- Sweep: find active manifest entries absent from the snapshot and flag them as suspected stale.
- Verify: confirm snapshot completeness and apply a grace period or second check.
- Delete: tombstone and purge sources that truly no longer exist.

Never run sweep based on a single page of results or a failed scan. For paginated APIs, mark inventory complete only after reading all cursors/pages and verifying checkpoints.

### 9.1. Grace Period and Two-Pass Confirmation

For sources that may temporarily disappear due to sync glitches, you can require:

- Source is absent from one successful full snapshot.
- Wait for a grace period.
- Re-check in the next snapshot.
- Only then create a tombstone or purge.

A grace period is inappropriate when immediate deletion is required due to access revocation, legal mandates, or security incidents. When an authoritative deletion event arrives, block retrieval immediately rather than waiting for the next full scan.

### 9.2. Do Not Mark Deleted When a Source Connector Lacks Permissions

If a connector loses permission to read a folder, that folder may disappear from inventory even though the documents still exist. Full scans should report completeness per scope. If a scope cannot be read, mark the run FAILED or INCOMPLETE and do not sweep that scope.

## 10. Safe Content Updates Using Generations

For large documents or when chunking changes, you can build a new generation rather than updating active chunks immediately:

1. Create a new generation with its own generation_id.
2. Chunk and write the entire new generation.
3. Verify count, IDs, metadata, embedding profile, and queryability.
4. Update the active generation in the manifest.
5. Retrieval selects only the active generation.
6. Delete the old generation after publishing succeeds.

This avoids exposing users to a half-old, half-new set of chunks. However, the generic VectorStore does not have an atomic swap-generation operation. Publishing may require a manifest database, generation filtering, or native backend aliases/namespaces.

If retrieval relies solely on metadata filters, ensure the active status is applied consistently. An active flag updated per vector can leave an inconsistent window; when strong atomicity is required, use an active-generation pointer in the manifest or a native alias/swap mechanism.

Do not delete the old generation before the new generation is verified and the active pointer has committed. If writing the new generation fails, keep serving the old generation.

## 11. Reconciling Residual Data Across Other Layers

Deleting vectors from VectorStore does not guarantee all derived copies are removed.

| Component | Data That May Remain | How to Check/Handle |
|---|---|---|
| Vector table/collection | Embeddings, content, metadata | Delete by ID/source and verify counts |
| ANN index | Entries or segments awaiting compaction | Follow backend consistency and compaction semantics |
| Full-text/BM25 index | Separately indexed content | Delete document from search index |
| Cache | Retrieved Documents, embeddings, or query results | Invalidate by source/document/version |
| Object storage | Parsed files, normalized text, intermediate chunks | Delete objects per manifest and lifecycle |
| Manifest | Chunk mappings and states | Retain tombstone/audit, purge mappings per retention |
| Queue/retry store | Old events or payloads | Cancel or mark events superseded |
| Replica | Unsynchronized copies | Monitor replication lag and consistency |
| Backup/snapshot | Snapshots taken prior to deletion | Apply retention, encryption, and restore-time tombstone replay |
| Logs/traces | Queries, content snippets, or metadata | Redaction, retention, and policy-driven deletion workflows |

Backups are a special case to distinguish. Some organizations do not delete individual records from immutable backups; instead, backups are encrypted, access-restricted, and expired per retention, while tombstones are replayed after restore so deleted data does not return to service. Procedures must align with legal requirements and organizational policies.

Do not claim "completely deleted" solely because a VectorStore delete call returned success. Reporting must state the verified scope: primary store, index, caches, replicas, backups, and logs.

## 12. Backend Differences on Deletion and Verification

VectorStore.delete(ids) is a useful abstraction, but when data disappears from all queries depends on the backend.

| Backend | Points to Verify |
|---|---|
| PGvector | SQL delete, transaction commit, index visibility, connections/replicas, and auxiliary tables |
| Redis | Delete key/hash or JSON point, update Search index, and verify via ID/payload lookup |
| Qdrant | Delete points by ID/filter, wait/ordering, and replica consistency |
| Milvus | Delete expression/primary key, consistency level, delete visibility, and compaction |
| Elasticsearch/OpenSearch | Delete document, refresh/search visibility, aliases, and index rollover |
| MongoDB Atlas | Delete document, vector index visibility, and secondary collections/indexes |
| Pinecone/Weaviate | Delete by ID/namespace/tenant and managed service convergence state |
| Chroma | Delete by ID/where and verify collection after operation |

These details depend on version and configuration. Read backend documentation to determine whether delete acknowledgement means the request was accepted, the transaction committed, or data has disappeared from all queries.

When strong guarantees are required, use a native client to check count/IDs or operation status after VectorStore executes the deletion. Native verification should live in a dedicated adapter and use the same tenant/source scope.

## 13. Reconciliation Implementation Pattern with Spring AI

The following example illustrates set difference and delete-by-ID. The manifest repository is an application-built component, not a built-in Spring AI API.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.ai.vectorstore.VectorStore;

public class SourceReconciler {

    private final VectorStore vectorStore;
    private final ChunkManifestRepository manifestRepository;
    private final VectorPresenceVerifier vectorPresenceVerifier;

    public SourceReconciler(
            VectorStore vectorStore,
            ChunkManifestRepository manifestRepository,
            VectorPresenceVerifier vectorPresenceVerifier) {
        this.vectorStore = vectorStore;
        this.manifestRepository = manifestRepository;
        this.vectorPresenceVerifier = vectorPresenceVerifier;
    }

    public ReconcileResult reconcile(
            String tenantId,
            String sourceId,
            String completedRunId,
            List<ExpectedChunk> expectedChunks) {

        // Caller must hold lease/lock and verify snapshot completeness.
        List<ManifestChunk> existing =
            manifestRepository.findActive(tenantId, sourceId);

        Set<String> expectedIds = expectedChunks.stream()
            .map(ExpectedChunk::chunkId)
            .collect(java.util.stream.Collectors.toSet());

        Set<String> existingIds = existing.stream()
            .map(ManifestChunk::chunkId)
            .collect(java.util.stream.Collectors.toSet());

        Set<String> staleIds = new HashSet<>(existingIds);
        staleIds.removeAll(expectedIds);

        List<String> stale = new ArrayList<>(staleIds);
        for (int start = 0; start < stale.size(); start += 200) {
            List<String> batch = stale.subList(
                start,
                Math.min(start + 200, stale.size())
            );
            manifestRepository.markDeleteRequested(
                tenantId, sourceId, batch, completedRunId
            );
            vectorStore.delete(List.copyOf(batch));
            vectorPresenceVerifier.assertAbsent(tenantId, batch);
            manifestRepository.markDeleted(
                tenantId, sourceId, batch, completedRunId
            );
        }

        manifestRepository.completeReconcile(
            tenantId, sourceId, completedRunId, expectedChunks
        );

        return new ReconcileResult(expectedIds.size(), stale.size());
    }
}
~~~

This is a skeleton demonstrating the stale set and deletion operation. A production implementation must handle the following before marking a run complete:

- Compare content_hash to identify unchanged/changed chunks, not IDs alone.
- Upsert New/Changed and verify they are written before deleting Stale.
- Update the manifest inside a transaction with version checking.
- Persist per-batch delete state to retry when a batch fails.
- Verify vectors are gone according to the backend's consistency model.
- Do not call completeReconcile if write, delete, or verification errors remain.
- Perform a final check of source state/tombstone so old jobs do not resurrect data.

ExpectedChunk, ManifestChunk, ChunkManifestRepository, VectorPresenceVerifier, and ReconcileResult are application-defined DTOs/interfaces. VectorPresenceVerifier must check according to backend consistency guarantees, not merely check that the delete call returned. The example does not assume these types exist in Spring AI.

### 13.1. Write and Delete Sequence

For a standard update:

1. Read the new snapshot version.
2. Build the Expected manifest.
3. Upsert New/Changed.
4. Verify New/Changed.
5. Publish the new version per policy.
6. Tombstone Stale so retrieval skips them.
7. Delete Stale in batches.
8. Verify no stale IDs remain.
9. Mark the run complete.

Without a generation/publish mechanism, you can update directly while accepting a mixed-data window. Explicitly document consistency guarantees for users and select appropriate backend operations.

## 14. Retries, Recovery, and Idempotency

Reconciliation can be interrupted by timeouts, restarts, throttling, or backend outages. Design so the same run can be re-executed:

- Every run has a stable ID and explicit source version.
- Every batch has a state: PENDING, RUNNING, SUCCEEDED, or FAILED.
- Upserts use stable IDs to avoid creating duplicates.
- Repeating delete on the same IDs is safe under backend semantics.
- Manifest does not transition to DELETED solely upon sending the request.
- Retries use backoff, attempt limits, and a dead-letter/remediation queue.
- Newer jobs never have their state overwritten by older source versions.

If deletion fails, the tombstone must still block retrieval. If upserting a new generation fails, the old generation remains served per policy. Both cases require distinct states and retry handling.

## 15. Observing and Auditing the Data Lifecycle

Track these metrics:

| Metric | Meaning |
|---|---|
| source_reconcile_total | Reconciliation count by status |
| source_snapshot_incomplete_total | Incomplete snapshots where sweep was blocked |
| chunks_expected | Expected chunk count from snapshot |
| chunks_active_manifest | Active chunk count in manifest |
| vectors_backend_count | Vector count reported by backend within scope |
| stale_chunks_detected | Chunks no longer present in Expected |
| orphan_vectors_detected | Vectors without manifest entries |
| missing_vectors_detected | Active in manifest but missing in backend |
| delete_batch_success/failure | Outcome of each delete batch |
| delete_visibility_lag | Time from delete request until queries no longer see data |
| tombstone_age | Duration a tombstone stays in pending state |
| restore_replay_pending | Tombstones awaiting replay after restore |

Audit records should store:

- Pseudonymized tenant/source/document IDs if required.
- Source version and ingestion run ID.
- Before/after chunk counts.
- List of deleted IDs or manifest references.
- Actor/event that requested deletion.
- Timestamps for request, backend acknowledgement, and verification.
- Errors, retries, and remediation tickets.

Do not store sensitive document content in audit logs. Store hashes and IDs for verification without creating extra content copies.

## 16. Testing Stale and Orphan Scenarios

Build a test suite covering these scenarios:

1. Source shrinks from 12 chunks to 9 chunks.
2. One chunk changes content while keeping its position.
3. Inserting a paragraph at the start shifts chunk indices.
4. Changing chunking_version regenerates all chunks.
5. Deleting an entire document.
6. Full inventory times out mid-pagination.
7. Source connector loses read permission on a folder.
8. Delete batch times out after the backend already processed it.
9. Manifest update succeeds while vector upsert fails.
10. Vector upsert succeeds while process crashes before updating manifest.
11. Delete event version 12 arrives before update event version 11.
12. Old ingestion job finishes after a tombstone was written.
13. Backend has eventual consistency and vectors remain visible briefly.
14. Backup restore causes old vectors to reappear.
15. Tenant A requests deletion without affecting tenant B's data.

Expected outcomes:

- No data is deleted merely because a snapshot was incomplete.
- No stale chunks are returned after a tombstone takes effect.
- Retries do not create duplicates or resurrect deleted sources.
- Stale IDs eventually disappear from the backend per the chosen consistency guarantee.
- Orphan vectors are detected and handled with an audit trail.
- Other tenants' data is unaffected.
- Manifest reflects actual state or explicitly records incomplete reconciliation.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Only calling add when source changes | Old chunks remain | Reconcile manifest and delete Stale |
| Treating source read errors as document deletion | Accidentally deletes valid data | Sweep only complete snapshots |
| Deleting by similarity score | Deletes wrong sources or misses stale chunks | Delete by ID/source scope |
| Not storing source_id/document_id | Unable to locate all chunks of a source | Store metadata and manifest mapping |
| Deleting vectors before writing tombstone | Retrieval may return data during purge | Block retrieval first, purge afterward |
| Marking DELETED immediately after delete request | Backend may still return data | Verify per consistency model |
| Old job upserts after deletion | Data is resurrected | Source version fencing and tombstones |
| Using chunk index as the sole identity | Inserting paragraphs shifts mappings | Combine stable IDs, hashes, and versions |
| Deleting all vectors matching global content hash | Loses copies belonging to other sources | Scope hashes by source/tenant |
| Ignoring caches and lexical indexes | Users still find old content | Purge all derived stores |
| Deleting tombstones immediately after purge | Delayed backups/events can resurrect data | Keep tombstones through retry/restore windows |
| Not reverse-checking backend → manifest | Orphan vectors go undetected | Run periodic orphan audits |
| Running mark-and-sweep on partially paginated inventory | Unintended mass deletion | Snapshot checkpoints and completeness gates |

## Key Takeaways

- The vector store does not automatically know when a chunk disappeared from a source; the ingestion pipeline must manage lifecycle.
- The manifest must map tenant, source, document, version, chunk ID, and content hash.
- Reconciliation compares Expected against Existing to find New, Changed, Unchanged, and Stale.
- Only execute deletion when the source snapshot is complete; read errors or missing permissions are not deletion signals.
- Spring AI VectorStore supports delete by ID; use filter delete only when the integration confirms support and scope is strictly bounded.
- Write New/Changed and verify before removing Stale.
- Tombstones block retrieval immediately, while purging physically removes data afterward.
- Source versions, leases/locks, and idempotency prevent old jobs from re-writing deleted data.
- Reconcile bidirectionally manifest ↔ backend to find both missing vectors and orphan vectors.
- Deletion must consider ANN indexes, full-text indexes, caches, object storage, replicas, backups, and logs.
- Report DELETED only after verification scope completes; explicitly note copies managed under retention.

## References

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): VectorStore, Document, metadata filters, and delete operations.
- [Spring AI – PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html): PGVectorStore configuration and database schema.
- [PostgreSQL – DELETE](https://www.postgresql.org/docs/current/sql-delete.html): row deletion and transaction semantics.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): snapshots, concurrent transactions, and consistency.
- [Qdrant – Points](https://qdrant.tech/documentation/manage-data/points/): upserts, point deletion, payloads, and consistency options.
- [Milvus – Delete Entities](https://milvus.io/docs/delete-entities.md): delete by primary key or expression and visibility.
- [Elasticsearch – Delete a document](https://www.elastic.co/guide/en/elasticsearch/reference/current/docs-delete.html): delete API and refresh visibility.
- [OWASP – Secure Logging](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): limiting sensitive data in logs and audits.
- [AWS – Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html): reliable event synchronization between transactions and downstream workers.
