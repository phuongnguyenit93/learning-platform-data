# Re-Writing Behavior with the Same Identifier and Per-Store Verification

An ingestion job may re-run due to scheduled synchronization, retry after an error, or updates to a source document. On a re-run, the pipeline may submit a `Document` carrying the same identifier as an existing record in `VectorStore`. The outcome of this operation directly affects vector counts, retrieved content, source metadata, and duplicate-write prevention.

In Spring AI, `VectorStore` provides common operations such as adding `Document` instances, deleting by identifier, and similarity search. However, this abstraction does not guarantee every backend handles the same ID in the same way. One store may perform an upsert, while another may reject duplicate IDs, ignore the record, or generate a new record if the application supplies a different ID. Therefore, determine the actual behavior of each implementation and verify after writing.

This lesson covers designing stable identifiers, distinguishing repeated writes from updates, choosing data replacement strategies, and verifying outcomes per vector store, especially in Spring AI applications that may use PGvector.

## 1. The add Command Does Not Imply a Single Storage Behavior

Spring AI provides the **VectorStore** abstraction so applications can work across multiple storage systems. Common operations include:

- **add(documents):** adds `Document` objects to the store; the implementation handles generating embeddings if needed and persisting data.
- **delete(ids):** deletes records by a list of identifiers.
- **similaritySearch(request):** finds `Document` instances close to a query per search configuration.

The operation name `add` describes intent at the abstraction level. It is not enough to conclude whether the backend will execute INSERT, UPDATE, or UPSERT. Behavior when an ID already exists depends on the implementation, library version, schema, and store configuration.

Possible behaviors include:

| Behavior | Result When Re-Writing Same ID | Consequence |
|---|---|---|
| Upsert | Old record is replaced with new content and vector | Can update at the same ID; verify whether metadata is replaced completely |
| Reject duplicate | Backend returns an error because ID already exists | Pipeline must handle conflicts or choose a separate update operation |
| Ignore existing | Old record is kept unchanged | New data is not applied |
| Insert with generated ID | A new record with a different ID is created | Can produce duplicates on repeated ingestion |
| Backend-specific merge | Some fields are updated while others are preserved | Must verify exactly which fields are modified |

Never infer behavior from a method name or a single successful run. Check the documentation for the backend in use and run tests with the same ID.

## 2. Why Stable Identifiers Matter

If every ingestion run generates random IDs, the same chunk can turn into multiple records:

~~~text
First ingest run:
id = 7f...a1
content = "The refund policy applies within seven days."

Second ingest run:
id = 2c...d9
content = "The refund policy applies within seven days."
~~~

The two records have identical content but different IDs. If the vector store retains both, queries may return duplicate results, waste top-k slots, and increase storage costs.

A stable ID lets the pipeline recognize the same unit of data across runs. However, a stable ID is only part of idempotency. The backend must also handle repeated IDs appropriately, and the pipeline must manage content, metadata, model, and chunking rules consistently.

A logical key typically combines:

- Tenant scope if the system is multi-tenant.
- Source identifier.
- Chunker version or chunk structure.
- Segment identifier such as chunkIndex, sectionId, or source position.
- Source version if the strategy retains multiple versions.

Do not use `chunkIndex` alone as a global ID because many documents have chunk 0. Do not use `sourceUri` as the sole ID if the same URL can change content over time or is stored across multiple tenants.

## 3. Generating Stable IDs in Spring AI

`Document` allows the application to specify an ID. Generate the ID before calling `VectorStore` and reuse that ID when retrying the same operation.

Example using a deterministic UUID from a logical key:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

String identityKey = String.join(
    "|",
    tenantId,
    sourceId,
    chunkerVersion,
    chunkIndex.toString()
);

String chunkId = UUID.nameUUIDFromBytes(
    identityKey.getBytes(StandardCharsets.UTF_8)
).toString();
~~~

A UUID derived from the same input string remains stable across runs. This is an illustrative ID generation approach; applications may use composite keys, deterministic UUIDs, or hashes depending on backend ID constraints. Normalize input components to avoid two different representations for the same entity.

Then attach the ID to `Document`:

~~~java
Document document = Document.builder()
    .id(chunkId)
    .text(chunkText)
    .metadata(metadata)
    .build();

vectorStore.add(List.of(document));
~~~

