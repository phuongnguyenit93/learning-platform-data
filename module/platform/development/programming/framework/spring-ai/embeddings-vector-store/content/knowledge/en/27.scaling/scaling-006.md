# Switching Vector Stores with Contract Testing and a Data Migration Plan

As a Spring AI system grows, operations teams may need to migrate the vector store to a different backend to meet requirements for scale, cost, latency, metadata filtering capabilities, availability, or deployment constraints. Simply swapping a `VectorStore` bean in configuration is rarely enough. Two backends can differ in how they handle IDs, upserts, deletions, filters, metrics, scores, consistency, batch limits, and error behavior.

Contract testing defines the mandatory behaviors of the vector store and runs the same test suite against both the source and target backends. A data migration plan ensures every valid document/chunk is copied to the target, concurrent changes occurring during migration stay synchronized, and you can roll back if cutover fails.

This article focuses on switching the vector store backend while keeping embedding generation unchanged. If you are also changing the embedding model, dimensions, or preprocessing, that constitutes a separate embedding-generation migration and both plans must be coordinated.

## 1. Distinguishing vector store changes from embedding model changes

A retrieval pipeline has at least three layers:

1. **Embedding contract:** model, revision, dimensions, preprocessing, normalization, and metric.
2. **Storage contract:** how vectors are written, identified, stored with metadata, filtered, deleted, and queried.
3. **Application contract:** behavior visible to the business, such as `topK`, tenant isolation, result ordering, and latency.

When changing only the vector store, the goal is usually to preserve the embedding contract and swap the storage backend. If both backends support the same dimensions, metric, and vector format, existing vectors can be migrated without calling the embedding model again. This saves cost and time.

However, direct vector copying is not always possible:

- The target backend does not support current dimensions or has different dimension limits.
- The target backend only supports certain metrics/index types.
- The metadata schema cannot represent existing data types or structures.
- IDs, namespaces, collections, or partition keys need remapping.
- Different vector encodings or normalization require transformation.
- Security or retention policies require data sanitization before writing to the target.

If you need to invoke a new model, change dimensions, or alter chunking or preprocessing, create a new embedding generation. Never mix both kinds of changes into a single cutover without dedicated manifests and validation.

## 2. Why is contract testing needed?

`VectorStore` in Spring AI provides a common abstraction for adding documents and performing similarity searches. The abstraction reduces coupling to each provider's API, yet it cannot make every backend exhibit identical semantics.

For example, for the exact same operation:

- Backend A may upsert when an ID already exists.
- Backend B may insert a duplicate record or reject duplicate IDs.
- Backend C may delete asynchronously and continue returning stale results for a period.
- One backend may apply filters before ANN search; another may filter after fetching candidates.
- Two backends may return scores using different conventions even when both use cosine distance.

If you only verify that the application starts and a single query returns results, these differences easily slip through. Contract tests turn expectations into repeatable verification.

### 2.1. Contract categories

| Contract | What to specify |
|---|---|
| Write | Add, upsert, duplicate IDs, batch size, metadata |
| Read | topK, filters, similarity threshold, ordering, and scores |
| Delete | Delete by ID, document, tenant; time to visibility |
| Identity | Stable IDs, namespaces/collections, and mappings |
| Vector | Dimensions, metric, normalization, and precision |
| Filter | Metadata types, operators, null, nested fields, and ACLs |
| Consistency | Read-after-write, eventual consistency, visibility delay |
| Failure | Timeouts, rate limits, retries, partial batches, and non-retryable errors |
| Scale | Throughput, concurrency, payload limits, index builds |
| Security | Tenant isolation, authentication, authorization, and encryption |

Contracts should describe the behavior required by the application, not just list provider APIs. For example, "deleting a document must prevent subsequent queries from that tenant from returning deleted chunks after the maximum visibility window" is a testable requirement; "backend supports delete API" is not enough.

## 3. Defining a canonical contract for the application

Before choosing a target backend, write down a provider-neutral contract. This is the baseline that both the source adapter and target adapter must satisfy.

### 3.1. Write contract

Define:

- Each chunk has a stable ID across retries and re-ingestion.
- Whether `add` with an existing ID behaves as upsert, no-op, or error.
- When content changes, by what rules old vectors and metadata are replaced.
- Maximum number of documents/vectors a single batch can hold.
- Whether batches are atomic or can partially succeed.
- Whether one failing item fails the entire batch.
- Whether metadata is merged or fully replaced on upsert.

Never assume `VectorStore.add()` carries identical upsert semantics across all adapters. If business logic requires upsert, test the specific adapter's behavior or build a write layer that guarantees idempotency.

### 3.2. Search contract

Define:

- Which model embeds query text.
- Which metric and normalization are used.
- Whether `topK` is an upper bound or a guaranteed result count.
- Whether `similarityThreshold` shares identical semantics across adapters.
- Whether filters execute inside the database/vector engine or in the application.
- Whether results are sorted by similarity.
- How ties at boundary `K` are handled.
- What is returned when the corpus is smaller than `K` or nothing matches.

Do not compare raw scores directly between two providers without verifying conventions. One backend may return similarity while another returns distance or rescales scores to its own range. For migration evaluation, prioritize comparing IDs/ranks and relevance labels; if raw scores matter to the application, calibrate and test them separately.

### 3.3. Filter and metadata contract

List allowed metadata keys and data types:

| Key | Type | Meaning |
|---|---|---|
| tenantId | string | Tenant scope |
| documentType | string | Document type |
| status | string | Effective status |
| createdAt | normalized timestamp/string | Creation timestamp |
| sourceId | string | Internal source ID |
| classification | string | Classification label |

For each key, specify:

- Whether it is mandatory.
- Whether it is nullable.
- Whether it may be used in filters.
- Whether a metadata index is required.
- Whether a separate partition/namespace is required.
- How values are normalized for timezone, casing, and format.

Spring AI filter expressions may be translated by adapters into native DSLs. Never assume all operators or nested fields are supported equally. Build a filter contract suite covering equality, conjunction, disjunction, ranges, and missing metadata matching what your application actually uses.

### 3.4. Deletion and retention contract

Specify deletion by:

- Chunk ID.
- Document ID.
- Tenant or namespace.
- Tombstone status.
- Privacy/deletion requirements.

Know whether deletes are synchronous or eventual. If the backend takes time to purge from the index, define a visibility SLA and verify with post-delete queries. When deleting a document, handle all chunks, caches, replicas, and active generations retained during the migration window.

## 4. Building an inventory before migrating

Never start copying data without knowing what is in the corpus and how it is structured.

### 4.1. Data inventory

Gather:

- Number of collections/indexes/namespaces.
- Total documents and chunks.
- Vector counts, dimensions, and metrics.
- Tenant counts and vector distribution per tenant.
- Metadata sizes and active keys.
- Null/invalid vector counts if allowed by the backend.
- Rate of documents missing mandatory metadata.
- Deleted or tombstoned document counts.
- Update and deletion frequency.
- Index sizes, storage footprint, and growth rate.

Reconcile counts across layers: document sources, chunk tables, the vector store, and queryable records. Comparing row counts alone can miss cases where one document spans multiple chunks or a backend stores multiple records per logical ID.

### 4.2. Inventory of behaviors used by the application

Document live flows:

- Batch ingestion and single-item updates.
- Similarity search by query text.
- Search with metadata filters.
- Tenant/ACL-scoped search.
- Delete/re-ingest flows.
- Re-index jobs and retries.
- Debug/admin or export flows.

Do not rely solely on which APIs the code calls directly. Record the filter expressions, `topK`, thresholds, metadata keys, and assumptions services depend on.

### 4.3. Creating a migration manifest

A manifest records mappings and state:

| Field | Example |
|---|---|
| migration_id | vectorstore-move-2026-11 |
| source_backend | pgvector-v1 |
| target_backend | vector-db-b |
| embedding_generation | embed-v3 |
| dimensions | 1536 |
| metric | cosine |
| collection_mapping | knowledge → knowledge-v2 |
| metadata_mapping_version | metadata-v2 |
| snapshot_watermark | source-log-position |
| status | BACKFILLING |
| started_at | timestamp |

