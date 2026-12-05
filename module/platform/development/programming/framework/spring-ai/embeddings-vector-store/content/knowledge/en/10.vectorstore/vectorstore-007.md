# Deleting Documents by Metadata Filter Expression When Supported

In a semantic search application, a document is typically split into multiple chunks and each chunk is stored as a `Document` in `VectorStore`. When a user deletes a source document, changes versions, or revokes access permissions, the application must remove all vectors belonging to that document.

If only individual chunk IDs are tracked, the application must resolve the ID list before deleting. Metadata filters allow selecting `Document` records by attributes such as `tenantId`, `documentId`, or `version` and instructing `VectorStore` to delete matching records. Spring AI exposes deletion APIs via `Filter.Expression` and string expressions; actual execution semantics and performance depend on each adapter and backend.

## 1. Why Delete by Metadata?

A single source document can produce many chunks:

~~~text
Document: employee-handbook.pdf
  tenantId = tenant-42
  documentId = handbook-2026
  version = 3

  Chunk 1 -> vector + metadata
  Chunk 2 -> vector + metadata
  Chunk 3 -> vector + metadata
  ...
~~~

When a document is replaced or no longer authorized for access, the application must handle every chunk belonging to that document. Deleting only one chunk or hiding the document only in the UI leaves remaining vectors able to surface in retrieval results.

Metadata filters are suitable when:

- Deleting all chunks belonging to a document.
- Deleting data for a tenant or knowledge base.
- Cleaning up an old version after replacing a document.
- Deleting a group of records by status or business attribute.
- Not pre-storing the full list of chunk IDs at the application layer.

Filters must target the exact dataset intended for deletion. In a `VectorStore` shared across multiple tenants, `tenantId` must be included in the delete predicate alongside `documentId` or the corresponding business key.

## 2. Attaching Consistent Metadata When Writing Data

Metadata-based deletion works only when the filterable metadata has been written with every `Document`. In a RAG pipeline, metadata should be attached before writing chunks into `VectorStore` and preserved across splitting steps.

Example creating a `Document` with metadata:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
        "HR handbook chunk content...",
        Map.of(
                "tenantId", "tenant-42",
                "documentId", "handbook-2026",
                "version", 3,
                "source", "employee-handbook.pdf"
        )
);
~~~

If one document yields multiple chunks, every chunk must carry the same `tenantId`, `documentId`, and `version`. You can add `chunkIndex` or `sourcePage` to trace content location.

| Metadata | Purpose |
|---|---|
| tenantId | Partition data by customer or organization |
| documentId | Identify source document across ingestion runs |
| version | Distinguish document versions |
| chunkIndex | Track chunk position within the document |
| source | Source name or identifier for display and citations |
| status | Business lifecycle status when lifecycle filtering is needed |

Do not extract `tenantId` or access permissions from user-uploaded file content. These values must be determined server-side from verified identity and access policies.

If metadata is missing on some chunks, a filter-based delete may remove only part of the document. Validate chunk metadata before writing and consider verifying completeness after ingestion.

## 3. Spring AI VectorStore Deletion APIs

In Spring AI 2.1.0, the `VectorStore` interface provides three primary ways to delete:

~~~java
void delete(List<String> idList);

void delete(Filter.Expression filterExpression);

default void delete(String filterExpression);
~~~

Meaning:

- **delete(List<String>)**: deletes `Document` records whose IDs are in the list.
- **delete(Filter.Expression)**: deletes `Document` records matching the metadata expression.
- **delete(String)**: parses a string expression into a `Filter.Expression` and delegates to expression-based deletion.

Deleting by ID is appropriate when the application already knows the exact IDs to remove. Deleting by metadata is appropriate when selecting a group of `Document` records by business attributes.

The deletion methods do not return the count of deleted records. If an exact count is required, use backend-specific admin APIs or queries, or maintain inventory tracking at the application layer.

## 4. Building Filter.Expression with FilterExpressionBuilder

Prefer `FilterExpressionBuilder` to construct strongly typed conditions. Example deleting all chunks of a document within a tenant:

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class DocumentDeletionService {

    private final VectorStore vectorStore;

    public DocumentDeletionService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void deleteDocument(String tenantId, String documentId) {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        if (documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException("documentId is required");
        }

        FilterExpressionBuilder b = new FilterExpressionBuilder();

        Filter.Expression filter = b.and(
                b.eq("tenantId", tenantId),
                b.eq("documentId", documentId)
        ).build();

        vectorStore.delete(filter);
    }
}
~~~

The `AND` predicate requires both `tenantId` and `documentId` to match. Thus, if two tenants both have a `documentId` of `handbook-2026`, the command targets only the document within the supplied tenant.

You can extend the filter to delete a specific version:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression oldVersion = b.and(
        b.and(
                b.eq("tenantId", tenantId),
                b.eq("documentId", documentId)
        ),
        b.eq("version", 2)
).build();

