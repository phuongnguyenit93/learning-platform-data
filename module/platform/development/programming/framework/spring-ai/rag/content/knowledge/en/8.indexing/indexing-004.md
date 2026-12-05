# Add, Update, and Upsert Semantics by Selected Backend

In a **SPRING_AI_RAG** application, writing a `Document` to a vector store is more than storing text. The system must also generate or receive embeddings, attach metadata, determine IDs, handle existing documents, and ensure stale chunks are no longer retrieved after content changes. How the backend handles duplicate IDs, metadata overwrites, deletions, and re-indexing can directly affect RAG answer correctness.

Spring AI provides the common `VectorStore` API for writing, deleting, and searching. However, three semantics must be distinguished: `add` adds `Document` objects and lets the vector store generate embeddings; `upsert` writes `Document` objects paired with application-precomputed vectors and replaces records by ID; and `update` is not a standalone method in the `VectorStore` contract. Standard text update workflows must be designed around the chosen backend's capabilities.

## 1. Distinguishing Add, Update, and Upsert

These three terms are often used closely together yet carry distinct operational meanings:

| Operation | Meaning | Behavior When ID Already Exists |
| --- | --- | --- |
| Add / insert | Write a new Document, typically asking the vector store to generate embeddings | Backend-dependent; may error on duplicate ID or follow backend-specific behavior |
| Update | Modify content or metadata of an existing record | No portable `update` method in `VectorStore`; must use upsert, delete-then-add, or a native API |
| Upsert | Insert if ID is absent, replace if ID exists | Replaces record by ID on Spring AI adapters that support upsert |

The key point is **do not assume `add` is an upsert**. The `VectorStore.add(List<Document>)` contract only requires adding the list of Documents; API docs note the operation may throw an error if the provider checks for duplicate IDs. Behavior on an existing ID is determined by the backend. <https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html>

In Spring AI 2.1.x, `VectorStore` includes `upsert(List<EmbeddedDocument>)`. Each `EmbeddedDocument` pairs a `Document` with an application-supplied vector. `upsert` replaces the record with the same ID or inserts a new one if the ID does not yet exist; it does not call the vector store's embedding model. This API was added in Spring AI 2.1.0, so projects on older branches must check their version before using it. <https://docs.spring.io/spring-ai/reference/api/vectordbs.html>

## 2. Write Contract of Spring AI VectorStore

Key write methods in the current API:

```java
public interface VectorStore extends DocumentWriter, VectorStoreRetriever {

    void add(List<Document> documents);

    default void upsert(List<EmbeddedDocument> entries) {
        throw new UnsupportedOperationException("Upsert is not supported");
    }

    void delete(List<String> idList);

    void delete(Filter.Expression filterExpression);
}
```

The snippet above illustrates the write/delete portion of the contract; check the Javadoc of your project's Spring AI version for exact signatures and details.

### add(List<Document>)

With `add`, the application passes text and metadata. The vector store uses its configured `EmbeddingModel` to create vectors and stores both the Document and vector in the backend.

```java
List<Document> documents = List.of(
        new Document(
                "policy-access-v3-c001",
                "Admin API requires authentication before access.",
                Map.of(
                        "source_document_id", "POLICY-ACCESS",
                        "version", "3",
                        "tenant_id", "tenant-42"
                )
        )
);

vectorStore.add(documents);
```

The advantage is simple code with embeddings managed by Spring AI. The downside is that every `add` call embeds the submitted Documents. If a job re-runs after a timeout or retry, the same ID may fail or exhibit backend-specific behavior. Never assume repeated `add` calls are always safe.

### upsert(List<EmbeddedDocument>)

With `upsert`, the application is responsible for generating embeddings and passing Document/vector pairs:

```java
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.VectorStore;

Document document = new Document(
        "policy-access-v3-c001",
        "Admin API requires authentication before access.",
        Map.of("source_document_id", "POLICY-ACCESS", "version", "3")
);

float[] vector = embeddingModel.embed(document);
vectorStore.upsert(List.of(new EmbeddedDocument(document, vector)));
```

