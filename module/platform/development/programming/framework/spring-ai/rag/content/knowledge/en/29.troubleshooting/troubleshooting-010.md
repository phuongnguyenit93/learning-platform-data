# Stale Data Persists After Update, Delete, or Access Revocation

In a **SPRING_AI_RAG** application, updating or deleting a document in the source system does not automatically guarantee that every copy inside the RAG pipeline is updated or removed. Content may linger in the vector store, keyword index, caches, summaries, parent/child chunks, object storage copies, or conversation history. An older ingestion job can also finish late and overwrite newer data. For access revocation, data may remain stored in the index yet must never continue appearing in retrieval results for users whose access was revoked.

You must distinguish three goals: **updating content so queries see the new version**, **deleting data so it is no longer used or retained beyond policy**, and **revoking access to block retrieval immediately when the policy decision takes effect**. These three goals have different timelines and control mechanisms. Never wait for physical deletion to finish before blocking access; likewise, never assume updating vectors automatically handles caches and derived artifacts.

This lesson guides you through diagnosing stale data after update/delete/revoke across the full RAG lifecycle. It focuses on revisions, event ordering, tombstones, idempotency, index generations, cache invalidation, ACL revalidation, deleting derived data, reconciliation, and regression testing. The objective is to ensure requests use only the right version and right permission scope while retaining verifiable proof that data was updated or purged as required.

## 1. Distinguishing the Three Incident Types

Before fixing, identify which incident type the user is experiencing:

| Incident Type | Symptom | Goal to Achieve |
|---|---|---|
| Stale content after update | Queries still return passages, figures, or rules from a prior revision | Serve only the active revision per policy |
| Lingering content after delete | A document deleted at source still appears in retrieval or citations | Remove from retrieval; purge copies per retention policy |
| Lingering content after revoke | A user who lost permissions can still retrieve content | Block access immediately per current permissions; purge snapshots and caches afterward |

A single document can experience all three simultaneously. For example, a procedure is superseded by a new version, the old version is retired, and a user group is removed from the ACL. Handle version visibility, deletion lifecycle, and authorization separately.

### 1.1. Distinguishing "Not Served" from "Physically Purged"

There are two distinct milestones:

- **Logical removal:** the application marks the resource invalid for retrieval. Filters, manifests, or policies prevent it from entering the candidate set.
- **Physical purge:** removing vectors, text chunks, caches, copies, and derived data within retention scope.

Logical removal must take effect quickly to avoid serving wrong or unauthorized content. Physical purge can happen via asynchronous workflows, provided it tracks status, deadlines, and completion evidence.

For revocation, access must be blocked the moment the new policy takes effect, even if old vectors have not yet been deleted. For deletion, tombstones or manifests must prevent data from surfacing while waiting for purge.

## 2. Mapping Every Copy of RAG Data

A document typically exists in more places than just the source file. Before concluding everything was wiped cleanly, inventory every copy and derived artifact produced by the pipeline.

| Component | Data That May Remain | Action to Check |
|---|---|---|
| Source system | File, revision, ACL | Update/delete/revoke at source |
| Object storage/staging | Temp uploads, normalized copies | Delete or apply retention |
| Extracted text | Parser/OCR text | Delete or regenerate from new revision |
| Chunk store | Chunks, parent chunks, child chunks | Delete by document/revision |
| Vector store | Embeddings and metadata | Delete vector IDs or retire generation |
| Keyword/full-text index | Text and term index | Delete/update alongside revision |
| Summary/enrichment | Summaries, entities, generated metadata | Rebuild or purge |
| Reranker/cache | Candidates, scores, query results | Invalidate by resource/scope |
| Answer cache | Answers containing content | Invalidate and re-authorize |
| Conversation/session | History with quotes or passages | Apply retention and access controls |
| Logs/traces | Prompts, chunk text, citations | Redact, retain, restricted audit |
| Backup/archive | Snapshots or backups | Apply retention schedule and legal hold |

Not every component shares the same deletion requirement. For instance, an audit record may need to retain metadata about an access decision while raw document text must be purged. Classify data and define retention policies per category.

## 3. Identifying the Active Revision and Authoritative Source

A common root cause is a pipeline lacking an explicit revision concept. Files with the same name may be updated repeatedly; an ingestion job using only the filename as an identifier mixes versions together.

Every document should carry distinct identifiers:

- **document_id:** stable identifier of the logical document.
- **source_revision:** revision or version issued by the source system.
- **content_hash:** hash of normalized content.
- **acl_revision:** access control list version.
- **ingestion_run_id:** content processing run identifier.
- **chunking_version:** version of chunking rules.
- **embedding_model_version:** model that produced the vectors.
- **index_generation:** index generation holding the data.

Never use worker timestamps as the sole authority to decide the newest version. Machine clocks drift, events arrive late, and older jobs can finish after newer jobs. Prefer ordered revisions/sequences supplied by the managing source.

### 3.1. Separating Content Revision from Permission Revision

Content and ACLs can change independently:

- **source_revision** changes when document content changes.
- **acl_revision** changes when users/groups/visibility change.
- **lifecycle_state** changes when a document is published, retired, deleted, or restored.

A document's content may stay unchanged while its ACL changes. You do not need to re-embed content solely because group membership changed if permission metadata can be updated separately; however, all related caches and authorization decisions must be refreshed.

Conversely, when content changes while ACL stays the same, update chunks and embeddings via the index versioning workflow while preserving permission boundaries.

### 3.2. Using Content Hashes to Detect Changes

Hashes reveal whether content actually changed or only metadata/filename changed. Compute hashes over a representation normalized by explicit rules—never arbitrarily strip meaningful elements like headers, tables, or Vietnamese diacritics.

Hashes do not replace `source_revision`. Two revisions may share identical content while differing in legal status or effective dates. Store both revision and hash.

## 4. Tracing the Update Event Path

When the source updates a document, the event must traverse these components:

1. Source writes the new revision.
2. Event or change feed is emitted.
3. Consumer receives and verifies the event.
4. Ingestion reads the right revision.
5. Parser/chunker produces derived data.
6. Embeddings are generated.
7. Vector and keyword indexes are updated.
8. Index generation or manifest is published.
9. Related caches are invalidated.
10. Retrieval sees only authorized revisions.

One step reporting success does not prove the entire chain completed. Track correlation IDs and per-stage status.

### 4.1. Detecting Lost or Partially Processed Events

Track event ID and source revision, emission time and consumer receipt time, consumer offset/sequence, retry count and dead-letter status, expected vs. completed chunk counts, upserted vector/keyword record counts, index generation publish state, and cache invalidation results.

If events fail to arrive, use polling/reconciliation to detect source revisions newer than the indexed revision. Never rely exclusively on webhooks when the source does not guarantee delivery.

### 4.2. Transactional Outbox and Change Data Capture

If the application controls the source system, a transactional outbox can record document changes and events in the same transaction. A publisher reads the outbox and dispatches events to the queue. This lowers the risk of a database commit succeeding without emitting an event.

Change data capture (CDC) can detect changes from database logs. However, CDC supplies raw data mutations only; consumers must still understand update, delete, ACL, and revision-ordering semantics.

Whether using outbox, CDC, or webhooks, consumers must still be idempotent and handle late-arriving events.

## 5. Handling Out-of-Order Events and Late-Finishing Old Jobs

Suppose the source emits revision 12 followed by revision 13. The job for revision 13 finishes first, while revision 12 lags and writes to the index last. If the consumer performs blind upserts without checking revisions, stale data overwrites fresh data.

Golden rule: **only valid revisions may be published**.

### 5.1. Comparing Revisions Before Writing and Publishing

Before writing derived data or updating the manifest, compare the job's revision against the known current revision. If the job is older, mark it stale and do not publish.

Example logic:

```java
public boolean mayPublish(
        long incomingRevision,
        long currentRevision) {

    return incomingRevision >= currentRevision;
}
```

In real systems, handle equal revisions as well. Same revision with the same content hash may be an idempotent retry; same revision with a different content hash is a conflict requiring investigation. Never allow a job with differing content to overwrite silently.

### 5.2. Fencing Tokens and Leases

If multiple workers can process the same document, use leases paired with monotonically increasing fencing tokens. A worker may publish only while its token remains the active token. A worker holding an expired lease cannot overwrite newer results even if it keeps running.

Fencing tokens must be checked at the commit/publish point, not merely at job start. Checking only at the start allows a worker to lose its lease between processing and index writes.

### 5.3. Retries Must Be Idempotent

An event may be delivered multiple times. Retrying the same revision must not create duplicate chunks or vectors.