vectorStore.delete(oldVersion);
~~~

The `version` value in this example is an integer. Data types used in the filter must match the metadata types stored. Avoid storing `version` sometimes as string `"2"` and sometimes as number `2`, because backends may compare the two types differently.

## 5. Deleting with String Expressions

Spring AI also allows passing string expressions:

~~~java
vectorStore.delete(
        "tenantId == 'tenant-42' && documentId == 'handbook-2026'");
~~~

Common operators in filter expressions:

| Category | Syntax | Example |
|---|---|---|
| Equality | == | tenantId == 'tenant-42' |
| Inequality | != | status != 'active' |
| Numeric comparison | >, >=, <, <= | version >= 3 |
| Logical combination | &&, AND, ||, OR | tenantId == 't1' && version < 3 |
| Value set | in, not in | status in ['draft', 'archived'] |
| Null check | is null, is not null | source is not null |

Not every backend supports all operators; null checks in particular are not implemented across every vector store. Check the supported operator list and mapping behavior of the adapter in use.

For dynamic values, prefer `FilterExpressionBuilder`. Never concatenate client-supplied strings directly into filter expressions. Doing so can alter predicate semantics, cause deletions beyond the intended scope, or yield invalid expressions.

## 6. Protecting Deletion Scope in Multi-Tenant Systems

`VectorStore` may hold documents for multiple tenants, projects, or knowledge bases in a single index. Metadata filters serve as a data-selection layer for deletion operations.

A safe rule is that every document deletion operation must include both an authenticated tenant key and the document key:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression scope = b.and(
        b.eq("tenantId", authenticatedTenantId),
        b.eq("documentId", requestedDocumentId)
).build();

vectorStore.delete(scope);
~~~

`authenticatedTenantId` must come from the security context or backend authorization service. Do not trust a `tenantId` passed arbitrarily in the request body. The user may supply `documentId`, yet the backend must confirm that document belongs to the current tenant before deleting.

Avoid empty filters or overly broad predicates like `status == 'archived'` if the index is shared across tenants. A predicate lacking tenant scope could wipe data belonging to another organization.

If business logic permits deleting all data for a tenant, isolate that operation in a dedicated service, require appropriate admin privileges, record audit logs, and consider explicit scope confirmation before calling `VectorStore`.

## 7. Document Deletion and Replacement Workflow

When a source document changes, applications often need to delete old chunks and then add new chunks. A simple approach:

~~~java
public void replaceDocument(
        String tenantId,
        String documentId,
        List<Document> newChunks) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();

    Filter.Expression oldDocument = b.and(
            b.eq("tenantId", tenantId),
            b.eq("documentId", documentId)
    ).build();

    vectorStore.delete(oldDocument);
    vectorStore.add(newChunks);
}
~~~

This approach is easy to follow but carries a risk: if deletion succeeds and adding new chunks fails, the document will temporarily vanish from `VectorStore`. Unless deletion and insertion share a backend-guaranteed transaction, design recovery mechanisms in the application.

For critical documents, use a versioned replacement workflow:

1. Keep the current version retrievable.
2. Create a new version with its own version ID and complete metadata.
3. Chunk, embed, and write all new chunks.
4. Verify chunk count, metadata, and sample retrieval of the new version.
5. Flip the active version state in the document management system.
6. Once the new version runs stably, delete the old version with a filter including `tenantId`, `documentId`, and the old version.

Example filter to delete the old version:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression oldVersion = b.and(
        b.and(
                b.eq("tenantId", tenantId),
                b.eq("documentId", documentId)
        ),
        b.eq("version", oldVersionNumber)
).build();

vectorStore.delete(oldVersion);
~~~

This minimizes the window during which a document is unretrievable if new-version ingestion fails. Active version state should be managed in a data source capable of consistent updates.

## 8. Backend-Dependent Capabilities and Performance

Spring AI's common API lets applications express the same filter predicate, but does not guarantee every vector store executes it identically.

| Backend or Scenario | What to Verify |
|---|---|
| PostgreSQL with pgvector | Metadata is stored in a JSON column; check how the adapter translates filters into queries and suitable indexes |
| S3 Vector Store | Filter-delete works by paginating through vectors and evaluating the filter client-side; Spring AI 2.1.0 docs note 500 vectors per page |
| Other vector stores | Verify whether the adapter supports `Filter.Expression` deletion, which operators are supported, and whether execution is server-side or client-side |

With S3 Vector Store, filter-delete may have to scan the entire index. Cost scales with total vectors in the index, even if matching vectors are few. For large datasets, consider partitioning, deletion by ID, or native backend APIs.

For pgvector, Spring AI supports metadata filters and translates filter expressions into PostgreSQL JSON path expressions. Still, inspect the adapter version, query plans, and actual metadata indexes to anticipate deletion performance.

