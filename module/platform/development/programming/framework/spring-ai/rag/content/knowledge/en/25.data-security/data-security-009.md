# Deleting Documents, Revoking Permissions, and Invalidating Cached Data

In RAG, once a document is ingested, it can produce numerous copies and derived artifacts: normalized text, chunks, embeddings, vector store records, search index entries, summaries, cached retrieval results, and content retained in conversation memory. Therefore, deleting the original file or removing a single vector record does not guarantee that the data disappears from every retrieval path.

When an owner requests document deletion or an administrator revokes permissions, the application must ensure two distinct outcomes. First, data is no longer accessible the moment the decision takes effect. Second, copies and derived data are deleted or invalidated according to the system's retention policy. Permission revocation must take effect rapidly, even if physical deletion takes time to complete.

In the **SPRING_AI_RAG** module, document deletion must be designed as an end-to-end data lifecycle workflow. This lesson explains how to identify affected data, revoke ACLs, delete sources and vectors, invalidate caches, handle async jobs, verify results, and maintain an audit trail without retaining deleted content.

## 1. Why Is Document Deletion Complex in RAG?

An ingested PDF file may pass through many stages:

~~~text
Original file
  |
  v
Object storage / Document repository
  |
  v
Parser and normalization
  |
  v
Document + metadata
  |
  v
Chunking
  |
  +------> Chunk store
  |
  v
Embedding model
  |
  v
Vector store
  |
  +------> Search index / metadata index
  |
  +------> Retrieval cache
  |
  +------> Answer / semantic cache
  |
  +------> Summary / conversation memory
  |
  v
Prompt context and answer
~~~

Each component may use a different storage engine, replication mechanism, and retention period. For instance, deleting a file in object storage does not automatically delete embeddings in the vector database. Deleting vectors does not automatically remove answers stored in a semantic cache. Revoking permissions at the source also does not refresh a cache holding stale results.

A complete deletion workflow must know what data was derived from a document, what is currently referencing it, where copies may live, and which systems must receive the deletion event.

Common risks include:

- The retriever continues returning deleted chunks.
- Caches return answers generated from revoked documents.
- A replica or secondary index still holds stale records.
- Document content entered a conversation summary and keeps resurfacing in later turns.
- An in-flight ingestion job recreates chunks after deletion.
- Logs or traces store verbatim context.
- A tenant can read copies of documents belonging to another tenant.
- The system reports deletion success even though a secondary data store never received the command.

## 2. Distinguishing Document Deletion, Permission Revocation, and Cache Invalidation

These three operations have related but distinct goals.

| Operation | Goal | Outcome to Guarantee |
|---|---|---|
| Document deletion | Remove the document and copies/derived data per policy | Document no longer exists in managed stores once workflow completes |
| Permission revocation | Prevent a principal or group from continuing access | Every new request is immediately denied per current policy |
| Cache invalidation | Prevent stale data from being served out of cache | Cache miss or serve only data verified as still valid |

Permission revocation can apply to a user, a group, or an entire document without deleting the document. Conversely, document deletion typically makes the data unavailable to any principal within managed scope, including previously authorized users.

Cache invalidation is necessary in both cases. A cache hit can bypass source queries and ACL checks if cache keys or permission check logic are poorly designed.

For example, an HR document remains active while a user leaves the HR group. The application must revoke permissions immediately, invalidate caches that might hold HR content for that principal, and keep the document available for authorized HR staff. If the document is deleted per retention rules, the system must delete both the original and all derived copies.

## 3. Determining the Scope of Data to Delete

Before executing deletion, determine the document identity and all data derived from it. Relying on filename alone is insufficient because filenames can collide, change, or be reused.

A document identity can include:

- Stable document ID.
- Tenant ID or workspace ID.
- Source URI or object key.
- Source version or revision.
- Ingestion job ID.
- Set of generated chunk IDs.
- Embedding/index record IDs.
- Associated cache keys or tags.
- Summaries or derived artifacts referencing the source.

Persist provenance relationships between the original source and derived data right from ingestion. For example, each chunk should store document ID, source version, chunk ID, and metadata required for targeted deletion.