When writing the same ID again, `upsert` replaces the record's content, metadata, and vector per the Spring AI contract. This suits pipelines that precompute embeddings, use batch embedding, rely on an external embedding model, or require idempotent retries with stable IDs. <https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/>

`upsert` is not an "auto-update everything" command. It does not compute fresh embeddings on its own, detect stale chunks removed from a document, delete IDs absent from the new batch, or change index dimensions or embedding spaces.

## 3. Update Is Not a Separate Portable API

The `VectorStore` contract has no universal `update(Document)` or `updateMetadata(...)` method across backends. When document content changes, the application must choose a strategy:

| Strategy | Approach | When Suitable |
| --- | --- | --- |
| Delete then add | Delete old IDs, then call `add` with new Documents | Want Spring AI to re-embed and backend does not yet support upsert |
| Embed then upsert | Compute new vectors, call `upsert` with the same IDs | Adapter supports upsert and application controls embeddings |
| New revision | Generate version-scoped IDs, ingest and verify, then switch active version | Want history retention and lower data-loss risk during replacement |
| Native update | Use the backend's native client to update fields or payloads | Need specialized operations like metadata-only updates; accept backend coupling |

Delete-then-add introduces a window where records do not exist, and the two operations do not form a single transaction in the Spring AI API. If `add` fails after `delete`, the document may temporarily disappear from retrieval. If adding first and deleting afterward, version/filter controls are needed to prevent both versions from being retrieved during transition.

For critical documents, a safer pattern is ingesting a new revision under separate IDs, verifying chunk counts and test queries, and then switching the active catalog or metadata flag to the new revision. Delete the old revision only after confirming the new one is ready. Switching the active version must happen in a store with suitable consistency; vector stores do not natively provide multi-chunk publish transactions.

## 4. IDs Determine Idempotency

An ingestion job can re-run due to timeouts, network errors, restarts, or message queue retries. If every run creates fresh random IDs, the backend treats chunks as new records and the index can duplicate data.

Derive stable IDs from components that uniquely identify the chunk:

```text
tenant_id : source_document_id : document_version : chunking_version : chunk_index
```

Example:

```java
String logicalKey = tenantId + ":" + documentId + ":v" + version
        + ":" + chunkingVersion + ":" + chunkIndex;

String documentIdForVectorStore = UUID.nameUUIDFromBytes(
        logicalKey.getBytes(StandardCharsets.UTF_8)
).toString();
```

UUID-formatted IDs are helpful for backends requiring UUIDs. Spring AI documentation notes that Qdrant requires UUIDs and PgVector defaults to storing IDs in a UUID column unless another `idType` is configured. Thus, a string like `tenant-42:policy:v3:chunk-1` may need conversion to a deterministic UUID before writing. <https://docs.spring.io/spring-ai/reference/api/vectordbs.html>

Stable IDs yield two properties:

- The same input, revision, and chunking rules produce the same ID; jobs can retry without creating extra records when using upsert.
- When content, version, or chunking strategy changes, the key can change to distinguish the new revision.

Never use `chunk_index` alone as an ID. Chunk 3 of two different documents is not the same record. Likewise, avoid using only `source_document_id` when a single document produces multiple chunks.

## 5. Upsert Does Not Automatically Delete Disappeared Old Chunks

Suppose the previous revision had 12 chunks, `c0000` through `c0011`. After the document is shortened, the new revision has only 9 chunks. If IDs exclude version and the job only upserts `c0000` through `c0008`, IDs `c0009` through `c0011` remain in the vector store. They can continue appearing in retrieval results even though they are no longer in the latest document.

Two common ways to handle this:

1. **Revision-scoped IDs**: the new version generates a new ID set. Once the new revision is ready, retrieval filters exclusively on the active revision; afterward, delete chunks belonging to the old revision.
2. **Position-stable IDs**: reuse IDs for corresponding chunks, upsert remaining chunks, and delete leftover IDs based on the new chunk ID list or source/version filters.

