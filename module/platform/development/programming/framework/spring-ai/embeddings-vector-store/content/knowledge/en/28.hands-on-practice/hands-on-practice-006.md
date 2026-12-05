# Updating Documents, Cleaning Up Stale Chunks, and Proving Re-Ingestion Does Not Create Duplicates

In a RAG system, a document is typically split into multiple chunks before generating embeddings and storing them in `VectorStore`. When source content changes, the number and boundaries of chunks can also change. If you only insert new chunks, old chunks that no longer belong to the document remain in the vector store. When users search, the system may return outdated content or near-duplicate results.

This hands-on practice builds a safely repeatable document update workflow: generating deterministic IDs per chunk, recording the list of ingested IDs in a manifest, adding the new version, deleting obsolete chunks, and verifying that re-ingesting identical content does not increase record counts.

This content belongs to the **Hands-on Practice** chapter of the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module. The module uses Spring AI to generate embeddings, store vectors, and search by semantic similarity via `EmbeddingModel` and `VectorStore`; concepts covering documents, chunking, metadata/filters, and PGvector come together in this lab to handle data lifecycles. API signatures or upsert semantics may differ across Spring AI and vector store versions; verify them against the backend configured in your project.

## 1. Practice Goals and Scenario

Suppose the application stores a deployment handbook with the following attributes:

```text
tenant_id = tenant-a
source_id = deployment-handbook
```

The initial version has four chunks. After the team updates the content, the document shrinks to two chunks. We must guarantee:

1. Each chunk has a deterministic ID derived from tenant, source, content version, chunker version, position, and chunk content.
2. Re-running the same document with the same configuration produces the exact same IDs.
3. If content or chunking policy changes, the system detects the new chunk set.
4. Once the new version is written successfully, old IDs are no longer stored or retrievable.
5. If the process fails midway, the next run can resume without creating duplicate records.

Expected results:

| Run | Expected Chunk Count | Change |
|---|---:|---|
| Initial ingest v1 | 4 | Add 4 chunks |
| Re-ingest v1 | 4 | No chunks added or deleted |
| Update to v2 | 2 | Add 2 new chunks, delete 4 old chunks |
| Re-ingest v2 | 2 | No chunks added or deleted |

## 2. Understanding the Update Flow

An ingestion pipeline can be divided into steps: normalize content, determine source version, split into chunks, generate IDs, write manifest, write vectors, clean up old IDs, and confirm the active version.

```mermaid
flowchart TD
    A["Receive document and tenant/source"] --> B["Normalize content"]
    B --> C["Compute source_version"]
    C --> D["Chunk using chunker_version"]
    D --> E["Generate deterministic ID per chunk"]
    E --> F["Reconcile with current manifest"]
    F --> G["Save pending state"]
    G --> H["VectorStore.add new chunks"]
    H --> I["VectorStore.delete stale IDs"]
    I --> J["Update manifest and active version"]
    J --> K["Done"]
```

Adding the new version before deleting the old version prevents a data gap if the insert step fails. In the interval between the two operations, both versions may coexist. For a sequential lab, we complete cleanup before marking the update done. Systems requiring stricter consistency should add a version switch or separate namespaces/collections to control version visibility.

`VectorStore` provides common storage operations, yet not every backend shares the same upsert, transaction, or delete semantics. A key requirement of this lab is verifying how your chosen backend handles re-inserting the same ID. If the backend does not upsert by ID, use a backend-specific upsert operation or an adapter capable of guaranteeing idempotency.

## 3. Preparing the Environment

The lab requires a Spring Boot application configured with Spring AI, an `EmbeddingModel`, and a `VectorStore`. You can use PGvector to inspect records directly in PostgreSQL. In tests, swap remote embedding providers for a fake embedding model with fixed dimensions to avoid network dependencies and cost.

Typical project dependencies:

```groovy
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-vector-store-pgvector")
    // Choose the EmbeddingModel starter matching your project's provider.
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:postgresql")
}
```

Artifact names and PGvector configuration depend on the Spring AI release train. Use the matching BOM and keep all starters on the same compatible version. The test database must have the `vector` extension installed and the schema initialized per the project's `PgVectorStore` configuration.

In the examples, assume the application can inject:

```java
private final VectorStore vectorStore;
```