Never store API keys, passwords, or connection strings containing credentials in the manifest. Manage secrets via a secret manager and reference them using safe configuration names.

## 5. Evaluating compatibility between source and target

Before writing a migration worker, build a mapping table:

| Component | Source | Target | Action required |
|---|---|---|---|
| Dimension | 1536 | 1536 | Keep identical, check limits |
| Metric | Cosine | Cosine | Verify operator/score semantics |
| Logical ID | UUID | String ID | Reversible conversion |
| Namespace | Schema/table | Collection | Tenant/corpus mapping |
| Metadata | JSONB | Typed fields | Normalize types and nulls |
| Filter | SQL expression | Provider DSL | Contract test each operator |
| Delete | SQL delete | API delete | Measure visibility delay |
| Consistency | Transactional | Eventual | Retry/reconciliation |
| Batch | JDBC batch | API batch limit | Chunk batches within limits |

### 5.1. Dimensions and metrics

The target must support current dimensions. If the target backend has a lower limit, you cannot arbitrarily truncate vectors and call it a storage migration. Truncating dimensions alters the embedding representation and requires model-contract evaluation or re-embedding.

Metrics must retain identical semantics. For instance, cosine distance, L2 distance, and inner product yield different neighbor rankings in many cases. Index/operator class configuration on the target must match the intended metric.

### 5.2. Metadata mapping

Common differences include:

- Source JSONB to typed fields on target.
- Timezone-aware timestamps on source to strings or epochs.
- Source numbers converted to strings if target lacks numeric types.
- Flattened nested metadata.
- Different semantics for null, missing, and empty string values.
- Reserved keys or keys disallowed from filtering.

Create a versioned mapping and test round-trips on representative sample data. Do not silently cast all metadata to strings if the application needs numeric or temporal comparisons.

### 5.3. IDs and namespaces

Logical document/chunk IDs should stay stable. If the target requires a different ID format:

- Maintain a source ID → target ID mapping.
- Keep the mapping durable with a unique constraint.
- Ensure retries do not create duplicates.
- Define how to delete exact records on the target.
- Avoid embedding tenant/email/secrets inside IDs unnecessarily.

Namespaces/collections must accurately reflect data boundaries. If the source uses schemas or tenant columns while the target uses collections, test thoroughly to confirm queries cannot cross tenant boundaries.

## 6. Designing shared contract tests

One contract test suite should run against both the source adapter and target adapter. Each backend supplies its own fixture while behavioral assertions remain identical.

### 6.1. Creating deterministic test data

Use a synthetic set of documents with clearly distinguishable content and metadata:

| ID | Content | tenantId | documentType |
|---|---|---|---|
| doc-a-1 | PostgreSQL operations guide | tenant-a | runbook |
| doc-a-2 | How to troubleshoot connection pool errors | tenant-a | incident |
| doc-b-1 | Application deployment procedure | tenant-b | runbook |

Test data should:

- Contain no real PII or secrets.
- Have fixed IDs for verifying delete/upsert.
- Include metadata sufficient for filter testing.
- Have clearly distinct text for verifying retrieval.
- Be freshly created per test or isolated in its own namespace.

### 6.2. Mandatory tests

| Test | Behavior to verify |
|---|---|
| Add and search | Newly added Document can be retrieved |
| TopK | Result count never exceeds K and ordering is appropriate |
| Metadata filter | Query returns only Documents matching filter |
| Tenant isolation | Query for tenant A never returns tenant B Documents |
| Delete | Deleted Documents stop appearing after visibility SLA |
| Upsert | Same logical ID creates no unintended duplicates |
| Metadata update | New values replace/merge per contract |
| Empty corpus | Search reliably returns empty results |
| Small corpus | K larger than record count still works cleanly |
| Batch | Large batches split within backend limits |
| Retry | Retries create no duplicate records |
| Dimension validation | Wrong-dimension vectors are rejected before write |

### 6.3. Example contract test suite with Spring AI