With the second approach, ensure you never delete chunks belonging to other tenants or documents. With the first approach, maintain `document_version` metadata and an active-revision lookup so retrieval never mixes versions.

Example of deleting an old revision via metadata filter:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression oldRevision = b.and(
        b.eq("tenant_id", tenantId),
        b.and(
                b.eq("source_document_id", sourceDocumentId),
                b.eq("document_version", oldVersion)
        )
).build();

vectorStore.delete(oldRevision);
```

When you already hold the exact ID list, `delete(List<String>)` is usually easier to control. Filter-based deletion is convenient when removing all chunks of a revision, provided you verify the adapter supports that filter expression and always include tenant in the condition.

## 6. Backend Difference Matrix

`VectorStore` unifies the call interface, but backends retain distinct constraints. The matrix below highlights differences that can change update strategies in Spring AI 2.1.x:

| Backend | Upsert in Spring AI 2.1.x | Points to Verify When Updating |
| --- | --- | --- |
| PostgreSQL + PGVector | Yes | Default ID is UUID unless `idType` is configured; dimension and column schema must match; upsert replaces record by ID |
| Qdrant | Yes | Point ID requires UUID; collection must match vector size; writing the same ID replaces the existing point |
| Redis | Yes | Declare metadata fields and `TAG`/`TEXT`/`NUMERIC` types; search results return only registered fields; index schema changes may require index recreation |
| Elasticsearch | Yes | Mapping and vector dimension must match; verify IDs are managed consistently across writes |
| OpenSearch | Yes | `manageDocumentIds` must be enabled to supply application IDs and replace by ID; disabling causes OpenSearch to auto-generate IDs, unsuitable for ID-based upsert |
| Chroma | Yes | Upsert replaces text/vector by ID; metadata handles field removal specially, and concurrent writers on the same ID may leave metadata keys from the other writer |
| MariaDB, MongoDB Atlas, Typesense, Neo4j, Couchbase | Yes | Verify schema/collection, ID type, vector dimension, metadata filters, and consistency per adapter |

Adapters supporting `upsert` in Spring AI 2.1.0 GA include PGVector, Redis, Elasticsearch, Qdrant, OpenSearch, Chroma, MariaDB, MongoDB Atlas, Typesense, Neo4j, and Couchbase. This reflects capabilities in the cited Spring AI release; custom adapters or older versions may lack support. <https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/>

### PostgreSQL + PGVector

PGVector stores ID, content, metadata, and vector in a table. By default, IDs are stored as UUID; if the system requires arbitrary string IDs, configure `idType` and the matching schema prior to ingestion. `upsert` replaces rows sharing the same ID. When changing vector dimensions or table structure, plan a dedicated migration/index rebuild; `upsert` does not alter existing schemas.

### Qdrant

Qdrant uses point IDs and payloads. Spring AI requires UUID-compatible IDs; deterministic UUIDs can be derived from document/version/chunk keys. Upserting the same ID replaces the existing point. The collection must be created with matching vector size and distance metric. If switching to an embedding model with a different dimension, create a new collection/index or migrate—you cannot simply push new-dimension vectors into the old collection.

### Redis

Redis Vector Store persists records via hash or JSON using a RediSearch index. Explicitly declare metadata fields with `TAG`, `TEXT`, or `NUMERIC` types if filtering on them. Redis may store written metadata keys, yet search results only return fields declared in `metadataFields`. When adding new metadata fields to an existing index, consider recreating the index so the search schema recognizes them. Notably, vectors with mismatched dimensions may be stored without being indexed; monitor `hash_indexing_failures` and configure exact dimensions. <https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html>

### OpenSearch

OpenSearch needs document ID management enabled to overwrite the same ID. `manageDocumentIds` defaults to `true`; when disabled, OpenSearch auto-generates IDs, preventing upsert's replace-by-ID behavior. Certain OpenSearch Serverless configurations disallow managed IDs; in those cases, choose versioned insert/delete or a suitable native mechanism rather than assuming managed-ID upsert works. <https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html>

### Chroma

Chroma supports upsert, but metadata updates require caution: the adapter reads existing metadata keys and strips keys missing from the new metadata. When two writers concurrently upsert the same ID, the last writer determines text and vector, yet a metadata key added by the other writer might persist. Therefore, prevent two jobs from owning the same ID; use partition locks or a single-writer policy per document/revision. <https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html>

## 7. Upsert Requires Compatible Embeddings

`upsert` accepts precomputed vectors, making the application responsible for ensuring vectors match the target index:

- Vector dimension must equal the dimension of the index, collection, or table.
- Vectors must contain finite values; `EmbeddedDocument` rejects empty vectors, `NaN`, and infinities.
- Document vectors and query vectors must belong to the same compatible embedding space.
- Matching dimensions do not prove two models share an embedding space. Changing models can make queries return plausible-looking yet semantically wrong results.
- Store embedding model name and version, preprocessing version, and dimension in metadata or a catalog to identify records needing re-embedding.

Spring AI validates dimensions when the store knows the index dimension. Some backends behave differently if the dimension cannot be read or the schema lacks explicit declaration. Redis carries a specific warning: wrong-width vectors may be saved without appearing in search results, so configure dimensions or ensure the index already exists and is readable. <https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/>

If changing embedding models, never upsert just a few random chunks into the same index. Regenerate vectors across the entire scope sharing that embedding space, or build a new index, test retrieval, and switch traffic once complete.

## 8. Error Handling and Retries in Batch Writes

A batch write can fail after the backend persists part of the batch. The upsert contract throws an exception on an entry failure, yet does not guarantee atomic all-or-nothing batch transactions. Consequently, after an error, actual state may reflect partial updates.

A safe retry workflow should include:

1. Stable IDs for each chunk.
2. Payloads and embeddings reproducible or recoverable per ingestion run.
3. Tracking of expected chunks, confirmed chunks, and per-ID errors.
4. Retrying the batch with the same IDs if the backend supports replace-by-ID upsert.
5. Re-checking counts, metadata versions, and sample retrieval before marking the revision complete.

With `add`, retries are not universally idempotent because duplicate-ID behavior depends on the backend. If an adapter throws a duplicate-key error, do not swallow the exception and mark ingestion successful. Query or inspect IDs/metadata to verify the existing record truly matches the intended payload.

If the backend lacks multi-chunk transactions, the ingestion catalog should manage states such as `PREPARING`, `INDEXED`, `ACTIVE`, `FAILED`, or `RETIRED`. Only fully verified revisions should serve as the default retrieval source.

## 9. Updating Content and Metadata by Scenario

| Change | Recommended Strategy | Notes |
| --- | --- | --- |
| Chunk content changes | Generate new embedding then upsert same ID, or delete + add | Vector must be updated to match new content |
| Descriptive metadata changes, content unchanged | Upsert with existing vector if adapter supports it and vector remains valid; or native update | Common API lacks metadata-only update; avoid unnecessary re-embedding |
| Tenant or ACL changes | Controlled metadata update and re-verify filters; possibly re-index | Enforce old-permission revocation immediately per policy, not just via background jobs |
| New document version | Generate version-scoped IDs, load new revision, then switch active | Delete or hide old revision after verification |
| Chunk count decreases | Delete surplus IDs or delete entire old revision | Upserting new chunks does not remove omitted IDs |
| Embedding model changes | Re-embed full scope into new index or new embedding revision | Equal dimensions can still represent different embedding spaces |
| Source name or citation path changes only | Update metadata or lineage catalog | Re-embedding is unnecessary if vector content is unchanged |

For metadata-only updates, `VectorStore` lacks a portable method to update metadata without touching the vector. Using `upsert` requires supplying a valid vector; you can reuse the old vector if content and embedding model are unchanged and the application stores vectors elsewhere. Without the vector, use a native client or delete + add, weighing embedding cost against atomicity.

## 10. Example Indexing Service with Upsert and Fallback

The following example illustrates separating embedding generation from writing. The application must confirm the current adapter supports upsert; otherwise, use a delete + add strategy with deterministic IDs while handling gaps and partial failures.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.VectorStore;

public class DocumentIndexingService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public DocumentIndexingService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public void addTextDocuments(List<Document> documents) {
        // VectorStore uses the configured EmbeddingModel automatically.
        this.vectorStore.add(documents);
    }

    public void upsertWithComputedEmbeddings(List<Document> documents) {
        List<EmbeddedDocument> entries = documents.stream()
                .map(document -> new EmbeddedDocument(
                        document,
                        this.embeddingModel.embed(document)))
                .toList();

        // Call only when the selected adapter supports upsert.
        this.vectorStore.upsert(entries);
    }

    public void replaceByDeleteAndAdd(
            List<String> oldIds,
            List<Document> replacementDocuments) {
        this.vectorStore.delete(oldIds);
        this.vectorStore.add(replacementDocuments);
    }
}
```

