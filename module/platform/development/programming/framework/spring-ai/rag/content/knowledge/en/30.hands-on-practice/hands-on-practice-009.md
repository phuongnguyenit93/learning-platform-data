# Updating or Deleting Documents and Verifying Indexes and Caches

In a Retrieval-Augmented Generation (RAG) application, updating a source file does not automatically update the data inside the vector store. Old chunks and embeddings may still remain; the retrieval cache may return pre-update chunk lists; and the answer cache may serve responses based on a superseded policy version. When deleting a document, copies across the index and caches must also be handled according to tenant scope and access permissions.

This hands-on lab builds a document versioning and deletion workflow in a Spring AI application. You will create chunks with deterministic IDs and metadata, write the new version to the vector store, verify the new data, switch the active version in the source catalog, delete the old version, bump the generation to invalidate retrieval/answer caches, and run final verification tests.

The workflow uses Spring AI's `VectorStore`, `Document`, `SearchRequest`, and `FilterExpressionBuilder`. `SourceCatalog`, `IndexGenerationRepository`, `CacheInvalidator`, and `DocumentIngestionService` are application-defined services representing source state storage, active versions, and caching policies.

## 1. Objectives and Expected Outcomes

After this lab, you will be able to:

1. Distinguish updating a source file from updating the vector index and caches.
2. Build `Document`s with `tenantId`, `sourceId`, `sourceVersion`, `chunkId`, and `contentHash`.
3. Update a document source to a new version without losing the active version if ingestion fails.
4. Delete a source by ID or by a tenant-scoped metadata filter.
5. Verify that the index contains the new chunks/version and no revoked version remains.
6. Invalidate retrieval and answer caches after mutations.
7. Check whether the embedding cache can be reused or must be purged per data policy.
8. Test tenant isolation, idempotency, partial failures, and stale cache prevention.

<text color="secondary" size="sm">Estimated duration: 90–120 minutes. Code snippets illustrate a Spring Boot service implementation assuming existing `VectorStore`, `CacheManager`, and application repository beans.</text>

## 2. Practice Scenario

Suppose the knowledge base holds a policy document:

| Property | Initial Value |
|---|---|
| Tenant | `tenant-a` |
| Source ID | `POL-ACCESS-001` |
| Source version | `v1` |
| Content | Production access requests must be approved within 2 business days |
| Chunk count | 2 |

The policy is updated to `v2`: production access requests must be approved within 1 business day. Afterward, another document `POL-LEGACY-009` is deleted because it has expired.

Expected outcomes:

- New requests use only version `v2` of `POL-ACCESS-001`.
- `v1` chunks are no longer retrieved or rehydrated into context.
- Stale retrieval and answer caches are never reused.
- Embeddings for unchanged chunks can be reused if model, preprocessing, and policy allow.
- Document `POL-LEGACY-009` no longer appears in retrieval or answer caches.
- Data belonging to other tenants remains untouched.

## 3. Architecture and Update Flow

```mermaid
flowchart TD
    A[Source file / event] --> B[Ingestion service]
    B --> C[Parse and chunk]
    C --> D[Document IDs + metadata]
    D --> E[Write staged version]
    E --> F[Verify index]
    F --> G{Index complete and valid?}
    G -->|No| H[Keep old version active]
    H --> I[Cleanup staged IDs / retry]
    G -->|Yes| J[Commit active version + generation]
    J --> K[Invalidate retrieval / answer cache]
    K --> L[Delete old version IDs]
    L --> M[Verify old version absent]
    M --> N[Smoke test retrieval and citations]
```

This flow treats the source catalog as the authoritative record of the active version. The new version is written and verified before the catalog switches over to it. Once committed, the retrieval layer accepts only the active version. If deleting the old version fails, stale data is still excluded during rehydration because the catalog version has already flipped; a cleanup job can retry later.

For deletions, mark the source as tombstoned in the catalog first. From that moment onward, retrieval and answer caches must reject the source even if physical deletion in the vector store or caches has not yet finished.

## 4. Preparing Metadata and IDs for Chunks

Every chunk needs sufficient metadata to search, verify, delete, and check permissions:

| Field | Example | Purpose |
|---|---|---|
| `tenantId` | `tenant-a` | Data partitioning and access control |
| `sourceId` | `POL-ACCESS-001` | Identify the source document |
| `sourceVersion` | `v2` | Identify the content version |
| `chunkId` | `section-approval-01` | Identify the logical chunk |
| `chunkIndex` | `0` | Chunk ordinal |
| `contentHash` | SHA-256 | Detect content changes |
| `ingestionRunId` | `run-2026-11-28-01` | Trace the ingestion run |
| `documentStatus` | `ACTIVE` | Business status for filtering if needed |