The following code illustrates reusing the same test suite across multiple `VectorStore` beans. Fixtures and filter expressions should be adapted to your adapters and pinned Spring AI version.

~~~java
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

import static org.assertj.core.api.Assertions.assertThat;

abstract class VectorStoreContractTest {

    protected abstract VectorStore vectorStore();

    protected abstract String tenantAFilter();

    protected abstract void awaitSearchVisibility();

    protected abstract void awaitDeleteVisibility();

    @Test
    void addedDocumentCanBeRetrieved() {
        String id = "contract-runbook-001";
        Document document = Document.builder()
                .id(id)
                .text("Runbook for PostgreSQL connection pool recovery")
                .metadata(Map.of(
                        "tenantId", "tenant-a",
                        "documentType", "runbook"))
                .build();

        vectorStore().add(List.of(document));
        awaitSearchVisibility();

        List<Document> results = vectorStore().similaritySearch(
                SearchRequest.builder()
                        .query("recover PostgreSQL connection pool")
                        .topK(5)
                        .filterExpression(tenantAFilter())
                        .build());

        assertThat(results)
                .extracting(Document::getId)
                .contains(id);
    }

    @Test
    void deleteRemovesDocumentFromSearch() {
        String id = "contract-delete-001";
        Document document = Document.builder()
                .id(id)
                .text("Temporary document for delete contract")
                .metadata(Map.of("tenantId", "tenant-a"))
                .build();

        vectorStore().add(List.of(document));
        awaitSearchVisibility();
        vectorStore().delete(List.of(id));
        awaitDeleteVisibility();

        List<Document> results = vectorStore().similaritySearch(
                SearchRequest.builder()
                        .query("temporary document delete contract")
                        .topK(10)
                        .filterExpression(tenantAFilter())
                        .build());

        assertThat(results)
                .extracting(Document::getId)
                .doesNotContain(id);
    }
}
~~~

Concrete test classes for source and target extend the contract suite, supplying their `VectorStore`, filter expressions, and visibility wait hooks. Avoid fixed `Thread.sleep()` if the backend provides polling or a consistency barrier. If the backend API is eventually consistent, polling must have a finite timeout and fail clearly.

Every test must clean up its data after execution, even when assertions fail. Use a dedicated test collection/namespace to avoid interfering with other data.

### 6.4. Contract tests for upsert

Upsert must be defined in business terms:

1. Write a document with a fixed ID and version A content.
2. Write again with the same ID and version B content.
3. Wait for the target to reach visibility.
4. Verify only one logical record exists.
5. Searching for content B must find the updated record.
6. Searching for content A must not return the old version if replacement is required by contract.

If the backend lacks atomic upsert, the adapter may need delete-then-add or a dedicated update API. Test race conditions when two workers update the same ID concurrently.

### 6.5. Contract tests for filters

Test at least:

- Equality on `tenantId`.
- Conjunction of `tenantId` and `documentType`.
- Ranges on timestamps/numbers if used by the application.
- Missing or null fields.
- Case sensitivity.
- Nested metadata if the schema uses nested objects.

Do not check result counts alone. Verify the ID of every returned result belongs to the allowed set. This is critical for tenant isolation.

## 7. Testing retrieval quality before migration

Contract tests verify basic semantics, yet they are not enough to prove equivalent search quality.

### 7.1. Standard query set

Prepare a representative query set:

- Common queries.
- Long and short queries.
- Vietnamese queries with and without diacritics.
- Queries containing technical terms, error codes, or product names.
- Queries with metadata/tenant filters.
- Zero-result queries.
- Queries requiring discrimination between closely related documents.

For each query, store approved evaluation query text, embedding generation, filters, tenant context, `K`, and relevant document IDs/qrels. Never put sensitive queries or real user data into test suites without approval and safeguards.

### 7.2. Comparison metrics

| Metric | Meaning |
|---|---|
| Recall@K | Fraction of relevant documents retrieved |
| Precision@K | Fraction of top K results that are relevant |
| MRR | Position of the first relevant result |
| nDCG@K | Ranking quality across graded relevance levels |
| ID overlap@K | ID overlap between source and target |
| Empty-result rate | Share of queries returning zero results |
| p50/p95/p99 | Retrieval latency |
| Filter correctness | Share of results satisfying filter conditions |

