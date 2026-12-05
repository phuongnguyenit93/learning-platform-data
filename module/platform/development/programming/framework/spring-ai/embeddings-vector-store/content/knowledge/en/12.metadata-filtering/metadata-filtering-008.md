# Applying Consistent Metadata Scope Across Search and Deletion

In a shared vector store, metadata typically identifies which tenant, knowledge base, source, and version a document belongs to. These attributes matter not only during search, but must also be enforced during data deletion. If queries are restricted to the current tenant while deletions omit the tenant condition, an application can accidentally delete another customer's documents. Conversely, if ingestion does not attach metadata consistently to every chunk, both search and deletion can miss data.

With Spring AI, applications can pass **Filter.Expression** into **SearchRequest** to scope similarity search and pass a filter expression to **VectorStore.delete(...)** when the adapter supports metadata-based deletion. A safe design shares a common rule for access scope and then adds operation-specific conditions: search can filter by status or language; deletion needs to pinpoint the target source document and version.

For **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, this creates a consistent contract across ingestion, retrieval, and deletion. Every chunk must carry tenant and source metadata; every query and delete operation must obtain its scope from the server-authenticated context.

## 1. Why Must Search and Deletion Use the Same Scope?

Suppose a vector store holds documents for multiple customers. Each document is split into multiple chunks and stored as separate `Document`s. A chunk might carry metadata such as:

| Metadata | Example | Role |
|---|---|---|
| tenant_id | tenant-a | Customer ownership scope |
| knowledge_base_id | support-vn | Knowledge base containing the document |
| source_id | refund-policy-42 | Source document identifier |
| document_version | 3 | Ingested content version |
| status | published | Business status |
| language | vi | Primary language of the chunk |

When a tenant A user searches, the application must restrict the query to tenant A and the knowledge bases the user is permitted to access. When an administrator deletes a document version, the application must likewise restrict the delete operation to that exact tenant and knowledge base while targeting only the requested source ID and version.

If the two operations do not share the same scoping rules, several bugs can occur:

- Search returns only tenant A data, while delete removes all records sharing the same `source_id` across all tenants.
- Search filters by knowledge base, while delete omits `knowledge_base_id` and wipes data in another knowledge base.
- Search excludes drafts, while delete accidentally removes published versions due to a missing version condition.
- Some chunks lack tenant metadata, so scoped search never finds them, yet a broad delete wipes them out.

The design principle is to preserve mandatory partitioning and access-control conditions in both retrieval and deletion. Each operation adds only the target conditions specific to its purpose.

## 2. Distinguishing Access Scope from Business Conditions

Search filters do not have to be identical to delete filters. The two operations serve different purposes:

- **Mandatory access scope:** tenant, knowledge base, or data region the caller is authorized to operate on.
- **Search conditions:** published status, language, document type, or attributes needed for querying.
- **Deletion conditions:** source ID, document version, or the specific record group to remove.

Example:

~~~text
Access scope:
tenant_id == 'tenant-a'
AND knowledge_base_id == 'support-vn'

Search filter:
access scope
AND status == 'published'

Delete filter:
access scope
AND source_id == 'refund-policy-42'
AND document_version == '3'
~~~

Search and deletion both obey the tenant/knowledge-base scope. Search can add status and language conditions; deletion adds document identifier and version conditions. This layering avoids duplicating independent expressions and accidentally omitting security predicates.

Never reuse an overly broad filter simply because it is used in search. For instance, a search filter covering all published documents of a tenant is far too unsafe for deleting data. Deletion requires specific selectors for source and version, along with business-layer permission checks.

## 3. Metadata Must Be Attached Consistently at Ingestion

Filters can only operate on metadata actually stored alongside each `Document`. Because a document is split into many chunks, every chunk must inherit the fields used for data partitioning and source identification.

Example:

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
        "Customers can request a refund within 30 days...",
        Map.of(
                "tenant_id", "tenant-a",
                "knowledge_base_id", "support-vn",
                "source_id", "refund-policy-42",
                "document_version", "3",
                "status", "published",
                "language", "vi"
        )
);
~~~

Metadata keys must have consistent names and data types across the entire pipeline. For example, tenant ID should always be a string; version should use one uniform type; status should use a defined set of values. Never store version sometimes as a number and sometimes as a string if filters rely on exact equality comparisons.

Do not attach `tenant_id` only to the parent `Document` and assume chunks inherit it automatically. After chunking, validate the metadata on every `Document` before calling `VectorStore.add(...)`. If a chunk lacks a tenant or source ID, block ingestion or route the chunk to a dead-letter queue for handling.

## 4. Building a Single Shared Source of Scope Rules