The snippet shows passing an explicit ID. Without a stable ID, the way `Document` is constructed may generate a new ID on every object instantiation. Re-running ingestion would then create new records instead of identifying existing ones.

Do not include secrets or personal data in `identityKey`. IDs may appear in logs, URLs, or monitoring systems; use only necessary technical identifiers.

## 4. Choosing an ID Strategy: In-Place Update vs. Versioned Storage

Two common strategies exist. Each fits a different data lifecycle management model.

### 4.1. Stable ID for the Same Logical Position

In this strategy, the ID is derived from tenant, sourceId, chunkerVersion, and chunk key; `sourceVersion` is omitted from the ID. When a chunk's content changes, the pipeline sends the same ID so the backend updates the record.

~~~text
Logical ID:
tenant-a | policy-01 | chunker-v2 | section-refund

First run:
id = stable-id
sourceVersion = v1
content = "The refund request deadline is seven days."

After update:
id = stable-id
sourceVersion = v2
content = "The refund request deadline is ten days."
~~~

The advantage is having only one active record per logical position if the backend supports upsert cleanly. The drawback is that old content is overwritten, so rollback requires separate backups or history sources. If the backend does not support upsert, the application must execute replacement in whatever way the backend permits.

### 4.2. ID Tied to Source Version

In this strategy, the ID includes `sourceVersion` or `contentHash`. Each version creates a distinct set of IDs:

~~~text
policy-01:v1:chunker-v2:section-refund
policy-01:v2:chunker-v2:section-refund
~~~

The advantage is being able to load a new version before switching queries to it, while preserving the old version for rollback or auditing. The drawback is needing to manage version state and clean up old data; otherwise, queries may return both old and new segments.

You can attach metadata such as `activeVersion`, `sourceVersion`, or `ingestionStatus`. During search, filter so only the activated version is allowed. Verify the backend supports the necessary filters and always construct filter predicates server-side.

### 4.3. Comparing the Choices

| Criterion | Position-Based Stable ID | Versioned ID |
|---|---|---|
| Old records | Typically replaced at the same ID | Remain present until cleaned up |
| Rollback | Requires storing backups or rebuilding | Can switch back to an older version |
| Storage footprint | Typically lower | Higher when retaining multiple versions |
| Update implementation | Relies on upsert or delete/add | Can ingest new version first then activate |
| Querying | No version filter needed if only one record is active | Must filter on active version |
| Best suited for | Simple data needing latest state | Safe rollouts, rollback, or version auditing |

Do not mix both strategies within the same source without clear rules. If changing the ID generation scheme, plan how to handle records stored under the old convention.

## 5. What Must Change When Re-Writing the Same ID?

When the same ID is submitted again, verify each component:

| Component | Verification Question |
|---|---|
| Content | Does the new record replace the old content? |
| Embedding | Is the vector regenerated from the new content? |
| Metadata | Is old metadata fully replaced, merged, or preserved? |
| Model | Which model and configuration generated the vector? |
| Timestamp | Is the ingestion or modification timestamp updated? |
| ID | Is the ID preserved or does the backend generate a different ID? |

Do not assume metadata merges automatically. If a backend upsert replaces all metadata, old fields absent from the new `Document` may disappear. If a backend only updates certain fields, stale metadata may linger unintentionally. Send the full set of metadata to retain on every write and inspect the record afterward.

If content changes, embeddings must be regenerated using the same model and vector space configuration in use. If only metadata changes, a standard `add` operation may still regenerate embeddings and incur costs; check the implementation before choosing a metadata-only update approach. Never update content while keeping an old vector, as the vector will no longer represent the stored text.

## 6. Testing Repeated-Write Behavior per Backend

Each vector store needs a minimal behavioral test suite. Use dedicated test data and controllable IDs.

### 6.1. Test Scenario Suite

| Test Case | Operation | What to Observe |
|---|---|---|
| A | Add a new ID with content A | Is the record created? |
| B | Re-add the same ID and same content A | Is it duplicated, rejected, or kept intact? |
| C | Add the same ID with content B | Are both content and vector updated? |
| D | Add the same ID, keeping content but changing metadata | Is metadata replaced, merged, or ignored? |
| E | Add a new ID then delete that ID | Does the record actually disappear? |
| F | Write a batch of multiple chunks and intentionally trigger one error | How are succeeded and failed chunks handled? |
| G | Re-run the entire source | Does the record count remain stable? |