ID overlap helps spot discrepancies but is not an absolute measure of relevance. Two backends can return different IDs at rank K due to ties or ANN index structures while overall content quality remains equivalent. Therefore, combine qrels and relevance metrics.

### 7.3. Keep query embeddings identical when comparing storage

To isolate the backend's impact, generate each query embedding once with the same model and pass the same vector to both source and target if adapters allow it. If `VectorStore` generates embeddings from query text internally, configure both stores with the exact same `EmbeddingModel` and revision.

Never change the model simultaneously with the backend during baseline benchmarks. If both must change, run an experimental matrix to separate model effects from storage effects.

## 8. Data migration plan

A migration plan should follow well-defined phases:

~~~mermaid
flowchart TD
    A[Inventory and contract] --> B[Prepare target]
    B --> C[Smoke test target]
    C --> D[Snapshot source]
    D --> E[Bulk backfill]
    E --> F[Catch up new changes]
    F --> G[Validate data and retrieval]
    G --> H[Shadow read / canary]
    H --> I{Criteria met?}
    I -->|No| J[Keep source, handle errors]
    J --> E
    I -->|Yes| K[Cutover]
    K --> L[Rollback window]
    L --> M[Retire source]
~~~

### 8.1. Preparation phase

- Finalize contracts and compatibility matrix.
- Create collections/schemas/indexes on the target.
- Provision dedicated credentials with least privilege.
- Verify dimensions, metric, metadata, and filters.
- Run add/search/delete smoke tests.
- Measure batch limits, throughput, and consistency delays.
- Estimate storage, network, and backfill duration.

Do not launch large-scale backfills until smoke tests pass.

### 8.2. Source snapshot

Choose a stable snapshot or watermark to define the initial dataset. Each item should include logical ID, source ID, document/chunk ID, vector and dimensions, permitted stored content, normalized metadata, content hash, tenant/namespace, and source version or `updated_at`.

If the source backend lacks direct vector export, determine how to read vectors via API/SQL with bounded payloads. Avoid exporting raw text or sensitive metadata into unprotected temporary files.

### 8.3. Batch backfill

Backfill worker:

1. Read a batch via keyset cursor or snapshot.
2. Verify each item is still valid and not tombstoned.
3. Map ID, namespace, metadata, and vector.
4. Validate dimensions, data types, and finite values.
5. Upsert into target using an idempotency key.
6. Record a success checkpoint.
7. Retry transient errors with backoff.
8. Route data errors or non-retryable errors to a dead-letter queue.

Avoid offset pagination over a mutating source where skips or duplicates can occur. Never mark a batch complete before confirming the target acknowledged the data.

### 8.4. Checkpoints and idempotency

An idempotency key can be derived from:

\[
K = hash(migrationId, sourceId, logicalId, contentHash)
\]

Checkpoints should store `migration_id`, source cursor/watermark, item ID or batch ID, status, `attempt_count`, sanitized `error_code`, target acknowledgement/version, and `updated_at`.

If a worker times out after the target committed the write but before the checkpoint updated, retries must not create duplicates. That is why idempotent upserts or mapping tables with unique constraints are required.

## 9. Synchronizing changes during backfill

A snapshot reflects data at only one point in time. If ingestion stays active, the source continues receiving creates, updates, and deletes while backfill runs.

### 9.1. Dual-write

Every change is written to both source and target:

- Add/update: write new vectors to both.
- Delete: delete or write tombstones on both.
- Metadata update: synchronize metadata per contract.

Two backends rarely participate in a single distributed transaction. Source writes may succeed while target writes fail. Therefore, outbox/retry mechanisms or sync states are needed to detect and repair drift.

### 9.2. Outbox/CDC

Record change events in the same transaction as the data source:

| Event | Action on target |
|---|---|
| DOCUMENT_CREATED | Create chunks/vectors |
| DOCUMENT_UPDATED | Upsert new chunks/vectors, delete old chunks if structure changed |
| DOCUMENT_DELETED | Delete vectors and metadata |
| METADATA_CHANGED | Update metadata or re-upsert |
| ACCESS_REVOKED | Revoke results from target within SLA |

