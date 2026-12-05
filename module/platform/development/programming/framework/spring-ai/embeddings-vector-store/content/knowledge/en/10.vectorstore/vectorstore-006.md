# Deleting Documents by Identifier List

In a semantic search system, a source document is usually split into multiple chunks. Each chunk is stored as a separate **Document** in **VectorStore**, along with its vector and metadata. When a user deletes a document, the application must remove all corresponding `Document` records from the vector store so retracted content no longer appears in search results.

Spring AI provides deletion by identifier list via **VectorStore.delete(List<String>)**. The application supplies the IDs of the `Document` instances to delete; the adapter translates that request into a backend-appropriate operation. In chunked pipelines, the IDs passed are typically the individual chunk IDs, not the source document ID, unless the application stores only a single `Document` per document.

Therefore, to delete accurately and recover from failures, the application must maintain the mapping between a source document and the written chunk IDs. An ingestion manifest or document management database can supply this list of IDs. The deletion workflow should combine permission checks, ID retrieval, batching, calling `VectorStore`, inspecting results, and updating state upon completion.

## 1. Deleting by ID in VectorStore

**VectorStore** manages `Document` records that have been embedded and stored in the vector system. Each `Document` carries an ID that identifies the record. To delete one or more records, the application passes the corresponding ID list.

At the abstraction level, the API looks like:

~~~java
Optional<Boolean> result = vectorStore.delete(List.of("chunk-id-1", "chunk-id-2"));
~~~

In Spring AI versions with an **Optional<Boolean>** return signature, the value can indicate deletion status if the adapter supplies it. Applications should distinguish:

- **Optional containing true:** the adapter reports the operation succeeded per the implementation's contract.
- **Optional containing false:** the adapter reports the operation did not succeed.
- **Empty Optional:** no confirmation result at the abstraction level; inspect the adapter's contract or verify via a backend-specific mechanism.

Exact signatures and behavior must be checked against the Spring AI version and adapter in use. Do not treat an empty `Optional` as proof that all records were deleted.

### 1.1. Document ID vs. Source Document ID

The two types of IDs serve distinct roles:

| Identifier | Scope | Used For |
|---|---|---|
| sourceId | A document in the source system | Identifying the document to delete |
| chunkId / Document ID | A segment stored in VectorStore | Deleting the exact vector record |

For example, document `HANDBOOK-42` is split into 12 chunks. The vector store may hold 12 `Document` records with distinct IDs. Calling delete with the single source ID `HANDBOOK-42` will not automatically delete the 12 chunks unless that ID is the ID of the stored `Document` records.

The application must query the manifest by `sourceId` to retrieve the list of `chunkId` values, then pass those `chunkId` values to `VectorStore`.

### 1.2. Deleting Multiple IDs in One Call

When a document has many chunks, you can pass multiple IDs in the same list. This reduces backend round trips and facilitates batch deletion.

~~~java
List<String> chunkIds = List.of(
        "handbook-42-chunk-001",
        "handbook-42-chunk-002",
        "handbook-42-chunk-003"
);

Optional<Boolean> result = vectorStore.delete(chunkIds);
~~~

Do not assume every backend accepts arbitrarily large lists. Choose batch sizes based on the adapter, query parameter limits, request payload sizes, and database capacity.

## 2. Storing the Chunk ID List to Enable Document Deletion

`VectorStore` is generally optimized for vector retrieval. It is not necessarily the place to manage the full lifecycle of source documents. To delete all chunks belonging to a document, the application should store the `sourceId`-to-`chunkId` mapping in a manifest or business database.

A manifest may contain:

| Field | Meaning |
|---|---|
| tenantId | Customer or organization scope owning the data |
| sourceId | Original document ID |
| sourceVersion | Ingested document version |
| chunkId | ID of the Document written to VectorStore |
| chunkerVersion | Version of the chunking algorithm |
| embeddingProfile | Embedding model and configuration |
| status | Ingestion or deletion status |
| deletedAt | Deletion completion timestamp, if applicable |

