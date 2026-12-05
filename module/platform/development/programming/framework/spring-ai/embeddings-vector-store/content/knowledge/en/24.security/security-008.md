# Designing Retention Periods and Deleting Data from Indexes, Replicas, and Backups

In a semantic search system, data does not reside solely in source documents. When an application ingests documents into Spring AI, content is typically split into small segments (chunks), converted into embedding vectors, tagged with metadata, and written to `VectorStore`. During operation, data can also appear in caches, read replicas, snapshots, logs, processing queues, and backups.

Consequently, deleting a document from its original storage location is not enough to conclude that the data has been removed from the system. A reliable retention policy must define what data is kept, for how long, which event starts the retention clock, where deletion commands must be sent, and what evidence confirms deletion is complete.

This lesson focuses on the data lifecycle in Spring AI applications using `EmbeddingModel` and `VectorStore`. The goal is to build an executable, safely retryable, and verifiable workflow when data expires or a deletion request arrives.

## 1. Identifying the Full Scope of Data to Manage

Before setting retention periods, map out the data from ingestion through deletion. A single document can produce multiple derived records, each with its own lifecycle.

| Data group | Examples | What needs to be managed |
|---|---|---|
| Source data | PDF, HTML, database records, uploaded files | Original retention period, versions, and storage locations |
| Processed content | Normalized text, chunks, excerpts | Deleting all chunks belonging to the corresponding document and version |
| Embedding vectors | Vectors generated from each chunk | Deleting vectors along with associated metadata |
| Metadata | `sourceId`, `tenantId`, creation timestamp, classification | Defining deletion scope and supporting traceability |
| Indexes and replicas | Primary `VectorStore`, read replicas, secondary indexes | Tracking replication lag and confirming deletion |
| Ephemeral data | Caches, retrieval results, queues, dead-letter queues | Deleting or invalidating stale data |
| Operational data | Logs, traces, error reports, analytics data | Limiting sensitive content and separate retention periods |
| Backups | Snapshots, database backups, WALs, data exports | Expiration, access controls, and handling on restore |

Embeddings are derived data, yet they can still reveal information about source content or allow reconstructing text segments if the system also stores chunk content. Therefore, never assume vectors do not need protection.

Distinguish three key states:

- **Stopped serving (logical deletion):** data is marked invalid and excluded from retrieval results. Physical records may still exist while awaiting synchronization or deletion.
- **Removed from active systems (online physical deletion):** data has been deleted from the primary index, online replicas, caches, and scoped derived stores.
- **Backup lifecycle expiration:** backups containing the data have reached retention expiration or been processed through an approved deletion workflow. This milestone typically completes on a different timeline from online deletion.

These three states are not synonymous. Deletion reports must clearly state which state has been achieved at each data layer.

## 2. Building an Enforceable Retention Policy

A solid policy must answer four questions: what data types are kept, how long they are kept, what event starts the clock, and what the system must do upon expiration.

Retention periods should not be chosen arbitrarily or set to one blanket number for all data. Account for processing purpose, customer commitments, applicable regulations, data classification, operational needs, and incident recovery capability. When multiple requirements apply concurrently, the policy must specify how to handle differing durations or valid legal/data holds.

Example policy matrix:

| Data type | Clock-start event | Action on expiration |
|---|---|---|
| Business documents | Creation date or end of processing purpose | Delete source and emit deletion commands for derived data |
| Chunks and embeddings | Inherit source document expiration | Delete from `VectorStore` and secondary indexes |
| Retrieval caches | Creation time or source invalidation time | Expire via TTL and actively invalidate on deletion commands |
| Technical logs | Log write timestamp | Delete or anonymize per log policy |
| Backups | Backup creation timestamp | Expire per backup schedule; apply tombstones on restore if needed |

Each policy should have a version identifier and at least these attributes:

- Scope of application: data type, tenant, source, or document group.
- Trigger event and retention duration.
- Expiration action: alert, restrict access, delete, or archive.
- Approved exceptions, exception expiration timestamp, and accountable owner.
- Policy version, approver, and effective date.

Store an explicit expiration timestamp, such as `expiresAt`, on the document management record. A periodic job can locate records that have reached expiration, while deletion decisions must rely on the defined policy and active exception status. If a document is under a valid hold, the job must record the deferral reason and re-evaluate once the exception ends.

## 3. Designing Identifiers and Source–Chunk–Embedding Lineage

To delete accurately, the application must know which records a document produced. Never rely on approximate similarity search content to infer which records to delete.

A lineage model can use the following identifiers:

| Attribute | Meaning |
|---|---|
| `tenantId` | Customer or organization scope owning the data |
| `sourceId` | Stable identifier of the source document |
| `sourceVersion` | Indexed content version |
| `chunkId` | Unique identifier of an individual chunk |
| `indexGeneration` | Index generation that received the data |
| `createdAt` | Timestamp when derived record was created |
| `expiresAt` | Policy-defined expiration timestamp |
| `deletionState` | Processing state of a deletion request |

Each chunk should carry enough metadata to identify tenant, source, version, and expiration. For example:

~~~java
Map<String, Object> metadata = Map.of(
    "tenantId", tenantId,
    "sourceId", sourceId,
    "sourceVersion", sourceVersion,
    "chunkNumber", chunkNumber,
    "expiresAt", expiresAt.toString()
);

Document chunk = new Document(chunkId, chunkText, metadata);
vectorStore.add(List.of(chunk));
~~~

This snippet illustrates attaching metadata to a `Document` before writing to `VectorStore`. Field names must stay consistent across ingestion, retrieval, deletion, and verification flows. In multi-tenant systems, `tenantId` must be checked at the application layer and inside query filters; a deletion request for one tenant must never affect another tenant.

Chunk IDs should be stable within a single document version. You can derive IDs from `sourceId`, `sourceVersion`, and chunk sequence number, or store chunk mappings in a dedicated management store. When a document changes, create a new version so old and new data can be distinguished. Never reuse IDs in a way that causes a deletion of an old version to accidentally delete records belonging to a new version.

A document management table or chunk catalog can maintain the `sourceId` → `sourceVersion` → `chunkId` relationship. This list enables precise deletion by ID even when a backend's metadata filtering is limited. Metadata in `VectorStore` remains helpful for querying and group operations, but should not be the sole lineage record when high deletion reliability is required.

## 4. Organizing Lifecycle-Driven Deletion Workflows

A deletion workflow should maintain explicit state and support idempotent execution. Requests may originate from an expiration scheduler, an administrator, a source system, or a data-subject deletion workflow.

~~~mermaid
flowchart TD
    A["Detect expiration or receive deletion request"] --> B["Check scope, policy, and exceptions"]
    B --> C["Record tombstone and deletion event"]
    C --> D["Block retrieval of revoked data"]
    D --> E["Delete chunks and embeddings from VectorStore"]
    E --> F["Purge caches, secondary indexes, and online replicas"]
    F --> G["Verify results and record evidence"]
    G --> H{"All online layers confirmed?"}
    H -->|No| I["Route to retry or error-handling queue"]
    I --> E
    H -->|Yes| J["Track backup expiry and deletion manifest"]
    J --> K["Close request with achieved status"]
~~~

**Step 1: validate the request.** Identify the document, version, tenant, requester, and policy basis. Check for active data holds or approved exceptions. Deletion requests by `sourceId` must explicitly specify whether to delete a single version or all versions.

**Step 2: record a tombstone.** A tombstone marks that a source or version has been revoked. Write the tombstone before issuing deletion commands so both retrieval and ingestion flows recognize that state. Tombstones also prevent a slow ingestion job or re-sync from reintroducing deleted data into the index.

**Step 3: emit a durable deletion event.** When request state lives in a relational database while `VectorStore` is a separate system, the two updates do not typically share a single transaction. Use a transactional outbox: write the deletion state and outbox event in the same database transaction, then have a worker read the outbox and execute the deletion in `VectorStore`. The worker marks the event complete only after receiving confirmation and updating state.

**Step 4: delete derived data.** Delete using the stored `chunkId` list or a fully scoped metadata filter. Evict caches by `sourceId` and `sourceVersion`, invalidate stored retrieval results, and propagate requests to secondary indexes or replicas.

**Step 5: verify and handle errors.** Re-check every data layer. If a backend is temporarily unavailable, keep the request pending, retry with backoff, and bound retry attempts within a time window. Once thresholds are exceeded, move the event to a dead-letter queue for investigation; never mark a request complete simply because a worker dispatched the delete command.

Deletion operations must be idempotent: re-running the same request must not corrupt state or accidentally delete a newer version. Use `deletionRequestId` as an idempotency key and persist per-target deletion outcomes.

## 5. Executing Deletions with Spring AI VectorStore

Spring AI provides the `VectorStore` abstraction so applications can add documents, run similarity searches, and delete data. Depending on the backend, deletion can target an ID list or a metadata filter expression.

### Deleting by ID List

When the application has persisted the list of chunk IDs for a version, deleting by ID clearly bounds the scope:

~~~java
List<String> chunkIds = chunkCatalog.findChunkIds(sourceId, sourceVersion);

if (!chunkIds.isEmpty()) {
    vectorStore.delete(chunkIds);
}
~~~

In this example, `chunkCatalog` manages the relationship between source documents and chunks. The ID list should be paginated or split into appropriately sized batches if a document has many chunks. Respect backend request size limits and record per-batch outcomes so failed batches can be retried.

### Deleting by Metadata Filter

If the backend supports filter-based deletion, you can target all chunks belonging to a source and version:

~~~java
Filter.Expression filter = new FilterExpressionBuilder()
    .eq("tenantId", tenantId)
    .and()
    .eq("sourceId", sourceId)
    .and()
    .eq("sourceVersion", sourceVersion)
    .build();

vectorStore.delete(filter);
~~~

This expression illustrates building a deletion predicate with `FilterExpressionBuilder`. Check how thoroughly your `VectorStore` backend supports operators, data types, and filter-based deletion. Metadata filtering support during similarity search does not automatically prove the backend supports the same expression for deletion.

Avoid filtering solely by `sourceId` if a document has multiple versions and the application needs to keep the latest version. Likewise, never omit `tenantId` in multi-tenant operations. Before running bulk deletions, verify the filter with a bounded read query and check the expected count of affected records.

### Combining VectorStore with a Deletion Orchestrator

`VectorStore` does not manage the full lifecycle of source data, backups, caches, and replicas. The application should include an orchestrator responsible for coordinating across systems:

~~~java
public void deleteSourceVersion(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String deletionRequestId) {

    deletionLedger.markRequested(
        deletionRequestId, tenantId, sourceId, sourceVersion);

    List<String> chunkIds =
        chunkCatalog.findChunkIds(tenantId, sourceId, sourceVersion);

    if (!chunkIds.isEmpty()) {
        vectorStore.delete(chunkIds);
    }

    cache.evictSourceVersion(tenantId, sourceId, sourceVersion);
    deletionLedger.markOnlineTargetsProcessed(deletionRequestId);
}
~~~

This is an architectural example with hypothetical application components such as `deletionLedger`, `chunkCatalog`, and `cache`. In a real system, do not treat sequential calls like these as a distributed transaction. Persist per-target state, dispatch tasks via an outbox or durable workflow, and transition to online-complete only after receiving required confirmations. If a worker stops mid-run, the next run must resume from unfinished targets.

## 6. Handling Replicas and Rebuilt Indexes

Some vector databases or deployment topologies use read replicas, distributed nodes, or asynchronous replication. After deleting on a write node, a replica may still return data for some time due to replication lag.

The application must determine:

- By what mechanism the backend guarantees deletes propagate to replicas.
- Which metrics expose replication status or replica lag.
- Whether read queries can hit out-of-sync replicas.
- What milestone counts as deletion confirmation across all online layers.

During replication lag, application-layer tombstones should block results from revoked sources. This mechanism is an additional safeguard; it does not replace physically deleting data from replicas.

Indexes may also be rebuilt from source stores or snapshots. Therefore, re-indexing workflows must check tombstone state and retention policies before ingesting each document. If a new index is built from an old export, previously deleted documents could reappear. Maintain a durable deletion list or event log so deletions can be re-applied after index rebuilds.

When switching `indexGeneration`, track which generations are active, which are still serving traffic, and which have been retired. A source is considered removed from online systems only when it no longer appears in any index generation capable of receiving queries.

## 7. Designing Expiration for Backups and Restore Workflows

Backups are typically created on a schedule and may contain data already deleted from online indexes. Therefore, backup policies require independent expiration periods, access controls, and restore-time handling.

Key principles to apply:

1. Define retention lifetimes for every type of backup, snapshot, and data export. Backup schedules and backup retention must be designed together to determine when the last copy expires.
2. Restrict read, download, and copy permissions on backups. Encrypt backups at rest and in transit, and manage encryption keys under dedicated policies.
3. Track which backups may contain a given source or tenant's data. Never put sensitive content into manifests or logs solely for tracking purposes.
4. When a backup expires, delete or destroy the copy per storage system capabilities and record execution results.
5. When restoring an old backup, re-apply tombstones or the deletion manifest before opening the service to queries. Otherwise, data deleted after the backup was taken could return to the system.

A deletion manifest is a controlled list of sources or versions revoked after a backup's creation time. Restore workflows can load the backup into an isolated environment, apply the manifest, verify deleted items, and only then allow live traffic. Protect the manifest from unauthorized modification and retain it long enough to cover the lifecycle of all restorable backups.