Vector store IDs should encode tenant, source, version, and chunk. Example:

```text
tenant-a:POL-ACCESS-001:v2:section-approval-01
```

Do not use random IDs if your workflow relies on manifest-based deletion or idempotent retries. If chunking changes, the chunk ID must reflect the new identity; never reuse an old ID for different content unless the backend supports replace-by-ID and that flow has been verified.

Example application domain models:

```java
import java.util.List;

public record SourceChunk(
    String tenantId,
    String sourceId,
    String sourceVersion,
    String chunkId,
    int chunkIndex,
    String text,
    String contentHash
) {}

public record SourceManifest(
    String tenantId,
    String sourceId,
    String activeVersion,
    List<String> activeChunkIds,
    long indexGeneration,
    boolean deleted
) {}
```

These records belong to the application domain. Manifests must be stored in a transactional, backed-up database; never read ID lists from a cache to decide what to delete.

## 5. Converting SourceChunk to a Spring AI Document

A Spring AI `Document` holds an ID, text, and metadata. You can set an explicit ID via constructor or builder. Using the builder clearly presents both ID and metadata:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

static Document toDocument(SourceChunk chunk, String ingestionRunId) {
    String id = String.join(":",
        chunk.tenantId(),
        chunk.sourceId(),
        chunk.sourceVersion(),
        chunk.chunkId()
    );

    Map<String, Object> metadata = Map.of(
        "tenantId", chunk.tenantId(),
        "sourceId", chunk.sourceId(),
        "sourceVersion", chunk.sourceVersion(),
        "chunkId", chunk.chunkId(),
        "chunkIndex", chunk.chunkIndex(),
        "contentHash", chunk.contentHash(),
        "ingestionRunId", ingestionRunId
    );

    return Document.builder()
        .id(id)
        .text(chunk.text())
        .metadata(metadata)
        .build();
}
```

Security metadata such as `tenantId` must be assigned server-side from an authenticated context or source catalog. Never trust tenant, owner, or ACL claims inside uploaded files. `contentHash` should be computed over the canonical text sent to embedding, paired with a preprocessing version in the manifest or metadata if the pipeline supports multiple normalizers.

## 6. Seeding Initial Data and Verifying the Baseline

Assume `VectorStore` is configured with an appropriate backend and exposed as a `vectorStore` bean. Create two chunks for the initial version:

```java
import java.util.List;

List<SourceChunk> v1Chunks = List.of(
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v1",
        "section-approval-01", 0,
        "Production access requests must be approved within 2 business days.",
        "hash-v1-a"
    ),
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v1",
        "section-review-02", 1,
        "Approvers must be a system manager or an authorized delegate.",
        "hash-v1-b"
    )
);

List<Document> v1Documents = v1Chunks.stream()
    .map(chunk -> toDocument(chunk, "run-seed-v1"))
    .toList();

vectorStore.add(v1Documents);
```

`VectorStore.add(List<Document>)` writes the documents to the vector store. Behavior on existing IDs varies by backend; do not assume `add` is always an upsert. Save the `v1` manifest and list of `Document.getId()` values in the source catalog after verifying index ingestion succeeded.

Run a baseline query filtered by tenant and source:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression sourceScope = b.and(
    b.eq("tenantId", "tenant-a"),
    b.eq("sourceId", "POL-ACCESS-001")
).build();

List<Document> baseline = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("How long is the approval window for production access?")
        .topK(10)
        .similarityThresholdAll()
        .filterExpression(sourceScope)
        .build()
);
```

Record the resulting IDs, `sourceVersion`, `chunkId`, and scores. The baseline confirms the initial document is indexed and queries match the "2 business days" rule.

## 7. Practicing Document Update from v1 to v2

### Step 1: Read the Current Manifest

Fetch the manifest by key `(tenantId, sourceId)` from the source catalog:

```java
SourceManifest current = sourceCatalog.requireActive(
    authenticatedTenantId,
    "POL-ACCESS-001"
);

if (current.deleted()) {
    throw new IllegalStateException("Source is deleted");
}
```

Do not take the tenant from client parameters. `authenticatedTenantId` must come from the authenticated principal. Enforce optimistic versioning or locking so two jobs cannot update the same source concurrently.

### Step 2: Ingest the New Version into Staging