Conceptual lineage table:

| Artifact | Identifier Key | Relationship to Document |
|---|---|---|
| Original file | object key | Source artifact |
| Parsed text | document ID + version | Extracted from file |
| Chunk | chunk ID | Child of document version |
| Embedding | vector record ID | Computed from chunk |
| Search index entry | index key | References chunk or document |
| Retrieval cache | cache key/tag | May hold chunk IDs or content |
| Answer cache | cache key/tag | Answer may depend on document |
| Summary | summary ID + source refs | May contain summarized document info |

Without lineage, the system may have to scan and content-match to find copies, which is both expensive and error-prone. Create and maintain mappings right in the ingestion pipeline.

## 4. Inventorying All Locations That May Hold Data

Every RAG application has a different architecture. Before implementing deletion, inventory every component that stores or caches data.

Common categories:

- Object storage or file repositories.
- Document databases holding metadata and ingestion state.
- Parsed text stores or chunk stores.
- Vector stores holding embeddings and metadata.
- Search engines or full-text indexes.
- Retrieval, reranker, and query result caches.
- Semantic/answer caches.
- Chat memory, conversation summaries, and session state.
- Queues or dead-letter queues holding document payloads.
- Logs, traces, analytics, and data warehouses.
- Replicas, snapshots, and backups.
- Parser staging or temporary file directories.

Not every system retains all of these. Your inventory must reflect your actual deployed architecture and data flows. Identify both places that store data and places capable of recreating data after deletion.

An inventory table should record owner, data type, identifier, deletion method, expected latency, verification mechanism, and retention limit. If a provider does not support deletion by ID, establish an adapter or controlled alternative procedure.

## 5. Revoking Permissions Before Physical Deletion

When a valid deletion or revocation request arrives, block access before executing distributed deletion steps. Never wait for the vector store, object storage, and caches to all finish before stopping document serving.

A workflow can start by updating the document state:

~~~text
ACTIVE
  |
  v
REVOKED / DELETION_PENDING
  |
  +----> Block retrieval and cache hits
  |
  +----> Cancel or block in-flight ingestion
  |
  +----> Delete copies and derived data
  |
  v
DELETION_VERIFIED
~~~

The **REVOKED** or **DELETION_PENDING** state must be checked on every access path, including when data comes from cache. You can store a tombstone (an invalidation marker record) containing document ID, version, effective timestamp, and processing status. Tombstones contain no document content; they signal components that the data must not be served and must be deleted.

Tombstones must persist long enough to prevent stale copies or late-arriving jobs from recreating the data. Delete tombstones only once you are certain no related queues, replicas, backup restores, or ingestion pipelines can resurrect old data.

## 6. State-Based Deletion Workflows and Idempotency

A deletion command may be sent multiple times due to retries, timeouts, or operator re-runs. Therefore, every step must be idempotent: re-running with the same identifier must not corrupt state or recreate data.

States can be designed as follows:

| State | Meaning |
|---|---|
| ACTIVE | Document is currently permitted per ACL |
| REVOCATION_PENDING | Revocation request recorded |
| REVOKED | New requests cannot access the document |
| DELETION_PENDING | Access locked; deleting copies |
| DELETION_PARTIAL | Some stores deleted; remaining steps incomplete |
| DELETION_VERIFIED | In-scope targets verified deleted |
| DELETION_FAILED | Error requiring retry or intervention |
| LEGAL_HOLD | Valid retention hold active; must follow policy |

**LEGAL_HOLD** is a policy state that must be evaluated prior to deletion. The system must never silently bypass a valid preservation hold. Whether deletion is permitted depends on regulations and organizational policy; the application must route conflicts to an authorized decision-maker.

Each deletion request should carry a unique operation ID. Each step records status, attempt count, last error, and timestamp. On retry, workers re-execute only incomplete steps or invoke idempotent deletes on the same ID set.

## 7. Designing Multi-Store Deletion Workflows

Because disparate data stores do not share a single distributed transaction, deletion is usually an eventually consistent workflow. The application must block access immediately, then dispatch deletion tasks to each target and track until completion.