Consumers must handle duplicates, event ordering, replays, and tombstones. If an update arrives after a delete due to event reordering, use source versions or sequence numbers to prevent resurrecting deleted documents.

### 9.3. Reconciliation

After backfill and catch-up, run reconciliation:

- Compare source IDs and target IDs.
- Compare `content_hash`/metadata hashes.
- Identify items missing on the target.
- Identify extra or previously deleted items on the target.
- Verify dimensions and namespaces.
- Confirm watermarks have caught up.

Do not rely solely on total row counts. Two systems can have identical row counts while differing in IDs or metadata.

## 10. Example mapping and upsert to target

Suppose the target provides a vector write API taking logical ID, vector, metadata, and namespace. The migration adapter should separate mapping from backfill orchestration:

~~~java
public record VectorRecord(
        String logicalId,
        String namespace,
        float[] embedding,
        String content,
        Map<String, Object> metadata,
        String contentHash
) {}

public interface TargetVectorWriter {
    void upsert(List<VectorRecord> records);
}

public class VectorRecordMapper {

    public VectorRecord map(SourceVectorRecord source) {
        validate(source.embedding(), source.expectedDimensions());

        Map<String, Object> metadata = Map.of(
                "tenantId", source.tenantId(),
                "documentType", source.documentType(),
                "sourceId", source.sourceId(),
                "classification", source.classification()
        );

        return new VectorRecord(
                source.logicalId(),
                source.namespace(),
                source.embedding(),
                source.content(),
                metadata,
                source.contentHash()
        );
    }

    private void validate(float[] vector, int expectedDimensions) {
        if (vector == null || vector.length != expectedDimensions) {
            throw new IllegalArgumentException("Vector dimension mismatch");
        }
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Vector contains non-finite value");
            }
        }
    }
}
~~~

`SourceVectorRecord` and `TargetVectorWriter` are illustrative application-defined abstractions, not built-in Spring AI classes. The mapper must enforce a metadata allowlist, preserve tenant/namespace boundaries, and never forward secrets or unapproved raw fields.

If the target API enforces batch limits, split the list before calling `upsert`. If a batch partially succeeds, the writer should return per-item statuses or allow identifying the exact items to retry.

## 11. Shadow reads and source/target comparison

Before shifting traffic, send the same queries to both backends:

1. The primary query continues reading from source.
2. A safe mirror query runs against target.
3. Both use the same embedding generation, filters, `topK`, and comparable corpus snapshots.
4. Compare IDs, ranks, relevance, filter correctness, and latency.
5. Record only sanitized telemetry; never store raw queries or sensitive content.

Shadow reads should be rate-limited because they increase load and cost. While the target is not yet fully populated, shadow results cannot be used for final quality sign-off.

### 11.1. Evaluating result differences

When source and target return different results, categorize the root cause:

- Missing or stale data.
- Incorrect ID/metadata mapping.
- Different filter semantics.
- Different metric or normalization.
- Different ANN index structures and search parameters.
- Consistency delay.
- Different tie-breaking or ordering when scores are close.

Do not automatically treat every ID difference as a data bug. Use relevance labels and an exact baseline when distinguishing ANN behavior from backend semantics.

## 12. Phased cutover

Shift traffic only when agreed-upon criteria are measured and met:

- Both source and target contract tests pass.
- Backfill coverage meets the threshold.
- Reconciliation shows zero unexplained mismatches.
- Outbox/CDC backlog is zero or within acceptable bounds.
- Filter correctness and tenant isolation pass.
- Retrieval quality meets thresholds.
- p95/p99 latency and throughput meet SLOs.
- Delete visibility satisfies SLAs.
- Rollback plan and on-call operators are ready.

### 12.1. Canary

Shift a small group of tenants or small traffic percentage to the target:

1. Select a canary group with representative data.
2. Shift read traffic first while maintaining write synchronization.
3. Monitor errors, latency, empty-result rates, and relevance.
4. Expand in stages.
5. Halt rollout if thresholds breach.
6. Cut over completely only once the canary stabilizes.