Create `v2` with IDs distinct from `v1`. At this stage, the new version is not yet marked active in the source catalog:

```java
import java.util.List;

List<SourceChunk> v2Chunks = List.of(
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v2",
        "section-approval-01", 0,
        "Production access requests must be approved within 1 business day.",
        "hash-v2-a"
    ),
    new SourceChunk(
        "tenant-a", "POL-ACCESS-001", "v2",
        "section-review-02", 1,
        "Approvers must be a system manager or an authorized delegate.",
        "hash-v1-b"
    )
);

String runId = "run-update-v2";
List<Document> v2Documents = v2Chunks.stream()
    .map(chunk -> toDocument(chunk, runId))
    .toList();

vectorStore.add(v2Documents);
```

The second chunk has identical content and therefore the same content hash, yet its ID still belongs to version `v2`. You can reuse cached embeddings if model, dimensions, preprocessing, and storage permissions match. Reusing a vector never means reusing the old version's metadata or ID.

If your backend supports `VectorStore.upsert(List<EmbeddedDocument>)` in Spring AI 2.1.0, you can use it with pre-computed embeddings and stable IDs. Replace-by-ID `upsert` makes retries more idempotent, though individual vector store implementations may not support it; the default interface method may throw `UnsupportedOperationException`. Check your adapter before adopting this write path.

### Step 3: Verify the New Version Was Written

Build a filter targeting only the tenant, source, and version:

```java
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression v2Scope = b.and(
    b.eq("tenantId", "tenant-a"),
    b.and(
        b.eq("sourceId", "POL-ACCESS-001"),
        b.eq("sourceVersion", "v2")
    )
).build();

List<Document> v2Results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("How long is the approval window for production access?")
        .topK(v2Documents.size())
        .similarityThresholdAll()
        .filterExpression(v2Scope)
        .build()
);

assertThat(v2Results)
    .anySatisfy(document -> assertThat(document.getText())
        .contains("1 business day"));

// Backend-specific inventory adapter; VectorStore has no generic scan-all method.
Set<String> foundIds = indexInventory.findIds(v2Scope);

Set<String> expectedIds = v2Documents.stream()
    .map(Document::getId)
    .collect(Collectors.toSet());

assertThat(foundIds).containsExactlyInAnyOrderElementsOf(expectedIds);
```

`indexInventory` is an application adapter implemented using the specific vector store's inventory/query API. Spring AI `VectorStore` does not define a generic full-index scan method across backends. Therefore, use `similaritySearch` as a content smoke test, and verify the full ID set via an inventory adapter or manifest/index reconciliation job. Never treat an empty similarity search result as sole proof that data was deleted.

On the production retrieval path, after receiving hits from the vector store, rehydrate against the source catalog and drop any chunk whose source is tombstoned or whose `sourceVersion` differs from the active version. Only then pass `Document`s to the reranker or context augmenter. This guards the window while a new version is staged but not yet active, or while an old version is tombstoned before backend deletion finishes.

```java
import java.util.List;

import org.springframework.ai.document.Document;

List<Document> authorizedCurrentVersion = retrieved.stream()
    .filter(document -> sourceCatalog.isActiveVersion(
        authenticatedTenantId,
        (String) document.getMetadata().get("sourceId"),
        (String) document.getMetadata().get("sourceVersion")
    ))
    .filter(document -> authorizationService.canRead(
        authenticatedPrincipal,
        document.getMetadata()
    ))
    .toList();
```

`sourceCatalog.isActiveVersion` and `authorizationService.canRead` are illustrative application APIs. If the source catalog or ACL service cannot verify status, the request must fail closed rather than returning the unchecked list.

In production, avoid calling the source catalog once per chunk. Collect unique `sourceId`s in the result, batch-load active versions and tombstones, and filter in memory; the ACL service should also expose a batch API. If a source cannot be verified, drop that source or fail the request depending on the sensitivity of the knowledge base.

### Step 4: Commit the New Version as Active

Only after verifying the new version, update the source catalog within a transaction:

```java
long newGeneration = sourceCatalog.activateVersionAndBumpGeneration(
    current.tenantId(),
    current.sourceId(),
    current.activeVersion(),
    "v2",
    v2Documents.stream().map(Document::getId).toList()
);
```

`activateVersionAndBumpGeneration` is an illustrative application API. It must verify that the current `activeVersion` still matches what the job originally read, then persist `v2`, the new chunk ID list, and increment `indexGeneration` in the same transaction. If the catalog commit fails, do not delete `v1`; it remains the active version. You can clean up staged `v2` chunks and retry.