Before enabling filter-delete in production, check:

- Whether the adapter supports expression-based deletion in your version.
- Whether the backend supports all operators used.
- Whether filters are pushed down to the server or require scanning data client-side.
- How many vectors may be affected and expected execution time.
- Whether batch limits, timeouts, or backend throttling apply.

## 9. Verifying Results and Recording Audits

Because deletion methods do not return deleted record counts, the application needs appropriate verification. In tests, you can re-query using the same filter over a small dataset:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression target = b.and(
        b.eq("tenantId", tenantId),
        b.eq("documentId", documentId)
).build();

vectorStore.delete(target);

SearchRequest verifyRequest = SearchRequest.builder()
        .query("representative content of the document")
        .topK(20)
        .filterExpression(target)
        .build();

List<Document> remaining = vectorStore.similaritySearch(verifyRequest);

if (!remaining.isEmpty()) {
    throw new IllegalStateException(
            "Document chunks are still retrievable after deletion");
}
~~~

This verification snippet suits small test datasets and representative queries. A single similarity search is not a full count of all matching records, as results are also bounded by `topK`, metrics, and retrieval limits. For exact inventory checks, use backend admin APIs or native queries.

Every deletion operation should emit an audit record containing:

- User or service performing the operation.
- Authorized `tenant` and `documentId`.
- Deleted version or metadata scope.
- Timestamp, reason, and correlation ID.
- Affected backend, index, or collection.
- Verification outcome and errors, if any.

Do not write sensitive document content into audit logs. Log enough information for investigation while adhering to data protection policies.

## 10. Physical Deletion vs. Hidden State

Some applications only need to stop surfacing a document in search results. In that case, you can update a status metadata field and enforce `status == 'active'` across all queries.

This hides records at retrieval time rather than physically deleting them. Vectors and text may still reside in `VectorStore`. If business rules require purging data, revoking personal data, or complying with retention policies, perform physical deletion per backend capabilities and handle related copies such as caches, backups, or source repositories as required.

Distinguish clearly:

| Action | Outcome |
|---|---|
| Change status to archived | Document can be excluded from queries if the filter is enforced |
| Delete by metadata filter | Matching records are requested for removal from `VectorStore` |
| Delete source file | Removes data in original repository; does not automatically delete generated vectors |
| Clear cache/backup | Handles copies outside `VectorStore` per retention policy |

Do not assume deleting the source file suffices to remove stored embeddings. Nor should you treat `deleted=true` metadata as proof that data has been physically purged.

## 11. Common Error Handling

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Chunks still found after delete | Some chunks lacked metadata or filter type mismatched | Inspect metadata across all chunks and value types |
| Deleted wrong tenant's data | Filter omitted `tenantId` or trusted request `tenantId` | Derive tenant from security context and require scope filter |
| Invalid filter | Syntax error or operator unsupported by adapter | Use `FilterExpressionBuilder` and check capabilities |
| Slow deletion | Backend scans many vectors or evaluates filter client-side | Consider partitioning, batching, metadata indexes, or ID-based deletion |
| Delete command errors out | Backend timeout, connection drop, or rejected operation | Log error, retry with bounds, and verify state |
| Document missing after update | Old version deleted before new version ingestion failed | Use versioned replacement and state-based recovery |
| Unknown deleted record count | `delete` API returns void | Use native APIs or backend-specific inventory checks |

Never swallow errors by logging and returning success to the caller. If the backend reports a deletion failure, business state must reflect failure or unknown outcome until verified.

## 12. Checklist Before Using Metadata Filters for Deletion

- [ ] Every chunk includes required `tenantId` and `documentId` metadata.
- [ ] Metadata is generated from verified data sources.
- [ ] Filters include complete tenant and document scope.
- [ ] Operators and data types supported by the backend are verified.
- [ ] How the adapter executes filter-delete has been confirmed.
- [ ] Performance has been evaluated at near-production data scale.
- [ ] Deletion has been tested across separate simulated tenants and documents.
- [ ] Audit logging and result verification mechanisms are in place.
- [ ] A recovery plan exists if replacing a document fails when adding the new version.
- [ ] Physical deletion is clearly distinguished from merely marking `archived` or `deleted`.

Deleting by metadata filter expression helps manage groups of chunks without manually collecting all IDs. For accurate execution, every chunk must carry consistent metadata, filters must constrain tenant and document scope properly, and execution support must be verified per backend. For operations affecting broad datasets, test scope, log audits, and design recovery workflows before enabling in production.

## References

- [Spring AI — Vector Databases and Deletion by Filter.Expression](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI — S3 Vector Store and filter-delete performance](https://docs.spring.io/spring-ai/reference/api/vectordbs/s3-vector-store.html)
- [Spring AI VectorStore API](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/VectorStore.html)