The `replaceByDeleteAndAdd` method demonstrates the basic contract, not an atomic transaction. In production, wrap it with versioning workflows, chunk count verification, retries, and recovery mechanisms. If deletion succeeds while `add` fails, the catalog must hold an error state so the system can recover or roll back to the previous revision.

Avoid using `catch (UnsupportedOperationException)` to silently fall back to `add` in all cases. `UnsupportedOperationException` indicates the adapter does not support upsert; dimension, network, authentication, or bad-data errors must be handled according to root cause. Determine capabilities at configuration time or explicitly verify them in integration tests.

## 11. Safe Revision Release Workflow

For multi-chunk documents, manage updates at the revision level:

```mermaid
flowchart TD
    A[Receive new revision] --> B[Generate stable IDs and chunks]
    B --> C[Embed and write to staging area]
    C --> D[Verify counts, dimensions, metadata]
    D --> E[Run test retrieval on new revision]
    E --> F{Checks passed?}
    F -->|No| G[Mark FAILED, keep old active revision]
    F -->|Yes| H[Switch active revision in catalog]
    H --> I[Monitor retrieval and citations]
    I --> J[Delete old revision per retention policy]
```

Key principles:

- Include `source_document_id`, `document_version`, `tenant_id`, and `ingestion_run_id` in every chunk's metadata.
- Generate deterministic IDs per chunk, avoiding random IDs during retries.
- Mark a new revision `ACTIVE` only after all chunks are written and verified.
- Retrieval filters must read the active revision from a catalog or controlled metadata, never relying on most-recent write order.
- When deleting an old revision, constrain the filter with tenant and source document ID.
- Record an audit entry for publisher, timestamp, checksum, and chunk count.