In production, write a `SOURCE_VERSION_ACTIVATED` event to a transactional outbox in the same transaction as the catalog update. Consumers use the committed generation to invalidate caches and schedule old-version deletion. This avoids scenarios where the catalog commits while the invalidation event is lost.

### Step 5: Delete the Old Version

Once `v2` is active, delete the IDs belonging to the `v1` manifest:

```java
vectorStore.delete(current.activeChunkIds());
```

Deleting by ID works best when the manifest holds the exact chunk list. If the manifest lacks an ID list, delete using a scoped metadata filter:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression oldVersionScope = b.and(
    b.eq("tenantId", current.tenantId()),
    b.and(
        b.eq("sourceId", current.sourceId()),
        b.eq("sourceVersion", current.activeVersion())
    )
).build();

vectorStore.delete(oldVersionScope);
```

Never delete solely by `sourceId` in a shared index without `tenantId`; nor use a raw filter supplied by a client. If deletion fails or times out, the backend state may be uncertain. Keep the old version marked inactive in the catalog and retry cleanup using the manifest. Retrieval must verify the active version before placing chunks into prompts.

### Step 6: Invalidate Caches Under the New Generation

The new generation was incremented in the same transaction that activated the version in Step 4. Use that generation to rotate the cache namespace and evict stale entries:

```java
cacheInvalidator.invalidateTenantGeneration(
    current.tenantId(),
    newGeneration
);
```

Retrieval cache keys must include the generation. Answer cache keys must include the generation or an evidence fingerprint containing source versions. New requests will no longer match keys created before the update. Per-tenant generations are simple and safe, though they invalidate cache hits for unrelated queries in that tenant; if finer-grained invalidation is needed, track generations per knowledge base or source and include the relevant generations in the key.

## 8. Updating Caches Properly

The three cache layers do not share identical invalidation rules:

| Cache | On Source Update | On Source Delete |
|---|---|---|
| Embedding cache | Can keep vectors for unchanged text/model/preprocessing; changed text needs a new key | Delete if retention/deletion policy requires purging derived data |
| Retrieval cache | Invalidate keys for the affected tenant/index generation or source | Invalidate immediately; never return references to a tombstoned source |
| Answer cache | Invalidate responses built on old evidence versions | Invalidate responses/citations containing the deleted source |

The embedding cache stores vectors by content and model. If a chunk in `v2` has identical text to `v1`, its vector can be reused via key `(textHash, modelVersion, dimensions, preprocessingVersion)` when policy allows. However, if a user requests complete data deletion, derived embeddings may also require removal; check your data retention policy.

### 8.1. Versioning the Retrieval Cache Key

```java
public record RetrievalCacheKey(
    String tenantId,
    String accessScopeHash,
    String policyVersion,
    long indexGeneration,
    String queryHash,
    String filterHash,
    int topK,
    String retrieverVersion
) {}
```

Build the key from server-side tenant and generation values, along with the canonicalized query and filter. Never derive security scope from a client-supplied tenant or raw filter string. If using a reranker, hybrid weights, or query transformer, include their corresponding versions.

### 8.2. Versioning the Answer Cache Key

```java
public record AnswerCacheKey(
    String tenantId,
    String accessScopeHash,
    String policyVersion,
    long indexGeneration,
    String questionHash,
    String conversationStateHash,
    String evidenceHash,
    String promptVersion,
    String modelVersion
) {}
```

`evidenceHash` should be computed from the ordered list of source IDs, source versions, chunk IDs, and content hashes used in context assembly. If the answer depends on conversation or topic state, include a state fingerprint in the key. Whenever a source changes or is deleted, both the generation and evidence hash change.

### 8.3. Invalidation When Generation Changes

Example application service:

```java
public void onSourceVersionChanged(String tenantId, long newGeneration) {
    cacheGenerationRegistry.update(tenantId, newGeneration);
    cacheInvalidator.evictRetrievalEntries(tenantId);
    cacheInvalidator.evictAnswerEntries(tenantId);
}
```

`CacheGenerationRegistry` and `CacheInvalidator` are application components. If your cache backend lacks tag eviction, versioned keys make old entries unreachable while TTL expires them later. If sensitive data requires immediate physical erasure, maintain a reverse index from source/tenant to cache keys or use a dedicated evictable cache namespace.

Never rely on `Cache.clear()` on a multi-tenant shared cache unless wiping everything is intentional. Invalidation must be scoped to the target tenant/source, and cache eviction does not replace authorization checks on cache hits.

## 9. Practicing Document Deletion

Deleting a document must block retrieval even if vector store deletion or cache eviction is still in flight. Start with the source catalog:

```java
SourceManifest legacy = sourceCatalog.requireActive(
    authenticatedTenantId,
    "POL-LEGACY-009"
);