The application should obtain tenant and knowledge base from the security context or a server-created scope object after authentication. Never take a tenant ID directly from a query parameter or request body and use it as an access boundary.

You can represent the authenticated scope with a dedicated type:

~~~java
public record AccessScope(
        String tenantId,
        String knowledgeBaseId
) {
}
~~~

A centralized factory builds scope expressions:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class MetadataFilters {

    private MetadataFilters() {
    }

    public static Filter.Expression accessScope(AccessScope scope) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
                b.eq("tenant_id", scope.tenantId()),
                b.eq("knowledge_base_id", scope.knowledgeBaseId())
        ).build();
    }

    public static Filter.Expression searchFilter(AccessScope scope) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
                accessScope(scope),
                b.eq("status", "published")
        ).build();
    }

    public static Filter.Expression deletionFilter(
            AccessScope scope,
            String sourceId,
            String version
    ) {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        return b.and(
                accessScope(scope),
                b.and(
                        b.eq("source_id", sourceId),
                        b.eq("document_version", version)
                )
        ).build();
    }
}
~~~

In the example, **accessScope(...)** is the mandatory partitioning rule. **searchFilter(...)** adds published status; **deletionFilter(...)** adds source ID and version. Both start from the exact same server-determined access scope.

Expressions are built with **FilterExpressionBuilder**, keeping condition structure clear and avoiding filter string concatenation from untrusted data. Key names in the example must match stored metadata exactly.

## 5. Applying Scope to Similarity Search