And has a consistently configured chunker. To isolate the update logic, the first example uses fixed chunks rather than relying on a chunking algorithm. Once the workflow is verified, replace the sample chunks with `TokenTextSplitter` or your project's splitter and version that configuration.

## 4. Preparing v1 and v2 Data

Create two payloads representing the same document. Four chunks for v1:

```java
List<String> version1Chunks = List.of(
    "Deployment handbook: prepare the environment and access permissions.",
    "Verify database configuration and service connections.",
    "Deploy the application, then check the health endpoint.",
    "If deployment fails, inspect logs and perform a rollback."
);
```

The new version shrinks to two chunks:

```java
List<String> version2Chunks = List.of(
    "Deployment handbook: verify permissions, database, and service configuration.",
    "Deploy the application, check the health endpoint, and roll back if needed."
);
```

In a real application, `version1Chunks` and `version2Chunks` are produced from document text via the same normalization and splitting pipeline. Crucially, identical content under identical configuration must yield identical chunk boundaries. If the chunking algorithm or parameters change, bump `chunker_version` so the system recognizes the new ID set.

## 5. Generating Deterministic Source Versions and Chunk IDs

Avoid generating a fresh random UUID on every ingestion. Random UUIDs give the same chunk a different ID on each run, causing the vector store to accumulate duplicate records for identical content.

Compute `source_version` from normalized source content using SHA-256. Then derive each chunk's ID from these components:

```text
tenant_id
source_id
source_version
chunker_version
chunk_index
chunk_content_hash
```

For identical inputs, these components stay constant and yield the same ID. When source content changes, `source_version` changes; when the chunking algorithm or settings change, `chunker_version` changes. Either case makes the new chunk ID set differ from the old set.

Example hash helper:

```java
public final class ContentHash {

    private ContentHash() {}

    public static byte[] sha256(byte[] input) {
        try {
            return MessageDigest.getInstance("SHA-256").digest(input);
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    public static String sha256Hex(String value) {
        return HexFormat.of().formatHex(
            sha256(value.getBytes(StandardCharsets.UTF_8)));
    }
}
```

With PGvector, the default ID column typically uses UUID type. The function below takes the first 128 bits of SHA-256 and sets version/variant bits following UUID v8 to produce a deterministic UUID compatible with a UUID column:

```java
public final class ChunkIdentity {

    private ChunkIdentity() {}

    public static String create(
            String tenantId,
            String sourceId,
            String sourceVersion,
            String chunkerVersion,
            int chunkIndex,
            String chunkContentHash) {

        ByteArrayOutputStream identityBytes = new ByteArrayOutputStream();
        try (DataOutputStream data = new DataOutputStream(identityBytes)) {
            writePart(data, tenantId);
            writePart(data, sourceId);
            writePart(data, sourceVersion);
            writePart(data, chunkerVersion);
            data.writeInt(chunkIndex);
            writePart(data, chunkContentHash);
        } catch (IOException exception) {
            throw new UncheckedIOException(exception);
        }

        byte[] hash = ContentHash.sha256(identityBytes.toByteArray());
        ByteBuffer buffer = ByteBuffer.wrap(hash);
        long mostSignificant = buffer.getLong();
        long leastSignificant = buffer.getLong();

        // UUID version 8 (custom) and RFC variant.
        mostSignificant = (mostSignificant & 0xffffffffffff0fffL)
            | 0x0000000000008000L;
        leastSignificant = (leastSignificant & 0x3fffffffffffffffL)
            | 0x8000000000000000L;

        return new UUID(mostSignificant, leastSignificant).toString();
    }

    private static void writePart(DataOutputStream data, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        data.writeInt(bytes.length);
        data.write(bytes);
    }
}
```

Fields are encoded in fixed order with length prefixes to eliminate delimiter ambiguity. Unicode and content normalization must be applied consistently before hashing. If the backend supports arbitrary string IDs instead of UUIDs, you can use the full SHA-256 hex digest directly.

## 6. Building Documents with Metadata

Every `Document` saved to Spring AI needs a deterministic ID and sufficient metadata to trace back to its source. Do not let `VectorStore` generate random IDs if the application needs to reconcile ingestion runs.