long generation = sourceCatalog.tombstoneAndBumpGeneration(
    legacy.tenantId(),
    legacy.sourceId(),
    legacy.activeVersion()
);

cacheInvalidator.invalidateTenantGeneration(legacy.tenantId(), generation);
```

After commit, every retrieval rehydration must reject the tombstoned source. The bumped generation invalidates old retrieval and answer cache entries. Next, delete the vector IDs:

```java
vectorStore.delete(legacy.activeChunkIds());
```

If deleting by filter:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression legacyScope = b.and(
    b.eq("tenantId", legacy.tenantId()),
    b.eq("sourceId", legacy.sourceId())
).build();

vectorStore.delete(legacyScope);
```

Deletion filters by source must always include the tenant scope in a shared index. If a source spans multiple versions, a source-level filter deletes every version of that source; confirm that is intended before running it.

Next, emit a `SOURCE_DELETED` event, evict related retrieval/answer caches, and apply retention policies to the embedding cache, original source files, backups, and logs. Deleting from the vector index does not automatically erase files in object storage or other replicas.

## 10. Verifying the Vector Index After Update/Delete

Do not check only that writes and deletes threw no exceptions. Verify from multiple angles:

| Check | How to Perform | What Must Be Proven |
|---|---|---|
| Manifest | Compare active version and expected chunk IDs | Source catalog records the right version |
| Inventory | Use backend inventory/count API or reconciliation job | IDs and metadata in the index match the manifest |
| Positive retrieval | Query new content with tenant/source/version filter | New chunks can be retrieved |
| Negative retrieval | Query old content with source filter and inspect version | Old version no longer appears as a valid hit |
| Metadata | Inspect all results for tenant/source/version | Zero out-of-scope data |
| Citation | Resolve source version and locator | Citations point to the current file/section |
| Cache | Compare generations/keys before and after mutation | Old entries are no longer used |

### 10.1. Positive Retrieval After Update

```java
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression v2Scope = b.and(
    b.eq("tenantId", "tenant-a"),
    b.and(
        b.eq("sourceId", "POL-ACCESS-001"),
        b.eq("sourceVersion", "v2")
    )
).build();

List<Document> updatedResults = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("How long is the approval window for production access?")
        .topK(10)
        .similarityThresholdAll()
        .filterExpression(v2Scope)
        .build()
);

assertThat(updatedResults)
    .anySatisfy(document -> {
        assertThat(document.getMetadata().get("tenantId")).isEqualTo("tenant-a");
        assertThat(document.getMetadata().get("sourceVersion")).isEqualTo("v2");
        assertThat(document.getText()).contains("1 business day");
    });
```

### 10.2. Checking the Old Version

Query with filter `sourceVersion == 'v1'` after cleanup. The expected result is empty. However, since similarity search returns only top K for a query and backends may be eventually consistent, combine it with an inventory API or native query to confirm zero `v1` IDs remain.

If the backend is eventually consistent, use bounded retries with a deadline and backoff in integration tests; never use an infinite loop. Meanwhile, the source catalog must still prevent the old version from entering context.

### 10.3. Verifying Deletion

After deletion, use a backend inventory/filter query to verify no IDs for `POL-LEGACY-009` remain. Also run retrieval with a query characteristic of that document and confirm zero hits carry that source ID. Verify that other tenants' valid documents remain intact.

## 11. Building a Retryable Update Workflow

An update workflow should track explicit states:

```text
DISCOVERED
  -> PARSED
  -> CHUNKED
  -> STAGED
  -> INDEX_VERIFIED
  -> ACTIVE
  -> OLD_VERSION_CLEANED
```

If failure occurs before `ACTIVE`, the old version remains authoritative. If failure occurs after `ACTIVE` but before `OLD_VERSION_CLEANED`, retrieval accepts only the new active version while a cleanup job finishes removing the old version. Explicit state makes retries deterministic without guessing how far a prior run progressed.

Application-service orchestration example:

```java
public UpdateResult updateSource(
        String tenantId,
        String sourceId,
        ParsedSource newSource) {

    SourceManifest old = sourceCatalog.requireActive(tenantId, sourceId);
    String newVersion = versionPolicy.nextVersion(old, newSource.contentHash());

    List<Document> staged = ingestionService.createDocuments(
        tenantId, sourceId, newVersion, newSource
    );
    List<String> newIds = staged.stream().map(Document::getId).toList();

    try {
        vectorStore.add(staged);
        indexVerifier.verifyExpectedVersion(
            tenantId, sourceId, newVersion, staged
        );
    }
    catch (RuntimeException ex) {
        cleanupService.deleteIdsBestEffort(newIds);
        sourceCatalog.markAttemptFailed(tenantId, sourceId, newVersion, ex);
        throw ex;
    }

    Activation activation = sourceCatalog.activateAndBumpGeneration(
        tenantId,
        sourceId,
        old.activeVersion(),
        newVersion,
        newIds
    );

    cacheInvalidator.invalidateTenantGeneration(
        tenantId, activation.indexGeneration()
    );

    cleanupQueue.enqueueOldVersionDeletion(
        tenantId, sourceId, old.activeVersion(), old.activeChunkIds()
    );

    return new UpdateResult(newVersion, activation.indexGeneration(), newIds.size());
}
```

This skeleton needs transactions, optimistic locking, an outbox, and error mapping tailored to your database/backend. `cleanupIdsBestEffort` must never swallow failures without recording retry state. If your backend supports `upsert` with tested semantics, you can use it when writing deterministic staged IDs. Never assume `add` behaves identically across providers.

## 12. Testing Idempotency and Partial Failures

Scenarios to test:

1. Running the same ingestion run twice produces no duplicate chunks.
2. Retrying after partial vector store writes does not corrupt the active version.
3. Verification failure keeps the old version active.
4. Catalog commit failure does not activate the new version.
5. Old-version deletion failure does not make the new version disappear.
6. Re-running cleanup multiple times remains safe.
7. Two concurrent updates to the same source do not overwrite each other's active version.

For backends supporting upsert, use stable `Document` IDs and `EmbeddedDocument` with pre-computed embeddings for replace-by-ID retries. Spring AI 2.1.0 docs specify replace-by-ID semantics for `upsert`, though individual vector store implementations may not support it yet; verify beforehand and design an explicit fallback.

When using `add` alone, track staged IDs in the manifest and clean up previously written IDs before retrying, or assign a fresh version ID per run. Never use random IDs and hope cleanup can locate every orphaned record.

## 13. Integration Testing with VectorStore

Integration tests should run against a real test-environment vector store or Testcontainers if an image is available for your backend. Skeleton example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest
class SourceLifecycleIntegrationTest {

    @Autowired
    VectorStore vectorStore;

    @Autowired
    SourceLifecycleService lifecycleService;

    @Test
    void updateReplacesOldVersionAndInvalidatesRetrieval() {
        lifecycleService.ingestInitialVersion("tenant-a", "POL-ACCESS-001", "v1");

        long before = lifecycleService.currentGeneration("tenant-a");
        lifecycleService.updateToVersion("tenant-a", "POL-ACCESS-001", "v2");

        assertThat(lifecycleService.currentGeneration("tenant-a"))
            .isGreaterThan(before);
        assertThat(lifecycleService.activeVersion("tenant-a", "POL-ACCESS-001"))
            .isEqualTo("v2");

        List<Document> results = lifecycleService.search(
            "tenant-a", "POL-ACCESS-001", "Production access approval window?"
        );

        assertThat(results).isNotEmpty();
        assertThat(results).allSatisfy(document ->
            assertThat(document.getMetadata().get("sourceVersion")).isEqualTo("v2")
        );
        assertThat(results.stream().map(Document::getText).toList())
            .anyMatch(text -> text.contains("1 business day"));
    }
}
```

`SourceLifecycleService` is the lab's practice service. In real tests, clean up the test namespace/tenant before and after each case. Never run destructive tests against a shared production index.

Document deletion test:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void deleteTombstonesSourceAndRemovesItsChunks() {
    lifecycleService.ingestInitialVersion("tenant-a", "POL-LEGACY-009", "v1");

    lifecycleService.deleteSource("tenant-a", "POL-LEGACY-009");

    assertThat(lifecycleService.isDeleted("tenant-a", "POL-LEGACY-009"))
        .isTrue();
    assertThat(lifecycleService.search(
        "tenant-a", "POL-LEGACY-009", "characteristic content of legacy document"
    )).isEmpty();
}
```