When the pipeline writes `Document` records, persist the exact IDs sent to `VectorStore`. If IDs are generated deterministically, the manifest helps reconstruct and verify the ID list; if IDs are generated randomly, the manifest must persist each actual ID for use during deletion.

### 2.1. One-Source-to-Many-Documents Relationship

~~~mermaid
flowchart TD
    A["Source document: HANDBOOK-42"] --> B["Manifest"]
    B --> C["chunk-001"]
    B --> D["chunk-002"]
    B --> E["chunk-003"]
    C --> V[("VectorStore")]
    D --> V
    E --> V
    X["Document deletion request"] --> B
    B --> L["Chunk ID list"]
    L --> R["VectorStore.delete(ids)"]
    R --> V
~~~

The manifest is the source of truth for knowing which `Document` records were derived from a source document. Avoid guessing IDs by re-running chunking at deletion time, as the chunking algorithm may have changed since ingestion.

### 2.2. When No Manifest Exists

If the system has not persisted chunk ID lists, consider these options depending on backend capabilities:

- Use metadata containing `sourceId` and filter-based deletion if the adapter supports it.
- Query the backend for IDs matching the `sourceId` metadata, then delete by ID list.
- Build a backfill job to populate the manifest from existing data before rolling out deletion features.

Not all `VectorStore` adapters support the same filter forms or expression-based deletion. If the common API or adapter lacks a suitable operation, use backend-specific capabilities inside a controlled integration layer.

Do not download all vectors into the application solely to filter by `sourceId` if the backend can filter server-side. That wastes bandwidth, memory, and time, and may unnecessarily expose content.

## 3. Complete Document Deletion Workflow

Document deletion must address both data in the vector store and source management state. A typical workflow includes:

1. Authenticate the requester and verify they have permission to delete documents in the corresponding tenant or scope.
2. Look up the manifest by `tenantId` and `sourceId`.
3. Transition document status to `DELETING` to prevent other pipelines from continuing to ingest or update the same document.
4. Retrieve all recorded chunk IDs, deduplicate them, and validate the list.
5. Split the list into batches suitable for the adapter.
6. Call **VectorStore.delete(batchIds)** for each batch.
7. Handle results, perform bounded retries, and verify cases where the adapter provides no confirmation.
8. Only when all batches satisfy completion criteria, mark the manifest deleted and update document state.

~~~mermaid
flowchart TD
    A["Delete request for sourceId"] --> B["Authenticate and authorize"]
    B --> C["Read manifest"]
    C --> D["Mark DELETING"]
    D --> E["Fetch and deduplicate chunk IDs"]
    E --> F["Split list into batches"]
    F --> G["VectorStore.delete(batch)"]
    G --> H{"Confirmed success?"}
    H -->|Yes| I["Process next batch"]
    H -->|No or error| J["Retry / verify backend"]
    J --> K{"Deletion verified?"}
    K -->|Not yet| L["Keep DELETING status and log error"]
    K -->|Yes| I
    I --> M{"More batches?"}
    M -->|Yes| G
    M -->|No| N["Mark DELETED"]
~~~

The `DELETING` state informs ingestion workers that the document is being deleted. Without locking or concurrency control, a worker could re-insert chunks immediately after the delete completes.

## 4. Java Example: Deleting Documents via a Manifest

The example below illustrates a service fetching chunk IDs from a manifest, batching them, and calling `VectorStore`. The repository and verification step are represented by application interfaces because manifest storage and verification mechanisms depend on the specific system.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

record DocumentManifest(
        String tenantId,
        String sourceId,
        List<String> chunkIds
) {
}

interface DocumentManifestRepository {
    Optional<DocumentManifest> find(String tenantId, String sourceId);

    void markDeleting(String tenantId, String sourceId);

    void markDeleted(String tenantId, String sourceId, Instant deletedAt);

    void recordDeletionFailure(
            String tenantId,
            String sourceId,
            String message
    );
}