```java
public List<Document> toDocuments(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String chunkerVersion,
        List<String> chunks) {

    List<Document> documents = new ArrayList<>();

    for (int index = 0; index < chunks.size(); index++) {
        String text = chunks.get(index);
        String contentHash = ContentHash.sha256Hex(text);
        String id = ChunkIdentity.create(
            tenantId,
            sourceId,
            sourceVersion,
            chunkerVersion,
            index,
            contentHash
        );

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", tenantId);
        metadata.put("source_id", sourceId);
        metadata.put("source_version", sourceVersion);
        metadata.put("chunker_version", chunkerVersion);
        metadata.put("chunk_index", index);
        metadata.put("chunk_count", chunks.size());
        metadata.put("content_hash", contentHash);

        documents.add(Document.builder()
            .id(id)
            .text(text)
            .metadata(metadata)
            .build());
    }

    return documents;
}
```

Key imports in the example include `org.springframework.ai.document.Document`, `java.util.*`, `java.nio.*`, `java.nio.charset.StandardCharsets`, `java.security.*`, and `java.io.*`. `HexFormat` was introduced in Java 17. If your project targets an older Java version, use an equivalent byte-to-hex helper.

Never take `tenant_id` from metadata submitted by the uploader. The tenant value must come from an authentication/authorization context verified by the application. `source_id` ownership must also be checked before updating or deleting.

## 7. Maintaining a Manifest to Track Existing Chunks

`VectorStore` stores content and vectors for search. The application still needs a manifest to know which IDs belong to a document and which version is currently managed. The manifest can reside in the same PostgreSQL instance or an appropriate operational database.

A minimal schema:

```sql
CREATE TABLE rag_source_state (
    tenant_id          text        NOT NULL,
    source_id          text        NOT NULL,
    active_version     text        NOT NULL,
    chunker_version    text        NOT NULL,
    updated_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, source_id)
);

CREATE TABLE rag_chunk_manifest (
    tenant_id          text        NOT NULL,
    source_id          text        NOT NULL,
    source_version     text        NOT NULL,
    chunker_version    text        NOT NULL,
    chunk_id           uuid        NOT NULL,
    chunk_index        integer     NOT NULL,
    state              text        NOT NULL
        CHECK (state IN ('PENDING', 'ACTIVE', 'CLEANUP_PENDING')),
    PRIMARY KEY (tenant_id, source_id, source_version, chunk_id),
    UNIQUE (tenant_id, source_id, source_version, chunk_index)
);

CREATE INDEX idx_rag_chunk_manifest_source
    ON rag_chunk_manifest (tenant_id, source_id, state);
```

The manifest can use `PENDING`, `ACTIVE`, and `CLEANUP_PENDING` states. Before calling `VectorStore.add`, record the target ID set as pending so subsequent runs know an operation started. After vector writes and cleanup succeed, update the source state, mark the new set active, and delete stale manifest rows within one transaction in the manifest database. `findActiveChunkIds` should return both `ACTIVE` and `CLEANUP_PENDING` rows for the active source so retries keep cleaning up IDs flagged for cleanup.

The manifest in this example stores IDs and states rather than full chunk text. A reconciliation job should re-read the exact immutable revision of the document and re-run the same chunker version, or stage chunk content in a time-bounded, access-controlled staging area. Never fetch the "latest" source version if content changed after the pending run was created. `savePending` must record the ID set idempotently—for example via insert-on-conflict—so retries do not create duplicate manifest rows for the same ID.

Required repository operations:

```java
public interface ChunkManifestRepository {
    Optional<SourceState> findSourceState(String tenantId, String sourceId);

    Set<String> findActiveChunkIds(String tenantId, String sourceId);

    void savePending(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String chunkerVersion,
        List<Document> desiredDocuments
    );

    void completeVersion(
        String tenantId,
        String sourceId,
        String sourceVersion,
        String chunkerVersion,
        Set<String> desiredIds,
        Set<String> staleIds
    );

    void markCleanupPending(
        String tenantId,
        String sourceId,
        Set<String> staleIds
    );

}
```

This is the lab's repository contract; it can be implemented with JDBC, Spring Data JDBC, or JPA. Manifest operations should run inside transactions on the operational database. Never assume those transactions automatically span embedding calls or an external vector store.

## 8. Writing a Repeatable Ingestion Workflow

The workflow diffs the current ID set against the desired ID set:

- `toAdd = desiredIds - activeIds`: chunks to add.
- `stale = activeIds - desiredIds`: old chunks to delete.
- If both sets are empty, the document is already in the right state; no vector store calls are needed.