If the vector store supports aliases or separate collections/indexes, use a blue-green index: load completely into the new index, run checks, then swap the alias or application configuration. If the backend lacks atomic swaps, use a catalog as the source of truth for the active revision and always filter by revision.

## 12. Testing Backend Write Semantics

Do not merely check that methods throw no exceptions. Run integration tests against the actual vector store type, schema, and adapter version deployed.

| Test Case | How to Execute | What to Verify |
| --- | --- | --- |
| Add new ID | Add a Document with a fixed ID | Search returns expected content and metadata |
| Repeated add with same ID | Call add a second time with the same ID | Confirm explicitly whether backend errors, overwrites, or duplicates; never assume |
| Upsert new ID | Upsert Document + embedding with nonexistent ID | Single record exists with accurate content and vector |
| Upsert existing ID | Upsert same ID with new text, metadata, and vector | Only one ID exists and updated content/metadata are returned |
| Retry after batch error | Induce partial failure then retry with same IDs | No duplicates created; verify all chunks end up accurate |
| Delete by ID | Delete a known list of IDs | Those IDs are no longer retrieved |
| Delete by filter | Delete by tenant + source + version | Only the targeted revision is deleted |
| Chunk count decreases | Upsert a revision with fewer chunks | Surplus chunks from old revision are deleted or excluded from retrieval |
| Metadata changes | Omit a key from upsert payload | Verify whether backend removes the old key or retains it |
| Dimension mismatch | Send a vector of mismatched width | Clear error raised or backend-specific behavior identified |
| Two writers on same ID | Run two concurrent update jobs | Ownership lock or clear winner rule enforced; metadata does not intermingle |