Derive stable chunk IDs from document ID, source revision, chunking version, and position/content identity. Upsert or delete using known ID lists. Never generate random IDs on every retry without a deduplication cleanup mechanism.

## 6. Using Tombstones to Prevent Stale Data from Surfacing

A tombstone is a status record indicating that a resource or revision was deleted, retired, or invalidated. It tells the system that old data must not be served, even before physical deletion completes.

A tombstone may contain:

| Field | Purpose |
|---|---|
| `document_id` | Affected resource |
| `source_revision` | Deleted/retired revision |
| `lifecycle_state` | `deleted`, `retired`, or `revoked` |
| `event_id` | Source event |
| `event_sequence` | Event ordering sequence |
| `effective_at` | Effective timestamp |
| `reason_code` | Policy reason |
| `purge_status` | `pending`, `processing`, `completed`, `failed` |
| `retention_until` | Retention boundary if applicable |

Tombstones should not contain raw document text. They are lifecycle control metadata.

### 6.1. Tombstones Must Be Checked at Retrieval

While old vectors still exist, retrieval must exclude tombstoned resources. Use lifecycle manifests, metadata filters, or authorization services to block them. Ensure this check runs before content reaches the reranker, prompt, cache, or model.

If the tombstone store is unavailable, behavior for sensitive data must fail closed. Never assume absence of a tombstone check means the document remains valid.

### 6.2. Tombstones Must Not Be Deleted Too Early

If tombstones are deleted immediately after deleting vectors from the primary store, a lagging replica or backup restore can resurrect old data. Retain tombstones long enough to outlast retry windows, replication lag, and reconciliation; exact duration depends on your system.

## 7. Updating Documents Safely with Index Generations

Changing chunking, parsers, or embedding models often produces large volumes of new derived data. Overwriting live chunks piecemeal creates a mixed state: some chunks new, some chunks old.

A safe approach is building a new index generation:

1. Identify the current source revision.
2. Create a new generation with the chosen chunking/embedding versions.
3. Parse and chunk the full document scope.
4. Generate embeddings and write to the new generation.
5. Verify counts, metadata, ACLs, and retrieval smoke tests.
6. Confirm the generation still corresponds to the current revision.
7. Publish the manifest or alias pointing to the new generation.
8. Stop serving the old generation.
9. Delete the old generation per retention and rollback policy.

### 7.1. Manifests Identify Serving Data

A document manifest might contain:

```json
{
  "document_id": "policy-hr-001",
  "source_revision": 13,
  "content_hash": "sha256:...",
  "acl_revision": 8,
  "lifecycle_state": "published",
  "active_index_generation": "gen-2026-11-28-02",
  "chunking_version": "chunker-3",
  "embedding_model_version": "embedding-v2",
  "updated_at": "2026-11-28T10:00:00Z"
}
```

The manifest is the reference point telling retrieval which generation is active. If the manifest still points to the old generation after the new job finishes, the new content has not been published. If the manifest points to the new generation before data is ready, requests may hit an incomplete index.

Publishing should be atomic at the manifest/alias layer if the backend supports it. Otherwise, model states `building`, `validated`, `active`, and `retired`, and serve only `active` generations.

### 7.2. Keeping Bounded Rollback

Retaining the old generation during a rollback window can be helpful, provided the old generation stays non-serving by default. Never let automatic fallback switch back to an old index when the new index fails without verifying revisions and ACLs.

Rollback must be a controlled, audited decision permitted only while the old content remains policy-compliant.

## 8. Handling Deletes Across Every Layer

Deletion requires defining scope: deleting one revision, retiring an old version, deleting an entire logical document, or deleting data upon subject request. Each case has different effects.

### 8.1. Deleting by Document and Revision

One document may have many chunks. Maintain mappings from document ID and source revision to all chunk/vector IDs, parent-child IDs, summary IDs, and related records.

Do not locate chunks solely by scanning text, as that can miss empty chunks, summaries, or transformed content. Mappings must be created and updated during ingestion.

### 8.2. Deleting from the Vector Store and Other Indexes

Spring AI provides the `VectorStore` abstraction with an interface operation to delete by a list of document IDs. However, specific adapters may have differing semantics around filters, namespaces, soft deletes, and consistency. Verify the exact behavior of your backend.

Illustrative example:

```java
public void deleteIndexedChunks(List<String> chunkIds) {
    if (chunkIds == null || chunkIds.isEmpty()) {
        return;
    }

    vectorStore.delete(chunkIds);
}
```