Example orchestration service:

```java
public IngestResult ingest(
        String tenantId,
        String sourceId,
        String normalizedText,
        String chunkerVersion) {

    String sourceVersion = ContentHash.sha256Hex(normalizedText);
    List<String> chunks = chunker.split(normalizedText);
    if (chunks.isEmpty()) {
        throw new IllegalArgumentException("Source produced no chunks");
    }
    List<Document> desiredDocuments = toDocuments(
        tenantId, sourceId, sourceVersion, chunkerVersion, chunks);

    Set<String> desiredIds = desiredDocuments.stream()
        .map(Document::getId)
        .collect(Collectors.toSet());
    Set<String> activeIds = manifestRepository.findActiveChunkIds(
        tenantId, sourceId);

    Set<String> toAdd = new HashSet<>(desiredIds);
    toAdd.removeAll(activeIds);

    Set<String> staleIds = new HashSet<>(activeIds);
    staleIds.removeAll(desiredIds);

    if (toAdd.isEmpty() && staleIds.isEmpty()) {
        return IngestResult.unchanged(sourceVersion, desiredIds.size());
    }

    manifestRepository.savePending(
        tenantId, sourceId, sourceVersion, chunkerVersion, desiredDocuments);

    List<Document> documentsToAdd = desiredDocuments.stream()
        .filter(document -> toAdd.contains(document.getId()))
        .toList();

    if (!documentsToAdd.isEmpty()) {
        vectorStore.add(documentsToAdd);
    }

    try {
        if (!staleIds.isEmpty()) {
            vectorStore.delete(new ArrayList<>(staleIds));
        }

        manifestRepository.completeVersion(
            tenantId, sourceId, sourceVersion, chunkerVersion,
            desiredIds, staleIds);

        return IngestResult.updated(sourceVersion, desiredIds.size(),
            documentsToAdd.size(), staleIds.size());
    } catch (RuntimeException exception) {
        manifestRepository.markCleanupPending(tenantId, sourceId, staleIds);
        throw exception;
    }
}
```

This is a skeleton illustrating orchestration; `IngestResult`, `SourceState`, `chunker`, and the repository must be defined in the application. `completeVersion` must run in a single transaction on the manifest database: promote the new set to active, update source state, and remove manifest rows for old IDs deleted from the vector store. In production implementations, handle failures in `vectorStore.add`, manifest writes, and deletes separately. Pending states must persist long enough for a reconciliation job to resume after an unexpected process crash.

To retry safely when vectors were written before the manifest committed, the backend must guarantee that writing the same ID is an idempotent upsert. If the backend lacks that behavior, plain `VectorStore.add` is insufficient to prove duplicate-free retries; provide a backend-specific upsert or check-before-write mechanism per ID before enabling automatic retries. Integration tests must verify this contract rather than inferring it from the `add` method name.

In production code, also serialize updates for the same `(tenant_id, source_id)` pair or use optimistic locking so two concurrent ingestions do not read the same old active version and accidentally delete each other's data. Use manifest row locks, version checks, or distributed locks appropriate to your architecture.

## 9. Running the Lab Across Four Operations

### Run 1 — Ingest Document v1

Invoke the service with `tenant-a`, `deployment-handbook`, normalized v1 content, and `chunkerVersion = fixed-v1`.

Expected observations:

- `source_version` is computed from v1 content.
- Four `Document` instances are created with four distinct IDs.
- All four IDs are recorded in the manifest in pending state before writing vectors.
- `VectorStore.add` receives four documents.
- The manifest transitions to active and `rag_source_state` records version v1.
- No stale IDs need deletion since this is the initial ingestion.

Record the four IDs or query the manifest for comparison in later steps.

### Run 2 — Re-Ingest Unchanged v1

Invoke the service again with the exact same content, tenant, source, and `chunkerVersion`.

Because normalized content did not change, `source_version` stays the same. Chunks share the same positions and text, so their IDs remain identical. `desiredIds` equals `activeIds`; both `toAdd` and `staleIds` are empty. The service returns `UNCHANGED` and skips `add` and `delete`.

The vector store record count stays at four. This is the first proof that re-ingestion creates no duplicates.

### Run 3 — Update Content to v2