If the vector store is eventually consistent, physical index assertions require bounded polling with a deadline; source tombstone and authorization assertions must take effect immediately upon transaction commit by design.

## 14. Testing for Stale Caches

Cache tests must prove new requests never consume pre-mutation entries:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

@Test
void indexGenerationMakesOldRetrievalAndAnswerKeysUnreachable() {
    long generationV1 = generationRepository.current("tenant-a");
    RetrievalCacheKey retrievalV1 = retrievalKey("tenant-a", generationV1);
    AnswerCacheKey answerV1 = answerKey("tenant-a", generationV1, "evidence-v1");

    retrievalCache.put(retrievalV1, cachedChunkRefsV1());
    answerCache.put(answerV1, cachedAnswerV1());

    long generationV2 = generationRepository.bump("tenant-a");

    RetrievalCacheKey retrievalV2 = retrievalKey("tenant-a", generationV2);
    AnswerCacheKey answerV2 = answerKey("tenant-a", generationV2, "evidence-v2");

    assertThat(retrievalCache.get(retrievalV2)).isNull();
    assertThat(answerCache.get(answerV2)).isNull();
    assertThat(retrievalV1).isNotEqualTo(retrievalV2);
    assertThat(answerV1).isNotEqualTo(answerV2);
}
```

This example checks versioned keys: old entries may physically linger in the cache until TTL or cleanup runs, yet new requests cannot read them because the generation changed. If policy requires immediate physical deletion, also test `CacheInvalidator` to confirm related keys are evicted.

Add an authorization test on cache hits: populate retrieval/answer entries while the user holds permission, revoke permission, and resend the request. The request must be rejected or recomputed from current permissions. Never serve a response merely because a cache key exists.

## 15. Verifying Embedding Cache After Update/Delete

The embedding cache may retain vectors for unchanged chunks if:

- `contentHash` has not changed.
- Embedding provider/model/revision has not changed.
- Dimensions and preprocessing version have not changed.
- Retention policy permits retaining derived vectors.

Chunks whose content changed must receive a new hash/key. If a heading prefix, OCR output, normalization rule, or chunk boundary changes, the text fed into embedding may differ even when the body looks similar. Hash the canonical embedding input, not merely the raw source file.

When deleting a source, handle the embedding cache according to data policy. If derived data must also be purged, maintain a mapping from source/chunk to embedding cache keys or use an evictable namespace. You cannot delete an entry by `sourceId` alone if the cache key only contains text hash and model; that is why maintaining a mapping or metadata lineage matters.

## 16. Protecting Tenants and Preventing Accidental Deletion

Delete operations carry high risk because a faulty filter can wipe another tenant's data. Mandatory rules:

- Derive `tenantId` from the server-side principal or service identity.
- When deleting by metadata filter in a shared index, combine `tenantId AND sourceId`.
- Prefer deleting by an explicit ID list from a verified manifest.
- Never accept raw filter expressions from clients.
- Verify the expected ID count and source/version before executing deletion.
- Audit actor, tenant, source, version, run ID, and outcome.
- Never log document content or sensitive tokens.
- For system-wide purges, use a dedicated service principal and an approval-gated procedure.

Example building a filter safely instead of string concatenation:

```java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder builder = new FilterExpressionBuilder();
Filter.Expression scopedDelete = builder.and(
    builder.eq("tenantId", authenticatedTenantId),
    builder.eq("sourceId", sourceId)
).build();