This deletes only vector records. The application must still purge keyword indexes, summaries, caches, extracted text, object copies, and other derived data. If the adapter does not guarantee immediate deletion across all replicas, the lifecycle manifest must still block retrieval until purge is confirmed.

### 8.3. Exercising Caution When Deleting by Filter

Some backends support deletion by metadata filter, while others support only ID lists or impose limits. When filtering by document ID, verify syntax, namespace scope, and affected record counts before executing.

For destructive operations, prefer fetching ID lists from verified mappings, writing an audit record, executing in bounded batches, and verifying counts post-delete. Never run broad filters that could accidentally wipe another tenant or document.

### 8.4. Soft Delete vs. Hard Delete

Soft delete marks a resource as no longer served. Hard delete removes physical records or payloads. Soft delete supports synchronization and auditing; hard delete satisfies policy-mandated purges.

With soft delete, retrieval must always filter on lifecycle state and tombstones. With hard delete, tombstones or manifests are still needed to handle lagging replicas, event replays, and stale caches.

## 9. Access Revocation Must Block Access Before Purge

Access revocation is an authorization event. You do not need to wait for embeddings or vectors to be deleted before blocking the user.

A safe revocation workflow:

1. Permission source writes a new ACL revision.
2. Policy service enforces the deny rule or updated membership.
3. Retrieval uses current policy to block subsequent requests.
4. Caches scoped to the principal/security scope are invalidated.
5. ACL snapshots in vector/keyword indexes are updated.
6. Copies or broader-scope summaries are inspected and rebuilt/purged.
7. Audit logs record when the policy took effect and when index synchronization completed.

If step 2 has not taken effect, do not report revocation as complete. If the index snapshot has not yet updated while the policy service already denies access, data must still be blocked at revalidation before using evidence.

### 9.1. Revoking User, Group, and Tenant Access

- User leaves a group: all permissions inherited from that group must be recomputed.
- Group is deleted: never allow ACLs referencing the old group to remain valid.
- User switches tenants: never reuse caches or context from the previous tenant.
- Document changes owner: verify both old and new permissions.
- Document changes classification: principals with lower clearance must be blocked immediately.

### 9.2. Caches and Answers Generated Before Revocation

Answer caches may hold content a user was previously allowed to view. After revocation, caching by old user or scope keys is insufficient to permit reuse. Every cache hit must check the current policy version or authorization state.

Conversation history may also hold excerpts or prior answers. Define product policy: whether history is retained as an exchanged record or redacted/deleted when source access is revoked. Even if history is retained, never reuse that content as evidence for fresh retrieval if current permissions forbid it.

## 10. Invalidating Caches by Resource and Security Scope

Caches can exist at multiple layers: query embeddings, retrieval results, reranker results, contexts, answers, CDN/API responses, and per-instance local in-memory caches.

When a document is updated/deleted/revoked, identify which caches depend on that document. Invalidating only by query text is insufficient because the same document can appear across many different queries.

Cache keys or cache tags should bind to tenant/security scope, relevant document IDs and revisions if known, ACL/policy revision, corpus/index generation, normalized query and filters, and prompt/model version when caching answers.

### 10.1. Cache Tags and Dependency Mapping

If the answer cache stores evidence ID lists, maintain a reverse mapping from document ID to cache entries. When a document changes or is deleted, invalidate entries depending on that document.

If full dependency mapping is infeasible, use versioned namespaces or short TTLs combined with authorization checks on every read. TTL only bounds staleness duration; it never replaces immediate revocation enforcement.

### 10.2. Cache Invalidation Failures

When cache invalidation fails:

- Record `pending`/`failed` status.
- Retry with bounded limits.
- Revalidate authorization before returning any cache hit.
- Never serve a cache entry stamped with an old policy version for sensitive documents.
- Alert when purge/revocation SLAs are breached.

Never report "deletion complete" solely because an invalidation event was sent.

## 11. Handling Summaries, Parent-Child Structures, and Derived Data

A chunk may be summarized, have entities or keywords extracted, generate synthetic questions, or roll up into a document-level summary. Deleting the original chunk without deleting/rebuilding these artifacts can still leave content behind.

Map the dependency graph:

```text
source document -> extracted text -> chunks -> embeddings
               -> summaries/entities -> cached answers
```