After each test, record row counts, IDs, content, metadata, and search results. Re-run whenever changing Spring AI versions, drivers, extensions, or backend configuration.

### 6.2. Do Not Check Search Result Count Alone

`similaritySearch` ranks by similarity. A record that exists but falls outside top-k may still be missing from results. Conversely, a similar-looking result does not prove the target ID was updated.

Therefore, verify at two layers:

1. **ID-level storage check:** use admin APIs or native backend queries to confirm the record, content, and metadata.
2. **Retrieval check:** run sample queries to confirm the new vector participates in search and relevant results appear in top-k.

The Spring AI `VectorStore` abstraction does not provide a universal read-by-ID method across all backends. Checking existence and content by ID usually requires backend-specific adapters or tools.

## 7. Specific Verification with PGvector

With PostgreSQL and PGvector, you can query the storage table configured for `PGvectorStore` directly. Table name, schema name, and column layout depend on application configuration and the Spring AI version.

Example inspection query:

~~~sql
SELECT id, content, metadata
FROM vector_store
WHERE id = 'stable-id';
~~~

Replace `vector_store` with the actual table name. This query confirms whether the ID exists, what content is stored, and current metadata. You can also check record counts by source:

~~~sql
SELECT
    metadata ->> 'sourceId' AS source_id,
    COUNT(*) AS chunk_count
FROM vector_store
WHERE metadata ->> 'sourceId' = 'policy-01'
GROUP BY metadata ->> 'sourceId';
~~~

Metadata column names and JSON types must match the actual schema. Use read-only queries during verification; avoid editing the vector store table directly to update content if doing so bypasses embedding generation and application management rules.

To determine duplicate-ID behavior, inspect the `PGvectorStore` implementation of your exact Spring AI version and run the test suite from the previous section. If the implementation uses an upsert statement, verify which columns the `ON CONFLICT` clause updates. Never assume behavior observed in one version applies to another.

After verifying records, run representative semantic queries and confirm the new content can be found. If the schema includes an embedding column, you can check dimensionality and vector values with admin tools, though do not treat differing vector values alone as the sole measure of retrieval quality.

## 8. Handling Stale Chunks When Document Structure Changes

A source change can alter the chunk count. For example, an initial version had four chunks; after editing and re-chunking, the document has only three chunks. Writing the three new chunks alone does not automatically ensure the old fourth chunk is removed.

~~~text
Old version:
chunk-0
chunk-1
chunk-2
chunk-3

New version:
chunk-0
chunk-1
chunk-2
~~~

If the backend upserts IDs `chunk-0` through `chunk-2`, `chunk-3` may remain present. Queries could still return content that was deleted from the source document.

The pipeline must compare the expected ID set against the existing ID set for that source version. Old IDs no longer in the new set must be deleted or marked inactive according to the versioning strategy.

With the common API, you can delete by ID list:

~~~java
vectorStore.delete(List.of("policy-01-chunk-3"));
~~~

Only delete IDs confirmed to belong to the source and version being cleaned up. Do not delete by `chunkIndex` alone because other sources may share the same index.

## 9. Safe Updates with a Versioning Strategy

For critical sources, you can load a new version into the store before switching active status:

1. Generate a new `sourceVersion` and new set of chunk IDs.
2. Generate embeddings and write all new chunks.
3. Verify chunk count, IDs, content, metadata, and retrievability.
4. Switch the source's `activeVersion` to the new version.
5. Ensure queries filter strictly on the active version.
6. After a retention window or per rollback policy, delete older versions.

This flow reduces the risk of users seeing a partially updated document. However, switching active status and writing vectors do not inherently share a single transaction. Embeddings may call external services; batch writes may also fail partially. Design ingestion state tracking and activation mechanisms suitable for the backend.

If using a source-management table in PostgreSQL, you can store version state in a separate business table and activate only after verifying all chunks. When querying vectors, enforce the active condition server-side. Never let clients select an unauthorized version.

## 10. Idempotency Requires More Than a Stable ID

An ingestion operation is idempotent when repeating the same input leaves the final state unchanged beyond defined updates. Achieving this requires combining:

- Stable IDs following a chosen convention.
- Verified backend upsert or duplicate-ID handling behavior.
- Consistently normalized chunk content and metadata.
- Version-managed embedding model configuration and dimensionality.
- Pipeline hash checks to skip re-embedding when content has not changed.
- Cleanup mechanisms for chunks removed from the source.
- Per-chunk status tracking for controlled retries.

