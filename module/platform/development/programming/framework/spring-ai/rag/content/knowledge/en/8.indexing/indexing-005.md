# Detecting New, Modified, or Deleted Documents

The knowledge base of a Retrieval-Augmented Generation (RAG) application is constantly changing. New documents are published, old policies are updated, files are revoked, or access permissions change. If a vector store only accepts appended data without tracking source changes, retrieval results can contain outdated content, duplicates, or deleted information.

Therefore, indexing needs a mechanism to synchronize the lifecycle of source documents with derived artifacts such as extracted content, chunks, embeddings, and index metadata. That mechanism must recognize new documents, determine which content genuinely changed, and handle deletions safely. It must also tolerate duplicate events, out-of-order events, interrupted jobs, and transient failures of the source or vector store.

This lesson belongs to the **Indexing** chapter of the **SPRING_AI_RAG** module. The module covers building Retrieval-Augmented Generation applications with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. It emphasizes answer quality evaluation, citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Design mechanisms to detect new, modified, renamed, and deleted documents.
- Combine polling, change events, and periodic reconciliation.
- Use versions, ETags, timestamps, and content hashes for their intended purposes.
- Synchronize chunks and embeddings by source version, preventing stale data from appearing in retrieval.
- Handle tombstones, duplicate events, out-of-order events, and safely re-runnable jobs.
- Integrate synchronization workflows with Spring AI `Document` and `VectorStore`.

## 1. Why Detect Changes at the Source?

A RAG pipeline typically produces multiple artifacts from one original document:

```text
Source document
    -> Extracted content
    -> Chunks and metadata
    -> Embeddings
    -> Vector store / search index
```

These artifacts are derived data. When the source changes, they must be updated or removed through a consistent workflow. If the application only performs additions, the following issues arise:

- **New documents go unfound:** users ask about a newly published policy, yet the vector store lacks that content.
- **Old content keeps being returned:** the document was edited, but chunks from the previous version remain in the index.
- **Chunks get duplicated:** each job run inserts a fresh set of chunks without recognizing already-ingested data.
- **Deleted sources still get retrieved:** the original file was revoked, yet its embeddings persist.
- **Access permissions become stale:** a document shifts from company-wide to a restricted group, yet chunk permission metadata goes un-updated.
- **Systems drift out of sync:** the document repository updated, while the vector store has not finished syncing.

Change detection coordinates between the source system and the ingestion pipeline. It determines which documents need initial ingestion, which need reprocessing, and which must stop appearing in search results.

## 2. Document Change States

For a managed source, changes can be classified as follows:

| State | Meaning | Indexing Action |
|---|---|---|
| `NEW` | Source is absent from sync state | Read, extract, chunk, embed, and write to index |
| `UNCHANGED` | Content and index-affecting attributes are unchanged | Skip embedding; update last-checked timestamp if needed |
| `MODIFIED` | Content or indexable attributes changed | Build new derived artifacts and replace old ones |
| `DELETED` | Source deleted or revoked per authoritative confirmation | Delete or deactivate all derived data per policy |
| `RENAMED` / `MOVED` | Source path or name changed | Update location identifier; decide if content regeneration is needed |
| `ACCESS_CHANGED` | ACL, tenant, classification, or access scope changed | Update permission metadata or re-index per design |
| `ERROR` | Cannot determine state due to source or system failure | Preserve prior sync state, log error, and retry per policy |

Not every metadata change requires regenerating embeddings. For example, changing a display title may only require a metadata update; changing text content or chunker configuration may require regenerating chunks and embeddings. Changing access permissions typically requires updating filters or permission metadata even when text is unchanged.

Store source state and index-processing state separately. A document may be at the latest source version while the index is still processing or failed to update. Collapsing both states into a single `indexed=true/false` flag makes these scenarios hard to represent.

## 3. Stable Identifiers and Sync Watermarks

To compare across runs, the application needs a stable source identifier. Avoid relying solely on file names or paths as IDs if sources can be renamed or moved.

Example of a source management record:

| Field | Example | Purpose |
|---|---|---|
| `sourceId` | `policy-042` | Stable ID of the logical document |
| `sourceUri` | `hr/policies/leave.pdf` | Current location of the source |
| `sourceVersion` | `v4` | Version or revision supplied by the source |
| `etag` | `"a1b2c3"` | Source-supplied validator, if supported |
| `lastModified` | `2026-10-10T08:30:00Z` | Last modification timestamp reported by the source |
| `contentHash` | SHA-256 of normalized content | Compare actual text content |
| `metadataHash` | Hash of index-relevant metadata | Detect attribute changes needing sync |
| `pipelineVersion` | `ingestion-v3` | Version of parser/chunker and processing rules |
| `embeddingModel` | Model ID and revision | Identify which model generated the vectors |
| `indexedVersion` | `v4` | Source version successfully indexed |
| `syncStatus` | `SUCCEEDED` | Most recent processing status |
| `checkedAt` | Inspection timestamp | Track the last polling check |

Chunk identifiers should bind to both document and version, for example:

```text
policy-042:v4:chunk:0001
policy-042:v4:chunk:0002
policy-042:v4:chunk:0003
```

This lets the application delete or replace the exact chunk set belonging to an old version. Using only `chunk:0001` causes ID collisions across documents. Basing IDs solely on paths can create duplicate records on rename while leaving old data intact.

For sources without stable native IDs, build an internal key from the source system identifier and a well-defined logical key. A path hash can form part of a location key, but paths should not be assumed to represent long-term document identity.

## 4. Detecting New Documents

A document is considered new when the source system returns an ID absent from the sync registry, or when a full scan confirms the source exists without a corresponding record.

New ingestion workflow:

1. Identify `sourceId` and verify source read permissions.
2. Fetch content along with version, ETag, or source metadata if available.
3. Compute the content hash and metadata fingerprint.
4. Register an ingestion job with a deterministic ID.
5. Extract, normalize, split into chunks, and attach source metadata.
6. Generate embeddings and write chunks to the index area for the new version.
7. Verify results, then mark the version as successfully indexed.

If the same creation event is delivered multiple times, the job must be idempotent. A unique key such as `(sourceId, sourceVersion, pipelineVersion, embeddingModel)` can identify equivalent runs. Before generating additional data, check job state or use chunk-ID upsert operations.

## 5. Detecting Modified Documents

A changed `lastModified` does not always mean text content requires re-embedding. Conversely, an unchanged timestamp does not guarantee unchanged content if the source system updates timestamps inconsistently. Combine multiple signals and clearly define the reliability of each.

### 5.1. Version or revision from the source system

If the source provides monotonically increasing versions, revision IDs, or sequence numbers, these are usually strong change-detection signals. A version indicates the source published another revision, though the application still decides whether the change affects text, metadata, permissions, or status only.

Example:

```text
policy-042: version v3 -> v4
```

When the version changes, the application fetches the new version and compares content hashes alongside indexable metadata. Never assume a new version always implies changed text; only metadata or effective status might have changed.

### 5.2. ETag and conditional requests

An HTTP server can provide an `ETag` as a validator representing a resource's version. The application stores the ETag after a successful fetch and sends it back in `If-None-Match` on the next check. If unchanged according to the validator, the server may return `304 Not Modified` to avoid transferring the full body.

```http
GET /documents/policy-042 HTTP/1.1
If-None-Match: "a1b2c3"
```

A `304 Not Modified` response indicates the representation has not changed per the validator. An ETag may be a content hash, though not all servers define ETags as content hashes; do not parse ETag structure or compare ETags across distinct sources.

### 5.3. Last-Modified and If-Modified-Since

Some HTTP sources supply `Last-Modified`. Clients can send `If-Modified-Since` asking the server to return content only if the resource changed since the saved timestamp.

Timestamps can have coarse resolution, clock skew, or unreliable updates. Thus, `Last-Modified` is helpful for bandwidth-saving polling but should not be the sole proof of content integrity.

### 5.4. Content hash