When a node changes, identify every descendant needing rebuild or purge. Derived data must preserve provenance: source document IDs, source revisions, ACL scope, and generation.

### 11.1. Multi-Source Summaries

If a summary aggregates multiple documents, deleting one source can invalidate the summary. Do not wait until every source is deleted to remove the summary; re-evaluate content and permissions across remaining sources.

A summary's permissions must be no broader than the strictest permissions of its underlying sources. When one source is revoked, the summary may need rebuilding from remaining authorized sources or complete purging.

### 11.2. Conversation Memory and History

If the system stores conversations or memory containing document excerpts, those form a separate copy category. Access to history must obey retention policies and user permissions, and history must never automatically be treated as valid corpus evidence.

When a data deletion request arrives, clarify whether scope covers history, caches, logs, analytics, and backups. Never claim a full purge if some copies remain under retention/legal hold; report exact status per policy.

## 12. Logging, Auditing, and Backups

Logs can contain raw prompts, chunk text, citations, or answers. A purge workflow that wipes only the vector store may still leave content inside logs.

Classify logs:

- Operational metrics: counts, latencies, statuses, reason codes.
- Security audit: principal, action, resource ID, policy version, and decision.
- Debug payloads: raw text or prompts only when strictly necessary, with separate access controls and retention.
- Provider telemetry: data sent to external services per configuration and contract.

Prefer logging IDs, hashes, and reason codes rather than raw content. If debug payloads are stored, enforce appropriate retention, encryption, access audits, and deletion procedures.

Backups and archives typically follow separate retention schedules. A purge request may require marking tombstones so that when a backup is restored, deleted data is not reactivated. After a restore, rerun tombstones/reconciliation before opening retrieval traffic.

Legal holds or mandatory retention requirements may restrict hard deletion. In those cases, separate "not served in RAG" from "purged from all copies", explicitly documenting scope and processing timestamps.

## 13. Periodic Reconciliation Between Source and Index

Event-driven updates can miss events. Run a reconciliation process comparing source state against manifests and indexes.

Reconciliation can check:

- Source revision newer than active revision.
- Source document deleted while manifest remains published.
- ACL revision newer than ACL snapshot.
- Missing or extra chunk IDs compared to manifest.
- Vector count mismatching chunk count.
- Index generation mismatching manifest.
- Tombstones with incomplete purges.
- Cache dependencies still referencing retired documents.
- Summaries built from old revisions.

### 13.1. Do Not Auto-Delete Simply on Mismatch

Reconciliation must classify drift before acting. An index holding more chunks than the manifest may reflect an old generation retained for rollback, not necessarily orphans. Distinguish `active`, `retired`, `building`, and `pending-delete` generations.

Actions may include reindexing, updating ACLs, retiring generations, purging orphans, invalidating caches, or raising human-actionable alerts. Every destructive action requires a dry-run/count check and auditing.

### 13.2. Drift Reporting and SLAs

Monitor update propagation lag, ACL revocation latency, delete purge latency, stale revision counts, orphan vector/chunk counts, cache invalidation backlog, tombstone pending age, and reconciliation failure rates.

Set SLAs by sensitivity tier. Access revocation typically requires much faster enforcement than physical purges from backups. Reports must separate access-blocking time from physical purge completion time.

## 14. Example Lifecycle Workflow in Spring

You can model document state with an application-defined enum:

```java
public enum DocumentLifecycleState {
    BUILDING,
    ACTIVE,
    RETIRED,
    DELETED,
    REVOKED
}

public record DocumentIndexManifest(
        String documentId,
        long sourceRevision,
        long aclRevision,
        String contentHash,
        String indexGeneration,
        DocumentLifecycleState state) {
}
```

The update workflow should publish a new generation only after checking revisions:

```java
public void publishRevision(
        String documentId,
        long incomingRevision,
        String generation) {

    DocumentIndexManifest current =
            manifestRepository.find(documentId);

    if (current != null
            && incomingRevision <= current.sourceRevision()) {
        throw new StaleRevisionException(documentId);
    }

    generationValidator.validate(documentId, generation);
    manifestRepository.activate(
            documentId, incomingRevision, generation);
}
```

This is an architectural illustration. In production, checking the revision and updating the manifest must be atomic or protected by optimistic locking/fencing tokens. Do not read `current` and write `activate` in two unguarded asynchronous steps, because two workers could both pass the check.

Example purging vector IDs with Spring AI:

```java
public void purgeChunks(List<String> chunkIds) {
    if (chunkIds == null || chunkIds.isEmpty()) {
        return;
    }

    vectorStore.delete(chunkIds);
}
```

Verify Spring AI interfaces and adapters against your exact version, especially delete semantics, batch limits, namespaces, and consistency. This method does not automatically clear caches, keyword indexes, summaries, object storage, or logs.

### 14.1. Blocking Stale Revisions at Retrieval

Before using a candidate, compare chunk metadata against the active manifest:

- Document lifecycle state must be `ACTIVE`.
- Chunk source revision must equal the servable revision.
- Index generation must match the active manifest.
- ACL revision must remain valid or be confirmed by the policy service.
- Tenant and principal must be authorized.

Candidates failing any condition must be dropped before reranking and generation. If the manifest or policy cannot be verified for sensitive data, fail closed.

## 15. Testing Race Conditions and Recovery Scenarios

Stale-data bugs surface far more often during concurrency and failure recovery than during happy paths.

| Scenario | Mandatory Outcome |
|---|---|
| Revision 12 job finishes after revision 13 | Revision 12 is not published |
| Update event delivered twice | No duplicate chunks/vectors created |
| Delete arrives before an older update event | Tombstone prevents old update from resurrecting document |
| ACL revoked while retrieval is in flight | Revalidation blocks evidence no longer authorized |
| Cache invalidation fails | Cache hits still undergo policy/version checks |
| Index replica has not deleted yet | Tombstone/manifest blocks retrieval |
| Backup restore contains deleted documents | Reapply tombstones before opening traffic |
| Worker loses lease mid-job | Fencing token blocks late publish |
| Summary depends on a revoked source | Summary is rebuilt or purged |
| Partial batch delete fails | Purge status stays pending with retries and alerts |

### 15.1. Verification After Each Operation

After an update:

- Queries observe the new revision's content.
- Old revision content never appears.
- Citations point to the right revision.
- Chunk counts and manifest are consistent.

After a delete:

- Resource never appears in retrieval.
- Vector/keyword IDs are deleted or tombstoned.
- Related caches and summaries are handled.
- Purge job records completed status or reason for pending state.

After a revocation:

- Revoked principal cannot retrieve or receive cache hits containing the content.
- Still-authorized principals retain access per policy.
- ACL snapshots and policy versions are refreshed.
- No content leaks via rerankers, prompts, history, or logs outside allowed scope.

## 16. Diagnostic Ladder When Stale Data Still Appears

Proceed in order using a specific document ID and test principal:

1. Check the authoritative source: revision, lifecycle state, and ACL revision.
2. Confirm the update/delete/revoke event was emitted and consumed.
3. Inspect event sequence, retries, dead-letter queues, and running older jobs.
4. Read the active manifest to see which revision and generation are serving.
5. Inspect chunk IDs, source revisions, and ACL revisions in the index.
6. Inspect vector store and keyword index using stored mappings.
7. Inspect tombstone/lifecycle filters.
8. Verify current authorization for the principal.
9. Inspect retrieval caches, answer caches, and cache dependencies.
10. Inspect reranker/context and derived summaries.
11. Check conversation history, logs, or traces if content surfaces only there.
12. Check replica lag, backup restores, or an old active generation.
13. Run reconciliation and verify purge status.

If content surfaces only for one specific user, prioritize inspecting ACLs, principal cache scopes, and policy versions. If all users see an old revision, check the manifest, index alias, and event ordering.

## 17. Observability and Alerting

Metrics to track:

| Metric | Meaning |
|---|---|
| `source_to_index_lag` | Time from source revision to active index |
| `stale_revision_hits` | Candidates carrying outdated revisions detected |
| `tombstone_block_count` | Results blocked by tombstones |
| `acl_revocation_latency` | Time from revocation to request blocking |
| `delete_purge_latency` | Time from deletion to purge completion |
| `orphan_chunk_count` | Chunks lacking valid mappings |
| `cache_invalidation_backlog` | Cache entries awaiting invalidation |
| `out_of_order_event_count` | Older events arriving after newer events |
| `stale_job_publish_rejected` | Outdated jobs blocked from publishing |
| `reconciliation_drift_count` | Discrepancies across source/manifest/index |

Trigger alerts when revocation latency or stale revision hits exceed thresholds, tombstones stay pending too long, dead-letter queues grow, or a backup restore lacks reconciliation. Never use raw document text or user/group lists as metric labels.