When searching, the application builds the filter from `AccessScope` after authenticating the user. The filter is passed into `SearchRequest` alongside query, `topK`, and similarity threshold.

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ScopedKnowledgeSearchService {

    private final VectorStore vectorStore;
    private final AccessScopeResolver accessScopeResolver;

    public ScopedKnowledgeSearchService(
            VectorStore vectorStore,
            AccessScopeResolver accessScopeResolver
    ) {
        this.vectorStore = vectorStore;
        this.accessScopeResolver = accessScopeResolver;
    }

    public List<Document> search(String question) {
        AccessScope scope = accessScopeResolver.currentScope();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(8)
                .similarityThreshold(0.70)
                .filterExpression(MetadataFilters.searchFilter(scope))
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

**AccessScopeResolver** is an illustrative application interface. It must derive tenant and knowledge base from the authenticated identity and permissions, and verify the user is authorized to query that scope.

The metadata filter restricts the searchable document set. `topK` caps the maximum number of results; `similarityThreshold` sets the minimum similarity threshold as interpreted by the adapter. These constraints do not substitute for one another.

Do not fetch global `topK` and only afterward filter by tenant in the application layer. That post-filtering approach can pull out-of-scope data into the process, leave post-filtered results missing valid documents, and risk data exposure in logs or downstream processing.

## 6. Applying the Same Scope to Metadata-Based Deletion

When deleting a document version, the application must verify delete permission, resolve `AccessScope`, and construct a filter containing both source ID and version conditions. Then invoke the delete operation by `Filter.Expression` if supported by the adapter.

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ScopedDocumentDeletionService {

    private final VectorStore vectorStore;
    private final AccessScopeResolver accessScopeResolver;
    private final DocumentAuthorizationService authorizationService;

    public ScopedDocumentDeletionService(
            VectorStore vectorStore,
            AccessScopeResolver accessScopeResolver,
            DocumentAuthorizationService authorizationService
    ) {
        this.vectorStore = vectorStore;
        this.accessScopeResolver = accessScopeResolver;
        this.authorizationService = authorizationService;
    }

    public void deleteVersion(String sourceId, String version) {
        AccessScope scope = accessScopeResolver.currentScope();
        authorizationService.requireDeletePermission(scope, sourceId, version);

        var filter = MetadataFilters.deletionFilter(
                scope,
                sourceId,
                version
        );

        vectorStore.delete(filter);
    }
}
~~~

**DocumentAuthorizationService** represents the application's business authorization check. This check must confirm the caller is permitted to delete the requested source ID and version within the current tenant/knowledge base.

The delete filter scopes to:

1. current tenant;
2. current knowledge base;
3. exact source ID;
4. exact document version.

If the same source ID appears in another tenant or another knowledge base, those records fall outside the delete scope. Never use a filter containing only `source_id` unless source IDs are globally unique across the entire vector store.

### 6.1. Filter-Based Deletion vs. ID-List Deletion

Spring AI supports different deletion mechanisms:

- Deleting by a list of known `Document` IDs.
- Deleting by `Filter.Expression` so the backend selects records matching the metadata condition, if supported by the adapter.

Deleting by ID suits workflows where an ingestion manifest already stores all chunk IDs of a document. Deleting by filter suits workflows where source/tenant/version metadata is stored completely and the adapter supports filter deletion. Both approaches must preserve exact tenant and source scope.

Do not assume every `VectorStore` adapter supports filter-based deletion identically. Check the API and documentation of your specific implementation. If the adapter lacks support, you can resolve IDs matching the filter using backend capabilities and then delete by ID list; the ID lookup must also enforce the same access scope.

### 6.2. Filter-Based Deletion Can Affect Many Chunks

One document can produce hundreds of chunks. Filtering by source ID and version targets every `Document` carrying matching metadata. This is the intended behavior when deleting a document version, yet it also means a filter missing a condition can wipe out an unexpectedly large set of records.

For bulk deletions, perform a preview or count of target records via an appropriate backend API before executing. The `VectorStore` abstraction does not guarantee every adapter exposes a common count or preview method. If counting is needed, use a dedicated administrative repository/adapter and document which backend is used.

## 7. Building Filter Conditions Without Losing Security Scope

A common mistake is constructing filters by concatenating strings from the request:

~~~java
String filter = "tenant_id == '" + request.tenantId()
        + "' && source_id == '" + request.sourceId() + "'";
~~~

This fails to validate that the client-sent tenant ID is legitimate, and creates syntax errors or filter injection risks if inputs contain special characters.

Instead:

- Obtain tenant and knowledge base from the security context.
- Verify ownership of source ID and version within that scope.
- Build filters using `FilterExpressionBuilder` or a typed builder.
- Standardize data types and key names of metadata fields.
- Never allow clients to submit arbitrary filter expressions or arbitrary delete expressions.

If the product lets users select among different knowledge bases, the server must verify permissions on that knowledge base before constructing `AccessScope`. A syntactically valid ID does not prove the caller is authorized to use it.

## 8. Synchronizing Ingestion and Deletion State

Maintaining the same metadata scope across search and deletion is still insufficient if an ingestion worker can re-write data during deletion. For instance, a request to delete version 3 deletes existing chunks, yet an old retry job re-inserts chunks of that same version.

Manage document lifecycle using a manifest or status table:

| Status | Meaning |
|---|---|
| ACTIVE | Document is eligible for retrieval per policy |
| DELETING | Chunks belonging to the source/version are being deleted |
| DELETED | Deletion completed per workflow |
| DELETE_FAILED | Deletion failed and requires retry or investigation |

A deletion workflow can:

1. Authenticate permissions and verify document status.
2. Mark the exact source/version as `DELETING` in the manifest.
3. Prevent ingestion workers from continuing to write the version being deleted.
4. Delete using a filter with tenant, knowledge base, source ID, and version; or delete by stored chunk ID list.
5. Verify results using backend capabilities.
6. Mark `DELETED` only once completion criteria are met.

~~~mermaid
flowchart TD
    A["Request to delete source/version"] --> B["Authenticate and check permissions"]
    B --> C["Create AccessScope on server"]
    C --> D["Mark DELETING"]
    D --> E["Build filter: scope + source + version"]
    E --> F["VectorStore.delete(filter)"]
    F --> G{"Deletion verified?"}
    G -->|Yes| H["Mark DELETED"]
    G -->|No| I["Keep status and log error"]
    I --> J["Retry or reconciliation"]
~~~

Vector stores and manifests are usually two separate storage systems, so a single database transaction cannot be assumed to span both. Design recoverable states, persist a deletion job ID, enforce bounded retries, and run periodic reconciliation.

## 9. Soft Delete, Hard Delete, and Retrieval Status

**Soft delete** marks a document as no longer active in the manifest or metadata. **Hard delete** removes `Document`s/vectors from the store per backend capabilities.

If you only change a metadata status to deleted without removing vectors, every query must always filter for valid statuses. A single omitted filter on any endpoint can cause deleted documents to reappear. When vector store removal is required, execute a hard delete and verify the outcome.

While deletion is in progress, you can exclude `DELETING` versions from search via manifest status or metadata filters. However, manifest status and vector store metadata may update asynchronously. For sensitive data, verify permissions against the source of truth before returning content or feeding chunks into prompts.

If a document exists across multiple collections or index generations, deletion must cover all generations within the policy scope. Deleting a record in the current index does not mean every copy is gone.

## 10. Verifying Scope Before and After Deletion

Metadata-based deletion is destructive. Validate the filter before sending it and verify afterward.

### Before Deletion

- Confirm tenant and knowledge base from the security context.
- Confirm source ID and version belong within that scope.
- Check that the filter includes `tenant_id`, `knowledge_base_id`, `source_id`, and `document_version`.
- If a backend preview/count API exists, inspect the target count.
- Record an audit event containing the requester, scope, and deletion job ID.

### After Deletion

- Check the returned status or exceptions per the adapter contract.
- Query with the same scope and selectors to confirm no matching records remain.
- Verify the manifest updated the exact source/version.
- Verify ingestion workers do not re-write the deleted version.
- If using multiple collections/generations, verify each storage location.

Do not rely on an ordinary similarity search as absolute proof that a specific ID was deleted. If the backend supports direct lookup by metadata or ID, use that for verification. If the adapter lacks the needed capability, use the backend's administrative API within a controlled integration layer.

## 11. Testing Consistency Between Search and Deletion

The test suite should cover multiple tenants, knowledge bases, source IDs, and versions to catch filters missing conditions.

| Test case | Sample data | Expected result |
|---|---|---|
| Search in tenant A | Tenants A and B hold semantically close content | Search in A returns no chunks from B |
| Delete source in tenant A | Same source ID exists in A and B | Only A's chunks are deleted |
| Delete exact version | Source has versions 2 and 3 | Deleting version 2 leaves version 3 untouched |
| Different knowledge bases | Same tenant has support KB and sales KB | Deleting in support does not affect sales |
| Missing metadata | A chunk lacks `tenant_id` | Chunk is not treated as shared data; ingestion must fail |
| Retry deletion | Re-submit the same delete request | Final state stays consistent with no new data created |
| Concurrent ingestion | Retry worker runs while document is `DELETING` | Worker must not re-add the deleting version |
| Adapter lacks delete filter | Invoke unsupported operation | Application switches to ID/backend workflow or fails explicitly |
| Multiple index generations | Same source/version has copies in old and new indexes | All generations within policy scope are deleted |

Include unit tests for the filter factory and integration tests against a real vector store. Unit tests verify expressions always include mandatory scope; integration tests verify the adapter translates filters and executes deletions properly on the backend.

An important test is changing the tenant ID or knowledge base ID in client input while keeping the authenticated principal unchanged. The outcome must continue using the principal's scope or reject the request, never switching to the client-supplied scope.

## 12. Common Mistakes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Search respects tenant but delete wipes other data | Delete filter omits tenant or knowledge base | Share one factory creating access scope for both operations |
| Source deleted yet chunks remain | Treating source ID as Document ID or filter missing source metadata | Store `source_id` on every chunk and verify selectors |
| Only some chunks get deleted | Metadata not fully inherited during chunking | Validate metadata on every `Document` before ingestion |
| Active version deleted by mistake | Filter omits `document_version` | Add version to delete conditions and verify permissions |
| Filter fails to match | Wrong key name or data type | Standardize metadata schema and test the adapter |
| Adapter fails filter-based deletion | Backend/adapter does not support that overload | Use manifest to delete by ID or controlled backend API |
| Documents reappear after deletion | Ingestion worker re-writes old chunks | Use `DELETING` status, synchronization locks, and check source version |
| Uncertain whether deletion finished | Backend gives no confirmation or deletes asynchronously | Persist job state and verify via backend API |
| Users can pick another tenant | Scope taken from request rather than principal | Build scope server-side and check per-resource permissions |

## 13. Implementation Checklist

- Define `AccessScope` holding authenticated tenant and knowledge base.
- Attach tenant, knowledge base, source ID, and version to every chunk.
- Share one factory building mandatory metadata scope.
- Search adds business conditions such as status or language onto access scope.
- Deletion adds source ID and version selectors onto the same access scope.
- Never accept arbitrary filter DSL or delete filters from clients.
- Check whether the adapter supports `Filter.Expression` deletion or requires deletion by ID.
- Preview/count deletion scope using backend capabilities where available.
- Block ingestion from re-writing documents in `DELETING` state.
- Log audits, track progress, and support retry/reconciliation.
- Verify results across all collections/index generations in scope.
- Test tenant isolation, version isolation, and missing metadata cases.

## 14. Conclusion

Search and deletion must obey the same mandatory metadata scope so data is retrieved and managed strictly within the authorized tenant, knowledge base, and source. Search can add conditions for status, language, or document type; deletion needs to add source ID and version to pinpoint the exact chunks to remove.

In Spring AI, applications can use **FilterExpressionBuilder** to build **Filter.Expression**, pass filters into **SearchRequest**, and use **VectorStore.delete(...)** overloads when supported by the adapter. A centralized factory for `AccessScope` prevents each operation from building expressions independently and accidentally omitting security predicates.

By combining consistent chunk-level metadata, server-side authorization checks, lifecycle manifests, deletion states, and backend verification, applications can keep search and deletion consistent, prevent accidental deletions, and maintain tight control over vector store data.