If the target uses an active generation pointer, update the pointer consistently. Every request should stick to one chosen backend/generation end-to-end, avoiding reading source in an early step and target in a later step.

### 12.2. Read and write cutover

Choose the sequence:

- **Read cutover:** route queries to target while source remains primary for writes; keep replicating changes.
- **Write cutover:** switch ingestion to target once target has caught up.
- **Source freeze:** during a brief window, pause writes, drain the final watermark, verify, and switch both reads and writes.

Cutting over reads first lets you observe target quality while the old source remains available for comparison. Cutting over writes requires confirming no unintended consumers are still writing to source.

## 13. Rollback

Rollback must be designed prior to cutover. Trigger conditions:

- Contract tests or runtime errors appear after cutover.
- Broken filter/tenant isolation.
- Recall or relevance drops beyond thresholds.
- p95/p99 latency breaches SLOs.
- Deletes fail to meet SLAs.
- Target loses write or query availability.
- Cost or provider limits exceed budget.

Rollback steps:

1. Stop expanding canary or shifting additional traffic.
2. Point read routing back to source.
3. Restore write routing to source or keep dual-write active during remediation.
4. Verify source received all latest changes.
5. Replay outbox/CDC to catch up source if needed.
6. Verify filters and tenant contexts on source.
7. Retain target for investigation; do not immediately delete migration data.

If target received writes that were not synced back to source, rolling back could lose updates. Therefore, maintain dual-writes or replayable outbox streams until the rollback window closes.

Do not delete source immediately after cutover. Retire it only after the rollback window expires, zero active consumers are confirmed, and retention/deletion policies are satisfied.

## 14. Security and privacy during migration

Migration creates additional copies of vectors and metadata. Enforce controls:

- Dedicated credentials for migration workers with least privilege.
- TLS and storage/backup encryption as required.
- Accurate tenant/namespace mapping.
- Metadata allowlists and classification.
- Never log raw documents, queries, vector payloads, or secrets.
- Protect snapshots, exports, checkpoints, and dead-letter queues.
- Restrict direct access to both source and target.
- Delete temporary artifacts once migration completes.
- Apply deletes/tombstones across both backends during the migration window.

If the target resides in another region or cloud provider, re-evaluate data residency, retention, backups, and data processing terms before copying.

## 15. Operating and monitoring the migration

Metrics to track:

| Metric | Meaning |
|---|---|
| migration_total_records | Total records in snapshot |
| migration_copied_records | Records written to target |
| migration_failed_records | Terminal failed records |
| migration_retry_count | Retry attempts |
| migration_lag | Sync lag source → target |
| migration_mismatch_count | ID/hash/metadata mismatches |
| migration_rate | Records per second |
| target_write_latency | Target write latency |
| target_search_latency | Target query latency |
| delete_visibility_delay | Time until delete takes effect |
| filtered_recall_at_k | Recall within filtered subsets |
| tenant_filter_violation | Count of results violating tenant filters |

Do not use raw queries, emails, or document text as metric labels. Use group codes, statuses, and aggregate counts.

### 15.1. Pause and resume

Migration workers should support:

- Pause/resume.
- Durable checkpoints.
- Error-category-aware retries.
- Dead-letter queues for unprocessable records.
- Concurrency and batch size limits.
- Backpressure when the target slows down or rate-limits.
- Post-restart reconciliation.

If a client times out after the target may have succeeded, retries must be idempotent. Never assume a timeout means the operation did not take place.