In particular, duplicate-ID testing for `add` is mandatory when relying on retries. Metadata-replacement testing matters for backends with differing payload merge rules. Surplus-chunk deletion testing catches a frequent upsert bug when an updated document becomes shorter than the original.

## 13. Observing and Operating Indexing

Each ingestion run should carry an `ingestion_run_id` and record:

- Backend/adapter, target index or collection, and Spring AI version.
- Input Document count, generated chunk count, embedded chunk count, and successfully written chunk count.
- Write method (`add`, `upsert`, delete + add), batch size, and per-stage durations.
- New IDs, replaced IDs, deleted old IDs, and per-ID errors.
- Embedding model/version, dimension, source checksum, and chunking version.
- Post-write verification retrieval results and revision status.

Do not log API keys, sensitive content, or full documents for troubleshooting. Use IDs and checksums to correlate logs with the catalog. For multi-tenant data, ensure logs never expose content or metadata to log readers lacking permission.

Useful metrics include:

- `indexing_documents_total` and `indexing_chunks_total` by outcome.
- `vector_store_write_duration` by adapter and write method.
- `vector_store_upsert_failures_total` and `vector_store_duplicate_id_total`.
- `indexing_retry_total`, `stale_chunks_deleted_total`, and `revision_activation_failures_total`.
- Count of chunks missing metadata or failing dimension checks.
- Delay from revision release until records become retrievable.

Metrics should use bounded-cardinality labels such as adapter, operation, and result. Avoid `document_id`, `tenant_id`, or request ID as metric labels if cardinality is high; record those in logs/traces instead.

## 14. Strategy Selection Checklist by Backend

- [ ] Identified the exact Spring AI version and adapter in use.
- [ ] Confirmed the backend supports `upsert(List<EmbeddedDocument>)` in that version.
- [ ] Checked ID type, UUID constraints, and ID-management settings.
- [ ] Tested duplicate-ID behavior of `add` via integration tests.
- [ ] Decided between add, upsert, delete + add, or new revision for each change type.
- [ ] Derived stable IDs from tenant, source, version, chunking version, and chunk index.
- [ ] Verified compatible vector dimensions and embedding spaces.
- [ ] Handled old chunks that no longer appear in the new revision.
- [ ] Tested backend metadata replacement, metadata fields, and filters.
- [ ] Implemented retries, partial-failure recovery, auditing, and indexing observability.
- [ ] Ran tests for repeated add, repeated upsert, delete, and post-update retrieval on a real backend.

Choosing the right write semantics enables a RAG pipeline to re-run safely, update content without leaving stale chunks behind, and keep metadata consistent. Treat `VectorStore` as the common API layer, while verifying idempotency, IDs, schemas, transactions, and metadata behavior on the actual backend.

## References

- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore.add`, `upsert`, `EmbeddedDocument`, delete, and supported adapters.
- [Spring AI API — VectorStore 2.1.x](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html): add/upsert/delete contract.
- [Spring AI 2.1.0 GA — Your own embeddings](https://spring.io/blog/2026/11/20/spring-ai-2-1-0-GA-available-now/): upsert with application-supplied vectors and list of supported adapters.
- [Using Your Own Embeddings in Spring AI 2.1](https://spring.io/blog/2026/10/28/spring-ai-upsert-own-embeddings/): ID-based updates, retries, dimensions, and transaction limits.
- [Spring AI — Redis Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html): metadata fields, index schema, and upsert.
- [Spring AI — OpenSearch Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/opensearch.html): `manageDocumentIds` and upsert.
- [Spring AI — Chroma Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html): metadata replacement during upsert.