Invoke the service with v2 content and the same tenant/source/chunker version. The source hash changes, so the two new chunk IDs differ from the old four IDs.

The workflow adds the two new chunks first. Once the add succeeds, it deletes the four v1 IDs and updates the manifest to v2. The final state retains only the two active chunks belonging to v2's `source_version`.

Verify both directions: the new chunks are searchable; content unique to v1 no longer appears in results. Seeing only two new chunks in the manifest is not enough if stale records remain in the vector store.

### Run 4 — Re-Ingest Unchanged v2

Invoke the service again with exact v2 content. The desired ID set matches the active set. The outcome must be `UNCHANGED`, the record count remains two, and zero add/delete calls occur.

## 10. Verification with Tests

Isolate identity rules and ID-set diffing into unit tests. Use mocks to verify `VectorStore` call counts, then run integration tests against a real backend to confirm IDs and upsert/delete semantics.

### 10.1. Unit Tests for Identity

```java
@Test
void sameChunkInputProducesSameId() {
    String first = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");
    String second = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");

    assertThat(first).isEqualTo(second);
}

@Test
void changedVersionProducesDifferentId() {
    String first = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");
    String second = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-2", "fixed-v1", 0, "hash-a");

    assertThat(first).isNotEqualTo(second);
}

@Test
void differentTenantsProduceDifferentIds() {
    String first = ChunkIdentity.create(
        "tenant-a", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");
    String second = ChunkIdentity.create(
        "tenant-b", "deployment-handbook", "version-1", "fixed-v1", 0, "hash-a");

    assertThat(first).isNotEqualTo(second);
}
```

### 10.2. Unit Test for Repeated Ingestion

With a mocked `VectorStore` and manifest repository, verify the first call adds four chunks. Once the manifest is active, invoke again with the same data and verify no further writes or deletes occur:

```java
verify(vectorStore, times(1)).add(argThat(docs -> docs.size() == 4));
verify(vectorStore, never()).delete(anyList());

IngestResult repeated = service.ingest(
    "tenant-a", "deployment-handbook", normalizedV1, "fixed-v1");

assertThat(repeated.status()).isEqualTo("UNCHANGED");
verifyNoMoreInteractions(vectorStore);
```

Place these assertions inside a test with matching mock setup and invocation order; if the service performs other vector store operations in the same test, use `InOrder` or reset mocks between runs to check each pass cleanly.

### 10.3. Integration Test for Updates and Cleanup

Run an isolated PostgreSQL/PGvector instance via Testcontainers. Ingest v1, record old IDs, ingest v2, and verify:

- Exactly two v2 IDs exist.
- None of the v1 IDs remain.
- The record count for `tenant-a` and `deployment-handbook` is two.
- Re-ingesting v2 does not increase the record count.
- Queries with a metadata filter return only content belonging to the active source and version.

Verify backend upsert behavior separately by submitting the same `Document` with the same ID twice, then counting rows by ID in the vector store table. The count must be one row for that ID. This simulates a crash after writing vectors but before committing the manifest, where a retry resends the same ID. If the backend inserts a second row or rejects duplicate IDs, replace `add` with a backend-specific upsert or check-and-write guard before enabling automatic retries.

Example SQL to inspect metadata in the vector store table:

```sql
SELECT COUNT(*)
FROM vector_store
WHERE metadata ->> 'tenant_id' = 'tenant-a'
  AND metadata ->> 'source_id' = 'deployment-handbook';
```

Table name and column structure must match your application's `PgVectorStore` configuration. If the table name or schema is customized, replace `vector_store` with the actual name. You can query the list of IDs and versions for closer inspection:

```sql
SELECT id,
       metadata ->> 'source_version' AS source_version,
       metadata ->> 'chunk_index' AS chunk_index
FROM vector_store
WHERE metadata ->> 'tenant_id' = 'tenant-a'
  AND metadata ->> 'source_id' = 'deployment-handbook'
ORDER BY chunk_index;
```

If your backend stores metadata or IDs under a different schema, use the corresponding query. Never rely solely on `similaritySearch` to count all records, because similarity search returns only topK candidates rather than listing all stored entries.

## 11. Testing Mid-Flight Failures and Reconciliation

A multi-step pipeline can crash after persisting partial state. Simulate at least these failure points:

| Failure Point | Possible Residual State | Retry Behavior |
|---|---|---|
| Before calling add | Manifest pending, no vectors written | Regenerate same IDs and write |
| After add, before cleanup | New set in store, old set still present | Upsert same IDs, then delete old set |
| During delete | Partial old IDs may remain | Resend old ID list; delete must be idempotent |
| After delete, before manifest commit | New vectors present, old IDs may already be gone | Upsert new IDs, re-run delete for old IDs, then commit |

A reconciliation job can scan pending or cleanup-pending runs, reconstruct ID lists from the manifest, and resume missing steps. Never delete old manifest entries before confirming deletion completed; losing the list of stale IDs makes orphaned vectors hard to locate and purge.

Example rules for a reconciliation job:

1. Fetch pending runs ordered by creation time and lock by `(tenant_id, source_id)`.
2. Read target version, desired ID set, and old active ID set.
3. Ensure the new ID set is persisted using an idempotent upsert operation.
4. Resend delete for all old IDs still marked cleanup pending.
5. Only after all operations succeed, update the active version and clean up old manifest entries.
6. Log outcomes, retry latency, and any IDs still pending.

If cleanup keeps failing persistently, raise an alert and preserve the manifest for investigation. Never silently mark a document complete while stale vectors remain.

## 12. Additional Edge Cases to Test

- Empty or whitespace-only source content: per policy, either reject or delete all old chunks after confirming the new source is genuinely empty.
- Document grows in chunk count: add new IDs, retain identical IDs if the identity strategy allows, and clean up obsolete ones.
- Document shrinks in chunk count: delete all surplus IDs from the prior version.
- Content changes while chunk count stays the same: IDs must still change via content hash/source version.
- Chunker changes while content stays the same: `chunker_version` explains why vectors were regenerated.
- Two tenants share the same source ID and content: IDs must differ so they never overwrite across tenants.
- Two documents have identical content but different source IDs: must be managed as two independent sources.
- Two concurrent updates: lock or check versions so an older run cannot delete a newer run's data.
- Embedding error or database write error: do not promote the manifest to active.

## 13. Production Readiness Decisions

**Versioning strategy.** Hashing normalized content is a simple way to detect changes. Another system might use a revision ID from the upstream source. Whichever you choose, revisions must be stable and traceable.

**ID strategy.** IDs must incorporate tenant, source, version, chunker, and position/content to prevent collisions across chunks. If the backend restricts ID types, select a compatible format and verify it against the real database.

**Add/upsert semantics.** Verify whether writing the same ID twice creates a second row or updates the existing record. If not, use backend-specific upsert. This is mandatory for safe duplicate-free retries after errors.

**Update consistency.** Adding new chunks before deleting old ones reduces data-loss risk, though there may be a brief window where both versions coexist. If that is unacceptable, use staging and controlled active-version switching.

**Tenant management.** Always derive tenant from verified identity; every query, update, and delete must be tenant-scoped. Never let clients specify arbitrary tenants.

**Cost.** When changing the splitter or embedding model, the number of chunks needing regeneration can be large. Monitor input counts, batch sizes, retries, and costs before running wide backfills.

## 14. Lab Acceptance Checklist

- [ ] `source_version` is deterministic for identical normalized content.
- [ ] `chunk_id` is deterministic for identical tenant, source, version, chunker, position, and content.
- [ ] Metadata includes `tenant_id`, `source_id`, `source_version`, `chunker_version`, and `chunk_index`.
- [ ] The manifest stores the active ID set and pending operations.
- [ ] Initial v1 ingest creates exactly four chunks.
- [ ] Re-ingesting v1 skips add/delete and record count remains four.
- [ ] Updating to v2 creates exactly two new chunks and deletes all four old chunks.
- [ ] Queries no longer return content unique to v1 after cleanup.
- [ ] Re-ingesting v2 does not increase record count or generate new IDs.
- [ ] Tests prove backend upserts of identical IDs are idempotent.
- [ ] Retries after add/delete errors resume cleanly from the pending manifest.
- [ ] Concurrent updates and tenant boundaries are enforced.

By the end of the lab, the system must contain exactly two v2 chunks for `deployment-handbook` under `tenant-a`. Two repeated ingestions of the same version must not increase record counts. The manifest retains an audit trail of processed IDs and incomplete cleanup work, allowing operators to recover from failures without leaving stale vectors behind indefinitely.