Every lifecycle action needs an audit event recording document ID, revision, event ID, actor/service identity, action, policy version, timestamp, and outcome. Audit logs should not contain raw document content.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Updating only the source file | Vectors and caches keep old content | Track full data lineage |
| Using filename as version | Revisions collide | Use source revision and content hash |
| Allowing old jobs to upsert after new jobs | Fresh data is overwritten | Revision checks and fencing tokens |
| Deleting vectors while keeping keyword index | Hybrid search still returns old content | Purge all retrieval branches |
| Waiting for physical purge before revoking access | Users keep reading revoked data | Deny immediately via current policy |
| Deleting only raw chunks | Summaries/caches/history keep content | Follow the dependency graph |
| Invalidating caches only by query | Other queries keep stale results | Dependency mapping or versioned namespaces |
| Deleting tombstones too early | Replicas/event replays resurrect data | Retain tombstones past recovery windows |
| Treating write ack as searchable | Queries see stale or missing data | Verify index visibility |
| Skipping periodic reconciliation | Lost events persist indefinitely | Reconciliation and drift alerts |
| Opening traffic immediately after backup restore | Deleted documents reappear | Reapply tombstones before cutover |
| Reporting purge complete upon sending event | No deletion proof | Track every stage through `completed` |

## 19. Step-by-Step Troubleshooting Workflow

1. Identify the incident type: stale update, deleted content, or revoked access.
2. Record document ID, source revision, ACL revision, tenant, and test principal.
3. Inspect the authoritative source and current lifecycle state.
4. Trace events, sequences, retries, and active jobs.
5. Inspect the manifest, active index generation, and chunk mappings.
6. Block retrieval immediately using tombstones, lifecycle state, or current policy.
7. Update/rebuild chunks and embeddings or purge corresponding IDs.
8. Delete/refresh keyword indexes, summaries, caches, and derived data.
9. Handle history, logs, and backups per retention and legal hold policies.
10. Run reconciliation to locate orphans, stale revisions, and unprocessed copies.
11. Run regression tests for update/delete/revoke and race conditions.
12. Declare completion only with verified evidence across every required scope.

If the incident involves sensitive data, block access first, then finish purging and investigate the leak path. Never let requests continue serving stale content simply because a deletion workflow is awaiting retries.

## 20. Checklist Confirming Data Has Been Handled

**After Update**

- [ ] New source revision and content hash are verified.
- [ ] New event has been processed by the consumer.
- [ ] Older jobs cannot publish after the new revision.
- [ ] New chunks/embeddings reside in the active generation.
- [ ] Old revisions are no longer served by retrieval.
- [ ] Citations and caches reflect the right revision.

**After Delete**

- [ ] Tombstone/lifecycle state blocks retrieval immediately.
- [ ] Vector IDs and keyword records are handled.
- [ ] Chunks, summaries, parent-child items, and object copies are checked.
- [ ] Retrieval/answer caches are invalidated or revalidated.
- [ ] History, logs, and backups are handled per retention/legal hold.
- [ ] Purge job has completion status and proof.

**After Access Revocation**

- [ ] Current policy denies the revoked principal/group.
- [ ] New requests cannot obtain content via retrieval or caches.
- [ ] Revalidation runs before reranking and generation.
- [ ] ACL snapshots and policy revisions are synchronized.
- [ ] Summaries and derived data do not widen permissions.
- [ ] Audit timestamp exists for when revocation took effect.

**Reconciliation and Operations**

- [ ] Manifest, revisions, and chunk mappings exist.
- [ ] Event consumers are idempotent and guard against out-of-order delivery.
- [ ] Tombstones are retained past retry/replication/restore windows.
- [ ] Reconciliation detects drift and orphan records.
- [ ] Metrics track update lag, revoke latency, and purge latency.
- [ ] Regression tests cover races, retries, caches, and backup restores.

Stale data after update, delete, or revocation usually persists because one copy or asynchronous job has fallen out of sync. Establish current revisions and permissions from the authoritative source, use manifests and tombstones to block invalid data, prevent old jobs from publishing, and process all vectors, keyword indexes, caches, and derived artifacts along the dependency graph. Only when retrieval serves the right revision, revocation is enforced, and purges are verified under retention policy should the incident be considered resolved in a Spring AI RAG application.