General workflow:

~~~text
Delete request
     |
     v
Authenticate + authorize request
     |
     v
Check legal hold / policy
     |
     v
Mark document version REVOKED
     |
     v
Publish deletion event / outbox
     |
     +------> Invalidate retrieval cache
     |
     +------> Invalidate answer cache
     |
     +------> Delete vector records
     |
     +------> Delete parsed text / chunks
     |
     +------> Delete source object
     |
     +------> Update search indexes
     |
     +------> Remove derived summaries where required
     |
     v
Verify all destinations
     |
     +----> Retry / manual review if incomplete
     |
     v
DELETION_VERIFIED
~~~

Independent steps can run in parallel. However, the access lock step must complete before progressive deletion begins. Some targets may require ordered deletion—for example, retrieving the list of chunk IDs before deleting metadata containing the mapping.

Never report "completely deleted" right after accepting the request. The API can return an operation ID and status **DELETION_PENDING**; the system transitions to **DELETION_VERIFIED** once all required targets confirm.

## 8. Using Transactional Outbox to Prevent Lost Deletion Events

A common bug is updating the database to `REVOKED` and then publishing a separate message. If the application crashes between the two actions, the document is locked yet no event exists to delete remaining data. Conversely, publishing an event before the metadata transaction commits can cause workers to process a state that does not yet exist.

A transactional outbox writes the state change and the event inside the same database transaction:

~~~text
Database transaction
  |
  +--> Update document status = REVOKED
  |
  +--> Insert deletion event into outbox
  |
  v
Commit
  |
  v
Outbox publisher
  |
  v
Message broker
  |
  v
Deletion workers
~~~

Workers may receive events more than once. Therefore, events should include operation ID, document ID, version, tenant, and target list. Never put document content or secrets inside events if workers only need identifiers to delete.

Outbox publishers may re-send when broker acknowledgment is uncertain. Consumers must be idempotent and persist processing state. Provide a dead-letter queue or alerting for persistently failing events.

## 9. Deleting Documents and Vectors in Spring AI

In Spring AI, data is represented by **Document** and stored via the **VectorStore** abstraction. Many `VectorStore` implementations support deleting by a list of IDs, though actual capabilities and deletion semantics depend on the provider.

Conceptual operation:

~~~java
vectorStore.delete(List.of(
    "chunk-101",
    "chunk-102",
    "chunk-103"
));
~~~

These IDs must be the IDs of the stored vector records—never assume the source document ID equals the vector ID. When a document is split into multiple chunks, maintain a mapping from document version to all chunk/vector IDs.

An application service can define:

~~~java
public interface VectorRecordDeletion {
    void deleteByDocumentVersion(
        String tenantId,
        String documentId,
        String version
    );
}
~~~

The adapter implementing this interface fetches the ID list from the lineage store, calls the vector store's appropriate delete API, and records the result. Check the provider's contract for synchronous vs. asynchronous deletion, consistency, replicas, and how to confirm records are gone.

Never delete by text content or embedding similarity. Two documents may have nearly identical text yet belong to different owners and permissions. Deletion must rely on stable identifiers and exact tenant scope.

## 10. Deleting Chunks, Parsed Text, and Metadata

The vector store may not be the only place storing chunk content. Some applications store chunks separately to assemble context, generate citations, or support debugging.

When deleting a document, handle:

- Parsed text and normalized versions.
- Chunk text.
- Chunk metadata.
- Document-to-chunk mappings.
- OCR output or extracted tables.
- Temporary files and staging artifacts.
- Parser or extraction caches.
- Intermediate summaries if they contain source content.

Metadata can also be sensitive: document titles, owners, project codes, paths, classification labels, or user names. If policy requires deleting metadata, do not retain these fields merely because they are not body text.

Some minimal metadata may need to be kept to prove the deletion workflow ran, but audit records should use operation ID, target type, status, and timestamp—avoid retaining verbatim deleted content.

## 11. Invalidating the Retrieval Cache

The retrieval cache may store chunk ID lists, `Document` objects, or full retrieved text. If a document is revoked while the cache remains uninvalidated, the application can keep returning stale content even after the vector store deletes it.