A content hash is computed from raw bytes or text after a defined normalization step. If hashes differ, the hash input changed. Example using SHA-256:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256(String text) throws NoSuchAlgorithmException {
    byte[] digest = MessageDigest.getInstance("SHA-256")
        .digest(text.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest);
}
```

Hashing raw bytes detects every byte change, including embedded metadata or newlines. Hashing normalized text detects changes only in the post-normalization representation. Both serve distinct purposes; document clearly which data layer the hash covers.

Do not hash text alone if metadata impacts retrieval results or permissions. Compute an additional `metadataHash` over selected fields such as title, source URI, ACL, tenant, classification, effective status, and source display attributes.

## 6. Distinguishing Content Changes from Metadata Changes

A document has multiple attributes, each potentially affecting a different part of the index.

| Change Type | Example | Suggested Action |
|---|---|---|
| Text content | Editing a clause inside a PDF | Extract and regenerate affected chunks/embeddings |
| Structure or parser | New parser reads a previously missed table | Re-extract and re-index under new pipeline version |
| Chunker | Changing chunk size or overlap strategy | Regenerate chunks and embeddings for affected scope |
| Embedding model | Switching to another model or dimension | Re-embed and re-index in a compatible namespace/collection |
| Title or URI | Renaming display title or moving path | Update metadata or source reference; re-embedding text unnecessary |
| ACL or tenant | Document moves to a restricted group | Update permissions and retrieval filters immediately; verify old metadata no longer grants access |
| Effective status | Policy expires | Update status to exclude from active retrieval |

To classify changes, maintain separate fingerprints:

- `contentHash`: extracted and normalized content.
- `retrievalMetadataHash`: metadata used for filtering, ranking, or display.
- `accessPolicyHash`: tenant, ACL, and classification details.
- `pipelineFingerprint`: parser version, chunker, embedding config, and transformation rules.

When only `accessPolicyHash` changes, prioritize updating permissions. Re-embedding is unnecessary when text and model are unchanged, but never delay ACL updates waiting on an embedding job.

## 7. Detecting Deleted Documents

Deletion must be handled carefully so data no longer authorized for use does not keep appearing in answers. Two common signal sources exist:

1. **Delete events or tombstones:** the source system sends explicit notice that `sourceId` was deleted or revoked.
2. **List reconciliation:** the application scans the authoritative source set, compares against the registry, and identifies vanished IDs.

Never treat a failed source query, timeout, missing permission, or incomplete listing as proof a document was deleted. Mark deletion only upon an authoritative signal or a complete reconciliation run confirmed per policy.

### 7.1. Tombstones

A tombstone is a record stating a document was deleted or retired. Rather than erasing every management trace immediately, the application records the deletion event with source ID, version or sequence, timestamp, and processing status.

Example:

```json
{
  "sourceId": "policy-042",
  "eventType": "DELETED",
  "sourceVersion": "v5",
  "eventSequence": 105,
  "occurredAt": "2026-10-12T09:15:00Z"
}
```

Tombstones handle duplicate events, block late update events from resurrecting deleted documents, and support retrying cleanup of leftover chunks. Tombstone retention must span the window during which late events may arrive plus auditing requirements.

### 7.2. Deleting derived data

Upon confirming deletion, locate all data belonging to `sourceId` and its versions:

- Chunks and vectors in the vector store.
- Extracted text or content caches.
- Documents in keyword indexes or other search engines.
- Copies across collections, namespaces, or staging environments within policy scope.
- Answer caches or retrieval caches that may retain deleted content.
- Logs and traces containing source content, per data retention policy.

If the vector store supports deletion by ID, storing the chunk ID list generated for each version enables precise removal. If deleting by metadata filter, verify the filter matches the exact document and tenant. Never use a broad filter that could delete another source's data.

In Spring AI, `VectorStore` exposes deletion by ID or filter depending on the API and implementation. Verify the specific vector store's capabilities, especially for metadata deletion or multi-collection storage. Deleting records in a vector store does not automatically delete original objects in object storage or application caches.

## 8. Polling, Event-Driven, and Periodic Reconciliation

Three common patterns detect changes. Production systems typically combine them.

| Mechanism | How It Works | Pros | Cons |
|---|---|---|---|
| Polling | Periodically queries the source for lists, versions, or validators | Easy to implement for sources without webhooks | Detection lag, extra requests, needs pagination/reconciliation |
| Change events | Source emits webhooks, messages, or notifications on change | Fast detection, avoids full scans | Events can duplicate, lag, arrive out of order, or drop |
| Reconciliation | Periodically compares source state against indexed state | Catches drift from missed events or failed jobs | Expensive on large stores; requires reliable snapshots or cursors |

### 8.1. Cursor- or time-based polling

If the source exposes an API listing changes since a cursor or timestamp, store a checkpoint after successful processing. The next run resumes from that checkpoint.

```text
checkpoint = loadCheckpoint(source)
changes = source.listChangesSince(checkpoint)