If the same ID has different content, that is an update or conflict, not an identical retry. The pipeline must compare `contentHash` and decide whether the change is permitted.

If two workers write the same ID with different versions concurrently, the backend may apply last-write-wins or custom behavior. Use locking by `sourceId`, optimistic versioning, or orchestration controls to prevent competing ingestion runs when business rules require consistent ordering.

## 11. Managing Embedding Model and Chunker Changes

Identifier and content are not the only factors affecting vectors. Vectors also depend on the embedding model, model version, dimension settings, text normalization, and chunking strategy.

When changing models:

- Do not treat old and new vectors as sharing the same space just because they share dimensionality.
- Plan to regenerate embeddings for the data being migrated.
- Record the model and configuration in metadata or the ingestion management system.
- If using stable IDs, define clearly when old vectors are replaced.
- If using versioned IDs, activate the new vector version after thorough verification.

When changing chunkers, chunk boundaries and counts may shift. Identify obsolete chunks that no longer correspond to the new layout and clean them up once the new version is confirmed.

## 12. Recommended Post-Write Verification Suite

A write run is only considered complete when the pipeline confirms required conditions:

| Check | Expected Result |
|---|---|
| ID | Stored IDs match expected IDs |
| Count | Active chunk count equals valid chunks intended for write |
| Content | Stored content matches normalized chunk content |
| Metadata | Contains `sourceId`, `version`, `chunkIndex`, and required location info |
| Embedding | Vectors have accurate dimensions and belong to the same model space |
| Duplicates | No extra records caused by repeated ingestion |
| Stale chunks | Chunks removed from the new version are no longer retrieved |
| Search | Sample queries retrieve new content within top-k |
| Authorization | Tenant and access-scope filters restrict scope properly |

Persist a report keyed by `sourceId` and `sourceVersion`, including `expectedChunkCount`, `writtenChunkCount`, `failedChunkCount`, `staleChunkCount`, and verification status. If the backend lacks read-by-ID through the abstraction, use a dedicated verification adapter; do not substitute a single similarity search for existence verification.

## 13. Testing and Deployment Workflow

The diagram below shows how to verify before confirming an ingestion run:

~~~mermaid
flowchart TD
    A["Generate chunks and stable IDs"] --> B["Check hash and version"]
    B --> C{"Did content change?"}
    C -->|No| D["Skip embedding if record is already verified"]
    C -->|Yes| E["Generate embedding and write to VectorStore"]
    E --> F["Read back by ID using backend tools"]
    F --> G{"Content and metadata valid?"}
    G -->|No| H["Mark failed and reprocess"]
    G -->|Yes| I["Run verification queries"]
    I --> J{"Results pass?"}
    J -->|No| H
    J -->|Yes| K["Clean up stale chunks and mark complete"]
    D --> K
~~~

Before promoting a vector store to production, execute the test suite covering duplicate IDs, changed content, changed metadata, batch failures, and repeated ingestion on the exact backend version. Document observed behavior as upgrade acceptance criteria.

## 14. Principles for Applying with Spring AI VectorStore

When re-writing `Document` instances with the same identifier, apply these principles:

1. Treat duplicate-ID behavior as backend-specific; inspect documentation and implementation for the exact version.
2. Derive stable IDs from tenant, source, and chunk key; decide explicitly whether to include `sourceVersion` in the ID.
3. Never assume `add` always upserts or always creates a new record.
4. When content changes, generate a new embedding; never keep an old vector for new text.
5. Test metadata update behavior separately, as backends may replace or merge fields differently.
6. Compare the expected ID set against existing data to detect stale chunks requiring cleanup.
7. Combine native ID-based checks with semantic retrieval tests; do not rely solely on top-k.
8. For critical data, consider loading the new version, verifying, and then activating.
9. Manage retries, batch failures, and concurrent writes per source to avoid racing updates.
10. When changing models or chunkers, plan vector regeneration and cleanup of old records.

Spring AI provides a unified way of working through `VectorStore`, yet final storage behavior still depends on the backend. Stable identifiers, per-store verification, and version management keep repeated ingestion controlled, prevent duplicate records, and ensure search results reflect current documents accurately.