You can tag caches by document ID and version:

~~~text
retrieval:{tenant}:{queryHash}
  -> [chunk-101, chunk-205, chunk-309]

tag:
document:doc-77:version-4
~~~

When deleting a document version, the system locates cache entries with the matching tag and invalidates them. If the cache engine lacks tag support, use a secondary index mapping document IDs to cache keys, or use namespace/version epochs so old entries are no longer read.

Caches storing retrieval results should retain per-item provenance. If you cache only a plain text list without document IDs, precise invalidation becomes very difficult. When all affected cache keys cannot be located, the safe choice is incrementing a cache generation/epoch or clearing a broader namespace within the tenant scope.

## 12. Invalidating Semantic and Answer Caches

A semantic cache can return the answer to a closely related question without running retrieval. This poses a major risk when the prior answer was generated from a document that has just been deleted or had permissions revoked.

Cache entries should retain provenance metadata:

- Tenant and principal scope.
- Document IDs/versions that contributed to the answer.
- ACL/policy version at creation time.
- Model and prompt version.
- Cache creation time and TTL.
- Data tier permitted for caching.

When a document is deleted, invalidate every answer cache entry with a source reference to that document version. When ACLs change, invalidate caches within the affected principal or policy scope.

If a semantic cache lacks provenance, the system cannot tell which answers are affected. In that case, use short TTLs combined with namespace epochs or invalidate the entire cache within any scope that could contain related data. Never rely solely on question similarity to guess which cache entries need deletion.

## 13. Revocation and Per-Principal Caches

Permission revocation differs in scope from document deletion. A document may remain accessible to group A while no longer being permitted for user B.

Cache keys must not consist solely of a query hash. Include the security scope in the key or re-verify ACLs before serving a cache hit.

Conceptual key:

~~~text
{tenantId}:{principalScope}:{policyVersion}:{queryHash}
~~~

If permissions depend on groups, roles, or entitlements, `principalScope` must reflect that policy. Never accept arbitrary permission lists from requests into keys; the application must compute scope from the authenticated security context.

When a user is removed from a group:

1. Update membership/entitlements.
2. Increment the policy version or relevant revoke epoch.
3. Old cache keys stop matching.
4. Evict cache entries that might hold revoked content.
5. New requests re-check server-side ACLs before returning data.

Versioned cache keys immediately block access to stale entries even before physical eviction finishes. However, they do not replace purging cached data according to retention policies.

## 14. Preventing Ingestion from Recreating Deleted Data

A common race condition occurs when deletion and ingestion run concurrently:

~~~text
T0: Ingestion begins reading file version 4
T1: Admin requests deletion of document version 4
T2: System marks version 4 REVOKED
T3: Deletion worker deletes existing vector IDs
T4: Old ingestion finishes embedding and writes new vectors
T5: Document version 4 reappears in the index
~~~

To prevent this:

- Every ingestion job carries the document version and a generation token.
- Before writing chunks/vectors, the worker verifies the version is still `ACTIVE`.
- Deletion events cancel or invalidate related ingestion jobs.
- On writes, use compare-and-set conditions or state checks inside appropriate transactions.
- Tombstones must be checked before every upsert operation.
- Late-arriving jobs must never resurrect a revoked version.

A new version re-ingested after deletion must be a newly authorized ingestion operation with a new source revision and operation ID. Never treat retries of an old job as a valid re-ingestion request.

## 15. Handling In-Flight Requests and Previously Fetched Context

Permission revocation can happen while a RAG request is mid-flight. The request may have already loaded `Document`s into memory before generation, or already sent context to the model.

Define clear semantics for in-flight requests:

- If policy requires permissions to be valid at use time, re-check before generation and before returning the response.
- If permissions are revoked mid-flight, cancel the request if possible or discard the result without displaying it.
- Never write responses to cache after a document has been revoked.
- Re-verify citations before rendering.
- Log the policy-aborted request without logging sensitive content.

Not every provider supports canceling an already dispatched model call. Even when external processing cannot be halted, the application can still block the output from reaching the client or cache once revocation is detected. For sensitive data, carry a policy epoch inside the request and compare against the live epoch before committing the response.