for change in changes:
    processIdempotently(change)
    persistProcessedPosition(change.position)

commitCheckpoint(changes.lastPosition)
```

Never advance the checkpoint before corresponding changes are durably persisted or recoverable. If a job halts midway, premature checkpointing skips unprocessed events.

For sources supporting listing only, handle pagination consistently. Snapshots may shift mid-scan; use a source cursor/snapshot token if available. Conclude a document is deleted only after completing a full valid scan.

### 8.2. Change events and webhooks

Events should carry source ID, change type, version or sequence, occurrence timestamp, and locator metadata. Avoid sending entire document bodies inside events when notifying workers to fetch the new version suffices.

Webhooks must verify signatures or source authentication, bound payload sizes, guard against replay, and record event IDs for deduplication. Upon receiving an event, enqueue it durably and return a quick acknowledgment; background workers then fetch, parse, embed, and update the vector store.

### 8.3. Reconciliation

Periodic reconciliation acts as an independent check alongside events. It detects:

- Source changes whose webhooks were lost.
- Ingestion jobs that failed after the source published a new version.
- Stale chunks left over from incomplete updates or deletions.
- Permission metadata in the vector store diverging from source policies.
- Documents present in the registry that no longer exist in the authoritative source.

Reconciliation should report source counts, versions, chunks, and states; discrepancies should be queued for repair rather than fixed in uncontrolled bulk sweeps.

## 9. Safely Re-runnable Synchronization Workflow

A sync workflow must withstand worker restarts, duplicate event deliveries, or a step succeeding while the next step fails.

A simple state machine:

```mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> FETCHING
    FETCHING --> PROCESSING
    PROCESSING --> STAGING
    STAGING --> ACTIVE: checks passed
    FETCHING --> RETRY_WAIT: transient error
    PROCESSING --> RETRY_WAIT: transient error
    STAGING --> RETRY_WAIT: index write error
    RETRY_WAIT --> FETCHING
    DISCOVERED --> DELETING: tombstone
    ACTIVE --> DELETING: source deleted
    DELETING --> DELETED: deletion verified
    ACTIVE --> DISCOVERED: new version detected
```

Steps for a modified document:

1. **Discover:** receive event or poll result; determine `sourceId` and new version.
2. **Fetch:** download the exact representation of that version; verify validators and read permissions.
3. **Fingerprint:** compute content hash, metadata hash, and required pipeline configuration hash.
4. **Decide:** classify the change to decide between metadata-only update vs. full re-extraction, re-chunking, and re-embedding.
5. **Process:** produce derived content and run quality checks.
6. **Stage:** write new chunks into a non-public index area or new namespace/version.
7. **Validate:** verify chunk counts, metadata, embedding dimensions, and sample retrieval.
8. **Activate:** switch the new version to active via an atomic or controlled mechanism.
9. **Retire:** delete or deactivate old chunks once the new version is ready and policy permits.
10. **Record:** update checkpoints, job status, and audit records.

Avoid deleting all old chunks before the new version succeeds if the system needs continuous retrieval availability. For urgent deletions or permission revocations, prioritize blocking access immediately; index cleanup can follow.

## 10. Handling Duplicate and Out-of-Order Events

Message brokers and webhooks often redeliver events. Events can also arrive out of order: a `MODIFIED v4` notice might arrive after `DELETED v5`. If a worker processes purely by arrival time, old data could be reactivated.

Countermeasures include:

- Deduplicate using event ID or idempotency key.
- Compare `sourceVersion` or `eventSequence` against processed state.
- Apply only events with newer versions according to source ordering rules.
- Retain tombstones to reject older events that would resurrect deleted documents.
- Use compare-and-set or transactions when updating active state.
- If the source lacks reliable sequence numbers, re-fetch latest source state before activation.

Example:

```text
Processed: MODIFIED v4
Incoming event: DELETED v5
Late event: MODIFIED v4

Expected outcome:
    status remains DELETED v5
    the MODIFIED v4 event is recorded as stale and not activated