vectorStore.delete(scopedDelete);
```

The builder prevents quoting and escaping bugs when values contain special characters. Still, authorization checks must happen before constructing the expression; the builder does not validate tenant identity or ownership.

## 17. Observing and Operating Cleanup

Track these metrics by tenant tier or environment, avoiding high-cardinality labels like raw tenant or user IDs:

| Metric | Purpose |
|---|---|
| `ingestion_update_total` | Source update count |
| `ingestion_update_failed_total` | Update failures before/after activation |
| `vector_documents_staged` | Chunks written in staged version |
| `vector_documents_deleted` | Deleted chunk count |
| `vector_cleanup_pending` | Sources/versions awaiting cleanup |
| `index_verification_failure_total` | Manifest-to-index mismatches |
| `index_generation` | Current generation per tenant/knowledge base |
| `retrieval_cache_hit_rate` | Retrieval cache hit rate |
| `answer_cache_hit_rate` | Answer cache hit rate |
| `cache_stale_rejected_total` | Stale entries rejected |
| `source_tombstone_total` | Tombstoned sources |
| `source_version_reconcile_lag` | Lag between catalog and index |

Dashboards should distinguish:

- Catalog active version updated while index cleanup is still pending.
- Cache generation incremented while physical cache eviction is still pending.
- Vector store delete sent while backend consistency confirmation is pending.
- Source tombstoned while object storage/backup copies remain under retention.

A periodic reconciliation job compares manifests against vector index inventory to detect orphaned chunks, missing chunks, inactive versions, and tombstoned sources lingering in the index. The job must run per tenant scope and support dry-run mode before bulk deletions.

## 18. Common Issues and Troubleshooting

| Symptom | Cause | Mitigation |
|---|---|---|
| Queries still return old content after update | Old version remains in index or retrieval cache not invalidated | Check active version, index generation, and cache keys |
| Both new and old results appear together | Both versions still treated as active | Rehydrate against source catalog; accept only active version |
| Update retries create duplicates | Using random IDs or assuming `add` is upsert | Use deterministic version/chunk IDs; use `upsert` if supported |
| Delete wipes wrong tenant | Filter missing tenant clause | Delete by manifest IDs or `tenantId AND sourceId` filter |
| Delete succeeds yet old answers still appear | Answer cache lacks evidence/version/generation | Version answer keys, revalidate citations, and evict related entries |
| Index query misses newly written chunks | Backend eventual consistency or wrong filter/metadata | Check inventory, wait with bounded retry, and verify metadata |
| Empty similarity search mistaken for complete deletion | Top-K search is not a full-index scan | Use native inventory/count or reconciliation APIs |
| Old cleanup fails after activation | Backend delete timeout or partial failure | Keep tombstone/version state and run idempotent cleanup retries |
| Embedding cache retains data after deletion | Cache lacks source/chunk lineage | Maintain reverse mapping or policy-evictable namespaces |
| Tenant generation bumps yet old cache consumes RAM | Versioned keys only make old entries unreachable | Configure TTL/eviction or physical eviction via key registry |

## 19. Extension Exercises

After completing the core flow, implement these scenarios on your own:

1. Update a single section in a 20-section document and re-embed only changed chunks.
2. Edit a heading while leaving the body unchanged; verify how heading prefixes and embedding cache keys change under your preprocessing policy.
3. Delete a source that still has multiple old versions lingering in the index.
4. Simulate a vector store timeout after writing part of a batch.
5. Simulate the cache backend being unavailable during source version activation.
6. Run two concurrent updates on the same source and verify optimistic locking.
7. Test that Tenant A deleting a source does not affect a source with the same `sourceId` in Tenant B.
8. Add a transactional outbox and a cleanup worker with retry/backoff.
9. Measure retrieval cache hit rate and answer cache hit rate before and after bumping generation.
10. Add a dry-run mode for delete filters and reconciliation reports.

## 20. Completion Criteria

- [ ] Have a source manifest with active version and chunk IDs.
- [ ] Chunks have deterministic/versioned IDs plus tenant/source/version metadata.
- [ ] Baseline indexed and initial retrieval results recorded.
- [ ] New version written and verified before activation.
- [ ] Failed updates leave the active version intact.
- [ ] Active version committed alongside index generation.
- [ ] Old version deleted by ID or tenant-scoped filter.
- [ ] Deleted sources are tombstoned prior to index cleanup.
- [ ] Retrieval rehydrates only documents belonging to the active version and current ACL.
- [ ] Stale retrieval/answer caches are never used after mutations.
- [ ] Embedding cache is handled per content/model key and retention policy.
- [ ] Positive, negative, and inventory verifications all have recorded results.
- [ ] Tests cover idempotency, partial failures, tenant isolation, and stale caches.
- [ ] Auditing, metrics, and reconciliation jobs exist for pending cleanup.

Updating or deleting RAG documents requires synchronizing three layers: the source catalog, vector index, and caches. Write the new version first, verify the data, commit the active version alongside the generation, and then clean up the old version. On deletion, tombstone the source first so retrieval rejects the document immediately even while backend cleanup is pending. Spring AI provides `VectorStore.add`, `delete` by ID or metadata filter, and `similaritySearch(SearchRequest)`; the application must manage manifests, versioning, cache invalidation, access control, and reconciliation. An operation is complete only when the index, caches, and source state agree on the exact same version and tenant scope.

## References

- [Spring AI 2.1.x API — VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI 2.1.x API — Document](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/document/Document.html)
- [Spring AI 2.1.x API — SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html)
- [Spring AI Reference — Vector Database Metadata Filters and Deleting Documents](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