## 16. Deleting Conversation Memory and Summaries Containing Source Data

Conversational RAG may store answers, summaries, or excerpts generated from documents. When deleting a source document, evaluate conversational data containing information derived from that document.

Not every conversation must be wiped completely. You can track provenance at the claim or memory-item level:

- Memory item ID.
- Conversation ID and owner.
- Source document ID/version.
- Content kind: user-provided, assistant-generated, or source-derived.
- Retention policy.
- ACL scope.

If a summary contains content from a deleted document, the application may need to regenerate the summary from remaining valid sources or delete the affected memory items. If you cannot tell which parts of a summary came from which document, evaluate broader deletion per policy rather than assuming the summary is no longer sensitive.

Chat memory should not become a long-term archive of copied document content. Storing references and minimal conversational state simplifies deletion and access control.

## 17. Logs, Traces, Analytics, and Operational Copies

Document content can appear outside primary RAG stores:

- Request logs containing prompts/context.
- Traces recording model inputs and outputs.
- Error reports capturing payloads.
- Analytics events storing questions and answers.
- Data warehouses receiving copies for analysis.
- Queues or dead-letter messages containing `Document`s.
- Debug files or exports created by operations.

Not every logging system supports deleting individual events. Classify data and set retention upfront. Avoid logging full contents when only document ID, chunk ID, request ID, and status are needed.

If a copy resides in an immutable-retention system, apply appropriate controls such as access restriction, encryption, marking as unusable, and awaiting retention expiration per approved policy. Never claim all copies are deleted if undeletable copies remain.

## 18. Backups, Snapshots, and Data Restore

Backups are taken periodically and may contain documents deleted after the snapshot timestamp. Deleting in the primary environment does not immediately erase every backup.

A policy must specify:

- Backup retention period.
- Whether backups have separate encryption and access controls.
- Whether selective deletion is supported.
- How tombstones and the deletion ledger are re-applied on restore.
- Schedules for expiring replicas or snapshots.
- When full retention expiration of copies can be confirmed.

A key principle is that the deletion ledger or tombstones must reside outside the restored backup, or be replayed after restore. Restoring an old snapshot without re-applying post-snapshot deletion requests can resurrect deleted documents.

Restore procedures should run reconciliation before opening traffic: load the deletion ledger, invalidate revoked versions, purge derived data, and only then allow retrieval to serve users.

## 19. Designing Deletion Services in a Spring Application

Separate the intake API, orchestration service, and per-store adapters. Do not let a controller invoke every provider directly in one long chain.

Illustrative application contracts:

~~~java
public record DocumentDeletionCommand(
    String operationId,
    String tenantId,
    String documentId,
    String version,
    String requestedBy
) {}

public record DeletionTargetResult(
    String target,
    boolean completed,
    String errorCode
) {}

public interface DocumentDeletionService {
    DeletionOperation requestDeletion(
        DocumentDeletionCommand command
    );
}

public interface DeletionTarget {
    String name();

    DeletionTargetResult delete(
        DocumentDeletionCommand command
    );
}
~~~

These types and interfaces are application design examples, not standard Spring AI APIs. Implement dedicated targets for object storage, chunk repository, vector store, search index, and caches.

The orchestration service should:

1. Verify the requester is authorized to delete or revoke.
2. Check legal holds and policies.
3. Persist the revoke/tombstone state.
4. Emit the outbox event.
5. Return the operation ID with in-progress status.
6. Track each target.
7. Retry failed steps and escalate persistent failures for review.
8. Mark completed only after verification.

## 20. Adapter for Deleting Vectors by ID List

An adapter can use Spring AI's **VectorStore** abstraction to delete records by IDs resolved from the lineage store.

~~~java
@Component
public class SpringAiVectorDeletionTarget implements DeletionTarget {

    private final VectorStore vectorStore;
    private final DocumentLineageRepository lineageRepository;
    private final VectorRecordVerifier vectorRecordVerifier;

    @Override
    public String name() {
        return "vector-store";
    }