```

Do not rely solely on event receipt timestamps for ordering. Clocks across systems can skew, queues can delay events, and a single document can be edited rapidly multiple times.

## 11. Syncing with Spring AI `Document` and `VectorStore`

Spring AI provides abstractions to work with `Document` and `VectorStore`. Change detection typically lives in the ingestion service or source integration layer; `VectorStore` handles storing, searching, and deleting vector records per implementation capabilities.

An indexed `Document` should keep traceable metadata:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("sourceId", "policy-042");
metadata.put("sourceVersion", "v4");
metadata.put("chunkId", "policy-042:v4:chunk:0001");
metadata.put("pipelineVersion", "ingestion-v3");
metadata.put("isCurrent", true);

Document chunk = Document.builder()
    .id("policy-042:v4:chunk:0001")
    .text("Extracted and normalized chunk content...")
    .metadata(metadata)
    .build();

vectorStore.add(List.of(chunk));
```

This example illustrates metadata and addition; exact APIs, metadata filter syntax, and upsert support depend on your Spring AI version and chosen vector store.

When replacing versions, the application needs a way to identify old chunk IDs. Store the ID list in an ingestion tracking table, or use metadata filters if the vector store supports exact filter expressions. Example of ID-based deletion in implementations that support it:

```java
vectorStore.delete(oldChunkIds);
```

Do not assume every vector store shares identical semantics for delete, update, or filtering. Verify the specific implementation, especially if deletion is asynchronous or eventually consistent. After deleting, re-verify that old chunks no longer appear in retrieval.

A safe strategy is using a separate collection/namespace or version field per indexing pass. Once all new chunks are loaded and verified, switch the pointer or active flag to the new version. Activation mechanics depend on architecture; not every vector store supports aliases or multi-record transactions.

## 12. Permission Changes Are Also Changes to Sync

A document's text may stay unchanged while its access permissions change. For example, a procedure previously visible to all employees becomes restricted to HR. If ACL metadata in the vector store retains old values, users can retrieve chunks they are no longer permitted to read.

Upon receiving an ACL change:

1. Update permission state in the document management system.
2. Update or invalidate permission metadata across all chunks of the document.
3. Ensure new queries apply filters from a trusted authorization source.
4. Purge related retrieval and answer caches that might contain restricted data.
5. Test using identities from both authorized and unauthorized groups.

For urgent revocations, enforce a deny/block list by `sourceId` at the retrieval layer while chunk metadata is being updated across the store. This narrows the window during which old permissions could return restricted data.

Never delegate authorization decisions to the LLM. Retrieved content is reference data only; access checks must be enforced in the backend before chunks enter the context.

## 13. Reconciliation and Completeness Verification

A sync run is marked successful only when source state and index state satisfy system-defined consistency conditions. Checking only that `VectorStore.add` throws no exception is insufficient.

Recommended checks:

- Expected chunk count vs. actual persisted chunk count.
- Non-duplicate chunk IDs all linked to the right `sourceId` and version.
- Complete source, positional, tenant, and ACL metadata.
- Embeddings have matching dimensions and were generated by the configured model.
- Sample retrieval returns new chunks for representative queries.
- Chunks from old versions no longer surface in active retrieval.
- Deleted documents leave no remaining vectors or caches in scope.
- Checkpoints advance only after corresponding work is durably recorded.

Periodically compare current source listings against the ingestion tracking table, and compare tracked chunk IDs against vector store IDs if infrastructure permits. Queue discrepancies for repair with audit logging and rate limits to prevent unexpected re-index storms.

## 14. Pipeline Observability and Error Handling

To monitor synchronization, track:

| Metric | Meaning |
|---|---|
| Sources discovered | Number of sources discovered in the interval |
| New / modified / deleted | Source counts by change category |
| Unchanged ratio | Share of sources requiring no reprocessing |
| Ingestion lag | Time from source change until index activation |
| Processing duration | Duration of fetch, parse, chunk, embed, and write |
| Failed jobs / retries | Failed job count and retry count |
| Orphan chunks | Chunks lacking a corresponding managed source |
| Stale versions | Chunks belonging to non-current versions |
| Deletion completion time | Time from tombstone until verified deletion |
| ACL propagation lag | Delay updating permissions from source to index |