In some architectures, encrypting with per-tenant or per-data-group keys can support crypto-erasure (deletion by destroying keys). This approach is meaningful only if every copy of the data is encrypted with the corresponding key, no recoverable backup of the key remains, and plaintext is not stored elsewhere. Destroying a key does not automatically erase plaintext in caches, logs, exports, or backups encrypted with a shared key. Evaluate the key model and all physical copies before treating crypto-erasure as proof of deletion.

## 8. Verifying and Storing Proof of Deletion

A deletion request should track per-target states rather than a single generic `deleted` flag. For example:

| State | Meaning |
|---|---|
| `REQUESTED` | Request received and validated |
| `TOMBSTONED` | Revocation recorded and ingestion/retrieval paths blocked |
| `VECTOR_STORE_DELETED` | Deletion confirmed in the primary `VectorStore` |
| `REPLICAS_CONFIRMED` | In-scope online replicas synchronized |
| `CACHE_PURGED` | Associated caches and retrieval results invalidated |
| `BACKUP_EXPIRY_SCHEDULED` | Affected backups identified and expiration or handling scheduled |
| `VERIFIED` | Mandatory checks passed per policy scope |
| `FAILED / NEEDS_REVIEW` | One or more deletion targets failed or require operator intervention |

The `BACKUP_EXPIRY_SCHEDULED` state indicates only that backup handling has been scheduled; it does not mean all backups have been deleted immediately. Reports to requesters must accurately describe the scope and completion timeline for each layer.

Store minimal proof including `deletionRequestId`, `tenantId`, `sourceId`, `sourceVersion`, policy ID, receipt timestamp, execution timestamp, target system, expected and actual record counts, verification outcome, attempt count, and error codes. Restrict access to the audit ledger and avoid storing document content, chunks, or embeddings in logs.

Post-deletion verification should combine multiple checks:

- Exact lookups of known `chunkId` values in `VectorStore` or the corresponding data store.
- Queries by `tenantId`, `sourceId`, and `sourceVersion` to detect remaining records.
- Checks across caches and secondary indexes using the same identifiers.
- Checks on replica synchronization status.
- Similarity queries with known test data to detect any retrieval path still returning old content.
- Checks verifying re-ingestion and re-indexing flows do not recreate tombstoned data.

A similarity query failing to return the expected passage is insufficient proof of deletion, because results also depend on similarity thresholds, `topK`, and filters. Stronger proof comes from ID lookups, exact filters, and per-target storage state verification.

## 9. Failure Scenarios to Test

A workflow is reliable only when it handles mid-flight failures:

- A deletion worker writes the tombstone but crashes before calling `VectorStore`.
- `VectorStore` deletes some batches successfully while another batch fails.
- Replicas continue returning data during synchronization lag.
- Caches get repopulated from a stale source after deletion.
- An ingestion task starts before a deletion request arrives and finishes afterward.
- Re-indexing uses an old snapshot and reintroduces revoked data.
- A backup is restored after an online deletion request has completed.
- Duplicate deletion requests arrive or two workers process concurrently.
- A filter omits `tenantId` or `sourceVersion`, risking out-of-scope deletion.

In particular, test races between ingestion and deletion. Ingestion workers must check tombstone status right before writing to the index, or use versioning and ordering controls to guarantee revoked data cannot be written back. If deletion arrives first yet an older ingestion task writes afterward, the system must detect and purge the newly appeared data.

## 10. Implementation Checklist

- [ ] Inventoried data sources, chunks, embeddings, metadata, caches, replicas, logs, and backups.
- [ ] Every data type has a retention policy, clock-start event, and expiration action.
- [ ] Every chunk has identifiers and metadata sufficient to trace back to tenant, source, and version.
- [ ] Tombstones or an equivalent mechanism block retrieval and prevent ingestion/re-indexing from recreating deleted data.
- [ ] Deletion requests are durably persisted and support idempotent retries.
- [ ] Verified actual ID-based and filter-based deletion capabilities of the target `VectorStore` backend.
- [ ] Separate confirmation states exist for `VectorStore`, replicas, caches, secondary indexes, and backups.
- [ ] Restore workflows apply the deletion manifest before opening the service.
- [ ] Post-deletion verification and audit evidence exist without retaining sensitive content.
- [ ] Tested partial failures, replication lag, concurrent ingestion, and restores from old backups.

Designing retention periods and data deletion is an integral part of data architecture in semantic search applications. When provenance identifiers, policies, tombstones, deletion workflows, and verification evidence are designed together, development teams can manage the lifecycle of embeddings and derived data consistently—even across multiple indexes, replicas, and backups.