    @Override
    public DeletionTargetResult delete(
            DocumentDeletionCommand command) {

        List<String> vectorIds =
            lineageRepository.findVectorIds(
                command.tenantId(),
                command.documentId(),
                command.version()
            );

        if (!vectorIds.isEmpty()) {
            vectorStore.delete(vectorIds);
        }

        boolean absent = vectorRecordVerifier.areAbsent(vectorIds);
        return new DeletionTargetResult(
            name(),
            absent,
            absent ? null : "VECTOR_RECORDS_STILL_VISIBLE"
        );
    }
}
~~~

This example assumes the repository returns accurate IDs for the tenant and document version; **VectorRecordVerifier** is an application adapter confirming those IDs are no longer queryable after deletion. Production code must handle exceptions, retries, partial results, and provider acknowledgments. If a provider's delete API accepts only one ID at a time or has asynchronous semantics, adapt accordingly.

Never treat "the delete method did not throw an exception" as final proof that data disappeared from all replicas. Include a verification step matched to the backend's capabilities.

## 21. Verifying Deletion After Execution

An operation should be marked **DELETION_VERIFIED** only when every target in scope yields trustworthy confirmation.

Verification methods may include:

- Query by vector ID and confirm no records remain.
- Read the metadata repository and confirm deleted status.
- Verify the object key is no longer accessible.
- Query the search index by document ID/version.
- Confirm cache keys/tags were invalidated.
- Attempt retrieval as a previously authorized principal and confirm zero results.
- Verify deletion events were processed by consumers.
- Verify stale ingestion jobs cannot write revoked versions.

Never use a generic semantic query as sole proof a document was deleted. The retriever might omit the document due to ranking or filters even though records still exist.

Verification needs two layers: physical/store confirmation by ID and application-level access behavior verification. These two layers answer different questions.

## 22. Audit Trail Without Retaining Deleted Content

Organizations may need proof of who requested deletion, when, what scope was covered, and how each target completed. Audit trails should store minimal metadata:

- Operation ID.
- Document ID or protected identifier.
- Tenant or scope.
- Requester and approver per policy.
- Reason or request category as a controlled code.
- Intake, revocation, and completion timestamps.
- List of targets and their statuses.
- Retry counts and error codes.
- Verification outcome.
- Workflow or policy version.

Never retain document content, embeddings, or prompts merely to prove deletion occurred. If identifiers must be kept to prevent re-ingestion, protect the deletion ledger with strict ACLs and store only necessary fields. Content hashes can also be linkable data, so retain them only with clear purpose and policy.

## 23. Testing Deletion Workflows

Tests must cover states, individual targets, and post-revocation access behavior.

Test categories:

| Category | Cases to Verify |
|---|---|
| Authorization | Unauthorized users cannot request deletion |
| Legal hold | Deletion requests are blocked or routed to review under hold |
| Revocation | New requests are denied immediately after revocation |
| Vector deletion | All vector IDs for the exact document version are deleted |
| Source deletion | Files and parsed artifacts are handled properly |
| Cache invalidation | Retrieval and answer caches stop serving stale content |
| Idempotency | Re-submitting the same operation causes no errors or recreation |
| Partial failure | Failure in one target prevents workflow from marking complete |
| Retry | Only incomplete targets are retried |
| Race condition | Old ingestion cannot recreate deleted versions |
| In-flight request | Response is not rendered or cached after permission revocation |
| Restore | Tombstones are re-applied after backup restore |

An important integration test: ingest a document, confirm it is retrievable, request deletion, wait for workflow completion, and then query again as both the same principal and another principal. Check not only the vector store, but also caches, citations, and application access paths.

## 24. Testing Caching and Permission Revocation

Cache invalidation is often hard to test because stale data can sit across multiple namespaces.

Test scenario:

1. Principal A has read access to document D.
2. A runs a query, populating retrieval/answer caches.
3. Administrator revokes A's permissions.
4. Policy version or revoke epoch increments.
5. A sends the same query again.
6. Application does not return the stale cache entry.
7. Principal B, who retains permission, can still read D if the document was not deleted.
8. When D is deleted, B's cache is also invalidated.