Transient errors such as timeouts, network glitches, rate limits, or temporary vector store errors can use bounded retries. Parse, charset, schema, or permission errors must be categorized separately to fix root causes. Never mark a source deleted solely because a single fetch failed.

Logs and traces should include `sourceId`, version, event ID, job ID, pipeline version, chunk count, and error codes. Avoid logging full document text or personal information. Protect checkpoints, tombstones, and state tables since they govern what enters the index.

## 15. End-to-End Example: Updating a Leave Policy

Suppose the system stores a leave policy `leave-policy` and the vector store currently holds chunks for version `v3`.

**Document modified:**

1. Source emits a `MODIFIED` event with version `v4`.
2. Worker checks event ID and version; already-processed events are skipped.
3. Worker downloads `v4` content, hashes it, and detects text changes.
4. Pipeline extracts, normalizes, chunks, and embeds `v4`.
5. New chunks are written to staging with `sourceVersion=v4`.
6. System validates chunk counts, metadata, permissions, and sample retrieval.
7. Switches `v4` to active; `v3` is excluded from retrieval and deleted per policy.
8. Persists `SUCCEEDED` status alongside the checkpoint.

**Document deleted:**

1. Source sends a `DELETED` tombstone for `leave-policy` at a newer sequence.
2. Worker persists the tombstone and prevents a late `MODIFIED v3` event from reactivating the document.
3. Retrieval layer immediately blocks `sourceId=leave-policy` per revocation policy.
4. Worker deletes all chunks and caches across versions.
5. Reconciliation confirms zero retrievable chunks remain and marks `DELETED`.

If vector store deletion hits a transient error, the tombstone preserves the retrieval block while the deletion job retries. Thus, a document never resurfaces due to an incomplete cleanup operation.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Only adding new documents to the vector store is enough | Modifications and deletions must be detected to avoid stale or revoked content |
| A changed timestamp always means text changed | Only metadata may have changed; fingerprint per data layer |
| An unchanged timestamp means content is unchanged | Sources may fail to update timestamps; hashes or versions may be needed |
| An ETag is always a content hash | ETag is a server-defined validator; never assume how it is constructed |
| Missing from one listing means deleted | Listings may error, truncate pagination, or lack permissions; confirm via full snapshot/reconciliation |
| Events arrive once and in order | Events can duplicate, lag, or reorder; enforce idempotency and version/sequence |
| Deleting the source automatically deletes embeddings | Derived data must be deleted or invalidated separately |
| Only text edits require index updates | ACL, tenant, effective status, parser, or embedding model changes may also require sync |
| Ingestion succeeded once vector store accepts add | Verify chunk counts, metadata, version, and retrievability |

## 17. Document Sync Implementation Checklist

- [ ] Stable ID exists for every source document.
- [ ] Version, ETag, or validator stored according to source capabilities.
- [ ] Content hashes and metadata/pipeline fingerprints computed where needed.
- [ ] Clear classification of `NEW`, `UNCHANGED`, `MODIFIED`, `DELETED`, and `ACCESS_CHANGED`.
- [ ] Events or polling paired with periodic reconciliation.
- [ ] Authoritative confirmation required before concluding a document is deleted.
- [ ] Tombstones and safeguards block stale events from restoring deleted docs.
- [ ] Ingestion jobs are idempotent with checkpoints and durable state.
- [ ] Chunk IDs bind to source ID and version.
- [ ] New versions are verified before activation; old versions retired per policy.
- [ ] Chunks, vectors, caches, and derived copies deleted within proper scope.
- [ ] ACL changes propagate promptly and are enforced in the backend.
- [ ] Reconciliation checks for orphan chunks, stale versions, and deletion status.
- [ ] Ingestion lag, retries, deletion completion, and ACL propagation monitored.

Detecting new, modified, or deleted documents is essential for continuous RAG operations. Use stable source IDs, versions or validators, content hashes, and metadata fingerprints to scope changes accurately; combine events, polling, and reconciliation; run jobs idempotently; and guard deletions with tombstones. When integrating Spring AI `Document` and `VectorStore`, every chunk must trace back to its source and version so the application can reliably update, revoke, authorize, and verify the index.