## 16. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Testing only application startup | Misses semantic differences | Run contract tests on both adapters |
| Assuming add always behaves as upsert | Creates duplicates or wrong overwrites | Define duplicate/upsert contract and test |
| Comparing raw scores across providers | Misleading conclusions on relevance | Compare ranks/IDs and qrels; calibrate scores if needed |
| Ignoring filter mapping | Tenant leaks or missing results | Contract-test filters and tenant isolation |
| Comparing row counts only | Misses wrong IDs/hashes/metadata | Reconcile by logical ID and content hash |
| Backfilling without checkpoints | Restarts cause gaps or duplicates | Idempotency keys and durable job state |
| Copying only a snapshot | Loses concurrent creates/updates/deletes | Dual-write or outbox/CDC |
| Not measuring delete visibility | Deleted data keeps surfacing | Set SLAs and polling contracts |
| Switching models alongside backends | Cannot tell what caused quality changes | Freeze embedding generation during storage migration |
| Full immediate cutover | Broad blast radius | Shadow reads and canaries |
| Deleting source immediately | Cannot roll back or reconcile | Keep a rollback window |
| Logging migration payloads | Data leaks via observability | Log sanitized IDs and statuses |

## 17. Sample implementation workflow

1. **Freeze contracts:** finalize write, read, filter, delete, consistency, dimensions, and metrics.
2. **Inventory:** audit corpus, namespaces, metadata, IDs, and workloads.
3. **Compatibility review:** map source-to-target and log incompatibilities.
4. **Provision target:** create schemas/collections, indexes, credentials, and permissions.
5. **Run contract suite:** run identical tests on source and target.
6. **Run retrieval benchmark:** fixed query set, qrels, and representative filters.
7. **Take snapshot:** record watermark and scope the dataset to copy.
8. **Backfill:** batching, checkpoints, idempotency, and retries.
9. **Sync deltas:** dual-write or outbox/CDC.
10. **Reconcile:** verify IDs, hashes, metadata, deletes, and backlog.
11. **Shadow read:** compare results and latency on approved workloads.
12. **Canary:** shift a small cohort to target.
13. **Cutover:** switch reads/writes using consistent watermarks and pointers.
14. **Rollback window:** keep source and replay capability alive.
15. **Retire:** remove source per retention policy after rollback window closes.

## 18. Pre-cutover checklist

- [ ] Canonical contract defined for add/upsert, search, filters, deletes, and consistency.
- [ ] Embedding model, revision, dimensions, normalization, and metric remain compatible.
- [ ] ID, namespace, and metadata mappings tested.
- [ ] Contract suite passes on both source and target.
- [ ] Tenant isolation and ACL tests pass.
- [ ] Filter semantics and delete visibility meet requirements.
- [ ] Retrieval quality compared on a fixed query set.
- [ ] Backfill uses snapshots, checkpoints, idempotency, and bounded retries.
- [ ] Dual-write or outbox/CDC has caught up on creates/updates/deletes.
- [ ] Reconciliation shows zero unexplained mismatches.
- [ ] Latency, throughput, cost, and storage stay within budget.
- [ ] Shadow reads and canaries meet success criteria.
- [ ] Rollback has been rehearsed and source remains available.
- [ ] Logs/traces contain no sensitive payloads.
- [ ] Retirement, retention, and deletion plan exists for source.

## 19. Key takeaways

- The `VectorStore` abstraction reduces provider coupling, but does not guarantee identical semantics across backends.
- Contract tests must verify write/upsert, search, filters, deletes, consistency, errors, and tenant isolation.
- Matching dimensions alone is insufficient; metrics, normalization, and embedding generation must also match.
- ID and metadata mappings must be stable, reconcilable, and idempotent.
- Backfills require snapshots, checkpoints, retries, and reconciliation.
- Dual-write or outbox/CDC keeps concurrent changes synchronized while copying.
- Shadow reads and canaries validate the target before shifting full traffic.
- Rollback requires retaining the source and ensuring new changes can be replayed or synced back.
- Retire the source only after the rollback window closes and retention/deletion tasks finish.

Switching vector stores is both a data migration and a retrieval behavior migration. When contracts are explicitly defined, the same test suite passes against both backends, and data is backfilled and synchronized under strict controls, teams can migrate storage while preserving semantics, retrieval quality, and security boundaries in their Spring AI application.

## References

- Spring AI Reference – Vector Store API: https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI Reference – Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- pgvector – Querying, indexing and filtering: https://github.com/pgvector/pgvector
- PostgreSQL – Logical Decoding: https://www.postgresql.org/docs/current/logicaldecoding.html