Test cache hits before and after invalidation, stale cache keys, cache entries lacking provenance, and cache namespaces rebuilt after restart.

If immediate cache invalidation cannot be guaranteed, the cache read path must verify policy epoch or document status before returning content. TTL is only a fallback layer; never rely on long TTLs as the primary revocation mechanism.

## 25. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Deleting only the original file | Vectors and chunks remain | Use lineage to delete every artifact |
| Deleting only vectors | Caches or parsed text still hold data | Inventory all storage locations |
| Physical deletion before revocation | Users still read while workflow runs | Block access first |
| Cache key uses query only | Data can cross principals | Include security scope and policy version |
| Caches omit provenance | Cannot tell which entries to invalidate | Attach source ID/version to caches |
| No tombstones | Old ingestion recreates data | Block upserts for revoked versions |
| Marking complete when one target fails | False deletion state | Track partial states and verify every target |
| Non-idempotent retries | Repeated tasks corrupt state | Use operation IDs and per-step state |
| Treating logs as out of scope | Sensitive content lingers in traces | Set retention and redaction policies |
| Restore skips deletion replay | Deleted documents reappear | Reconcile deletion ledger before opening traffic |
| Deleting by content similarity | Affects unrelated documents | Delete by ID, version, and tenant |
| Ignoring in-flight requests | Stale responses returned post-revocation | Check policy epoch before rendering/caching |

## 26. Implementation Process

You can implement in the following order:

1. Inventory data stores, indexes, caches, memory, logs, and backups.
2. Standardize document IDs, versions, chunk IDs, and lineage.
3. Define deletion, permission revocation, and legal hold policies.
4. Design document states, tombstones, and deletion operations.
5. Block access immediately once a request is authenticated.
6. Use a transactional outbox or equivalent durable mechanism to emit events.
7. Build deletion target adapters for each store.
8. Invalidate retrieval, semantic, and answer caches by provenance.
9. Cancel old ingestion jobs and block upserts for revoked versions.
10. Handle conversation summaries, logs, and derived artifacts per policy.
11. Implement bounded retries and track partial failures.
12. Verify by ID at each target and re-test retrieval at the application level.
13. Mark **DELETION_VERIFIED** only with sufficient completion evidence.
14. Test backup restores and deletion ledger replay.
15. Monitor revocation latency, deletion completion time, and failed operations.

Prioritize blocking read paths immediately upon revocation. Then complete distributed deletion and verification. These are two distinct state milestones and must be surfaced accurately to operations.

## 27. Pre-Release Checklist

- Every `Document` has a stable ID and version.
- Lineage exists from original file to parsed text, chunks, vectors, and caches.
- All data stores and replicas are inventoried.
- Policies exist to authorize deletion, revocation, and legal holds.
- Revocation takes effect before physical deletion.
- Tombstones block retrieval and stale ingestion.
- Every deletion operation has an ID and is idempotent.
- Deletion events are persisted durably via outbox or equivalent.
- Vector IDs are resolved accurately by document version and tenant.
- Parsed text, chunks, metadata, and staging artifacts are handled.
- Retrieval and answer caches carry provenance for invalidation.
- Cache read paths check principal scope and policy version.
- Conversation memory, summaries, and logs are governed by retention policies.
- In-flight requests do not render or cache responses after revocation.
- Retries and partial failures are tracked separately.
- Backup restores replay the deletion ledger before opening traffic.
- ID-based verification and post-deletion retrieval tests exist.
- Audit trails do not retain deleted sensitive content.
- **DELETION_VERIFIED** is reported only once mandatory targets are verified.
- Metrics exist for revocation latency, deletion time, and failed operations.

Document deletion in RAG is a data lifecycle management process, not a single delete statement. A Spring AI application must coordinate document repositories, chunk stores, `VectorStore`, indexes, caches, and memory through consistent identifiers and lineage. When access is revoked immediately, tombstones prevent old data from being served or re-ingested, caches are invalidated by provenance, and every target is verified before reporting completion, the system can handle deletion requests reliably across multiple storage components.

## References

- [Spring AI — Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — Document API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html#_document)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