interface VectorDeletionVerifier {
    boolean areAbsent(List<String> ids);
}

@Service
public class DocumentDeletionService {

    private static final int BATCH_SIZE = 100;

    private final VectorStore vectorStore;
    private final DocumentManifestRepository manifestRepository;
    private final VectorDeletionVerifier deletionVerifier;

    public DocumentDeletionService(
            VectorStore vectorStore,
            DocumentManifestRepository manifestRepository,
            VectorDeletionVerifier deletionVerifier
    ) {
        this.vectorStore = vectorStore;
        this.manifestRepository = manifestRepository;
        this.deletionVerifier = deletionVerifier;
    }

    public void deleteDocument(String tenantId, String sourceId) {
        DocumentManifest manifest = manifestRepository
                .find(tenantId, sourceId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Document not found"));

        manifestRepository.markDeleting(tenantId, sourceId);

        List<String> ids = manifest.chunkIds().stream()
                .filter(id -> id != null && !id.isBlank())
                .distinct()
                .toList();

        try {
            for (int start = 0; start < ids.size(); start += BATCH_SIZE) {
                int end = Math.min(start + BATCH_SIZE, ids.size());
                List<String> batch = ids.subList(start, end);

                Optional<Boolean> result = vectorStore.delete(batch);

                if (result.isPresent() && !result.get()) {
                    throw new IllegalStateException(
                            "VectorStore reported deletion failure");
                }

                if (result.isEmpty()
                        && !deletionVerifier.areAbsent(batch)) {
                    throw new IllegalStateException(
                            "Deletion could not be confirmed for batch");
                }
            }

            manifestRepository.markDeleted(
                    tenantId,
                    sourceId,
                    Instant.now()
            );
        } catch (RuntimeException exception) {
            manifestRepository.recordDeletionFailure(
                    tenantId,
                    sourceId,
                    exception.getMessage()
            );
            throw exception;
        }
    }
}
~~~

Example assumptions:

- The manifest has stored the ID of every chunk actually written to the vector store.
- The repository filters on both `tenantId` and `sourceId`.
- **VectorDeletionVerifier** implements a backend-appropriate check, such as querying directly by ID or checking deletion state.
- `BATCH_SIZE` of 100 is illustrative and must be tuned for the adapter and production load.

The code demonstrates handling the `Optional` return value: if the adapter returns `false`, treat it as failure; if no confirmation is returned, invoke a verification step. In a given application, the verifier may be unnecessary if the adapter provides reliable, tested confirmation results.

Note on transactions: never assume a transaction on the manifest database can roll back a deletion against an external vector database. In this example, the `DELETING` status and error details must be durably persisted. Each manifest update can run in its own transaction, combined with an outbox or workflow to recover from failures.

## 5. Batch Deletion and Backend Limits

A document may be split into hundreds or thousands of chunks. Sending all IDs in one request can exceed parameter limits, payload size limits, or backend processing timeouts.

### 5.1. Choosing Batch Size

Batch size must balance:

- Maximum IDs supported by the adapter or backend.
- Request size and database parameter limits.
- Processing latency and timeouts.
- Concurrent load from ingestion, retrieval, and deletion jobs.
- Retry granularity when a batch fails.

Batches that are too small increase call volume and overhead. Batches that are too large create heavy requests, raise timeout risk, and make isolating failures harder.

Keep batch size configurable, and measure processing duration and failure rates on real data. Do not copy a fixed number blindly across backends.

### 5.2. Sanitizing the ID List Before Sending

Before calling delete:

- Remove null or blank IDs.
- Deduplicate IDs to eliminate redundant operations.
- Preserve stable ordering if needed for logging and reconciliation.
- Include only IDs belonging to the verified `sourceId` and authenticated tenant.
- Split the list according to adapter limits.

Never pass an ID list directly from a user request to the vector store without verifying ownership. A user could guess or submit IDs belonging to another tenant's documents.

### 5.3. Tracking Per-Batch Progress

For large documents, record:

| Field | Purpose |
|---|---|
| deletionJobId | Identifies the deletion job |
| sourceId | Document currently being deleted |
| totalIds | Total number of chunk IDs to delete |
| completedIds | Number of IDs successfully processed or confirmed absent |
| currentBatch | Batch currently being processed |
| retryCount | Number of retry attempts |
| lastError | Most recent error |
| updatedAt | Progress update timestamp |

This information lets jobs resume after timeouts or restarts without starting over from the beginning.

## 6. Idempotency, Retries, and Error Handling

A deletion operation may be invoked multiple times due to user resubmissions, message queue redeliveries, or worker restarts after failures. Design the workflow so re-runs do not corrupt state.

### 6.1. Repeated Deletions

Applications should treat deleting an already-absent ID as reaching the target state, provided the backend contract confirms that behavior. However, do not assume every adapter responds identically when deleting nonexistent IDs.

To support idempotency:

- Use stable `sourceId` and `deletionJobId` values for the deletion request.
- Persist the expected ID list and per-batch progress.
- Mark complete only when all IDs satisfy deletion or absence verification.
- On retry, resend unconfirmed batches or re-verify batches with unknown status.
- Do not remove the manifest before vector deletion completes.

### 6.2. Error Classification

| Error Type | Example | Handling |
|---|---|---|
| Transient error | Timeout, connection drop, rate limit | Retry with backoff and bounded attempts |
| Configuration error | Wrong collection name, missing database permissions | Stop extended auto-retries and alert operations |
| Invalid ID | Null ID, malformed format, or out-of-namespace | Log input error and skip sending batch |
| Unknown outcome | Request timed out after backend may have deleted | Verify state before deciding to retry |
| Partial failure | Some batches succeeded, another batch failed | Keep `DELETING` status and resume from incomplete batch |

### 6.3. Timeout Does Not Mean Operation Failure

If a client times out, the backend may have executed the deletion while the response never reached the application. Resending the operation is usually appropriate if delete-by-ID is idempotent on that adapter; still, verify the contract and check results after retrying.

Do not transition document status to `DELETED` merely because the request threw no exception. Nor should you mark permanent failure simply because the client missed a response. Distinguish succeeded, failed, and unknown states.

## 7. Updating the Manifest and Data Sources

Deleting vectors is one part of the document lifecycle. Depending on business requirements, the application may also need to delete or mark deleted:

- The ingestion manifest.
- Document copies in object storage.
- Records in the business database.
- Caches or other search indexes.
- Copies replicated to other collections or index generations.

Execution order depends on data retention policies. Deleting the source file before vector deletion finishes can cause the application to lose the information needed to find chunk IDs. Therefore, retain the manifest and identifier metadata until required steps finish.

### 7.1. Soft Delete vs. Hard Delete

**Soft delete** marks a document as no longer active while retaining metadata for auditing or recovery per policy. **Hard delete** removes vector records and related data from storage as supported by the backend.

A soft delete in the manifest does not automatically stop vectors from appearing in queries. If choosing soft delete, ensure retrieval always filters by status or access permissions server-side. If the requirement is immediate removal from search results, delete the vectors or enforce a reliable retrieval block while deletion is pending.

### 7.2. Deleting Across Multiple Indexes or Generations

A document may exist across multiple vector stores, collections, or generations when re-embedding is rolled out. Deletion requests must clarify scope:

- Only the index currently serving queries.
- Both old and new indexes during a transition window.
- Replicas serving other environments or tenants per policy.

The manifest should track embedding profiles and generations so all records needing deletion can be located. Deleting a chunk ID from one collection does not mean data has vanished from every copy.

## 8. Security When Deleting by ID

IDs are generally not secrets and must not be treated as an authorization mechanism. Deletion APIs must authenticate the caller and verify permissions on the source document before fetching chunk IDs.

Key principles:

- Look up manifests by both `tenantId` and `sourceId`.
- Derive chunk ID lists from server-side records, never trusting arbitrary client-supplied lists.
- Audit who requested the deletion, when, and why per audit policy.
- Omit full document contents or vectors from deletion logs unless necessary.
- Restrict database/service account permissions to only the required collections or tables.
- Test scenarios where a user from tenant A submits a `sourceId` or `chunkId` belonging to tenant B.

If metadata filters are used for deletion, build filter expressions from verified data. Never concatenate filter strings directly from user input.

## 9. Verifying Deletion Results

A successful client-level delete call does not always prove every copy has disappeared from the system. Depending on the backend, indexes may update asynchronously or involve replicas and caches.

Verification methods may include:

- Inspecting the return status from the adapter if available.
- Querying by ID after deletion to confirm records are gone.
- Checking record counts or status in the backend with appropriate admin tools.
- Running a filtered search on `sourceId` to confirm content is no longer returned.
- Checking other collections/index generations if multiple stores are used.

Not every `VectorStore` exposes a direct read-by-ID API. In such cases, use an adapter or backend tool to verify in a supported manner. Do not treat a similarity search failing to return a chunk as absolute proof if the verification query is not guaranteed to target that specific ID.

Record states explicitly:

| Status | Meaning |
|---|---|
| REQUESTED | Request accepted |
| DELETING | Processing IDs |
| PARTIALLY_DELETED | Part of the batches completed |
| DELETE_UNCONFIRMED | Request sent but not yet verified |
| DELETED | All IDs met completion criteria per policy |
| DELETE_FAILED | An error occurred requiring intervention or retry |

These status names are illustrative for application workflows, not mandatory Spring AI enums.

## 10. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Deleted `sourceId` but chunks remain | Passed source document ID instead of Document IDs | Look up manifest and delete all chunk IDs |
| Only part of the document disappeared | Only first batch ran or a later batch failed | Track progress and resume from incomplete batches |
| Deleted successfully but document reappeared | Ingestion worker still running or replayed old events | Use `DELETING`/`DELETED` states and sync locks |
| Request timed out with unknown outcome | Backend processed it while client lost response | Verify state before retrying or completing |
| Deleted another tenant's data | Manifest lookup omitted tenant filter or trusted client IDs | Build ID list server-side after authorization |
| Cannot verify result | Adapter returns no status or lacks inspection API | Use a backend-appropriate verifier |
| Manifest lost before vectors deleted | Management metadata deleted too early | Retain manifest until completion or keep recovery copy |
| Content still surfaces from old index | Deleted only from active collection | Track generations and delete all copies within policy scope |

## 11. Implementation Checklist

- Distinguish `sourceId` from `Document`/chunk IDs clearly.
- Maintain a manifest mapping source documents to all written chunk IDs.
- Look up manifests by tenant and source after verifying permissions.
- Deduplicate and validate the ID list before sending.
- Size batches per adapter/backend limits.
- Read and handle **VectorStore.delete(...)** results per the Spring AI version in use.
- Distinguish succeeded, failed, and unconfirmed outcomes.
- Retry with backoff and persist progress to recover from failures.
- Block ingestion from rewriting a document while deletion is in progress.
- Mark `DELETED` only after all IDs meet completion criteria.
- Check related collections/index generations and replicas.
- Log audit events without exposing sensitive content.

## 12. Conclusion

Spring AI provides **VectorStore.delete(List<String>)** to delete `Document` records by an ID list. In chunked systems, applications must fetch the exact chunk IDs from a manifest tied to the source document. Source IDs and `Document` IDs have different scopes; passing the wrong ID type can leave target vectors undeleted.

A reliable deletion workflow requires authenticating and authorizing callers, looking up the manifest, locking or marking the document as deleting, processing IDs in batches, verifying outcomes, performing bounded retries, and updating final state only after confirmation. It must also account for multiple indexes, replicas, concurrent ingestion, and data retention policies.

When `sourceId`-to-chunk-ID mappings and deletion state are fully managed, a Spring AI application can remove obsolete content from its vector store, minimize stale results, and maintain a controllable data lifecycle.
