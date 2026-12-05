# Building Filtered Queries by Category, Language, and Access Permissions

In a shared knowledge base, finding passages whose vectors are close to the question is not enough to serve the right user. The system must also restrict results by category, language, and document view permissions. If a query relies on similarity alone, an internal guide belonging to another tenant or a private document owned by another user can still slip into the result set.

This hands-on practice builds a search query with three mandatory conditions: category, language, and access permissions. We use metadata attached to each Document/chunk, build an expression with FilterExpressionBuilder, and pass that expression into Spring AI's SearchRequest. The examples use VectorStore and PGvector for illustration, though the Filter.Expression structure works with any vector store supporting metadata filtering.

This lesson belongs to the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module. The module focuses on generating embeddings, storing vectors, and searching by semantic similarity with EmbeddingModel and VectorStore, while covering document processing, chunking, metadata/filters, PGvector integration, retrieval quality evaluation, and search cost optimization. In this lesson, metadata is what narrows the candidate set before results advance to downstream processing.

## Practice Objectives

After completing this lesson, you can:

- Design consistent metadata for documents and the chunks generated from them.
- Combine category and language conditions with an AND operator.
- Express access permissions by visibility, tenant, and owner using AND/OR branches.
- Build safe Filter.Expression instances with FilterExpressionBuilder.
- Attach filters to SearchRequest before calling VectorStore.similaritySearch.
- Write tests proving users receive only chunks they are authorized to view.
- Recognize the limits of metadata filtering and the safeguards needed at the application or database layers.

## 1. Context and Access Rules

Suppose an application provides an internal knowledge base for multiple organizations. Each document is classified by category, has a language, and carries an access scope.

In this practice, we use three visibility levels:

| visibility | Rule |
|---|---|
| PUBLIC | Authenticated users can find the document |
| TENANT | Only users belonging to the owning tenant can find the document |
| PRIVATE | Only the document owner can find the document |

The current user has two trusted attributes supplied by the authentication layer:

- userId: identifier of the authenticated user.
- tenantId: tenant in which the user is operating.

Users can choose category and language in the search UI. They must never be allowed to specify userId or tenantId to widen access. Those two values must come from the authenticated server-side principal/session.

For example, the logged-in user has:

- userId = user-42
- tenantId = tenant-17

The search request is a question about security policies, limited to Vietnamese documents. A document is permitted to appear when it satisfies both the category/language conditions and at least one access branch:

1. The document is PUBLIC; or
2. The document is TENANT and tenant_id equals the current tenantId; or
3. The document is PRIVATE and owner_id equals the current userId.

The logic can be expressed as:

~~~text
category = selected category
AND language = selected language
AND
(
    visibility = PUBLIC
    OR (visibility = TENANT AND tenant_id = current tenant)
    OR (visibility = PRIVATE AND owner_id = current user)
)
~~~

The parenthesized block is an OR group. This group must be combined with category and language via AND. Omitting parentheses or grouping in the wrong order can allow an access branch to bypass category/language conditions and return documents outside the user's selected scope.

## 2. Designing Metadata per Chunk

VectorStore searches across embedded records. When a source document is split into multiple chunks, each chunk must carry enough metadata to enforce the exact same access policy.

Metadata schema used in this practice:

| Key | Type | Meaning | Example |
|---|---|---|---|
| category | String | Document category | security |
| language | String | Content language | vi |
| visibility | String | Access scope | TENANT |
| tenant_id | String | Owning tenant | tenant-17 |
| owner_id | String | Document owner | user-42 |
| document_id | String | Source document identifier | policy-2026-01 |
| chunk_index | Number | Chunk position within document | 3 |

Data conventions:

- Use consistent metadata names between ingestion and search.
- Normalize category and language values before writing—for example, use codes security and vi rather than free-form variants.
- visibility accepts only PUBLIC, TENANT, or PRIVATE.
- Each chunk inherits category, language, visibility, tenant_id, and owner_id from its source document.
- Filterable keys should appear consistently on every chunk. For PUBLIC or system documents, use designated sentinel values for tenant_id and owner_id to avoid missing keys.
- Never use free-form content such as department names or display labels as authorization keys.

Sample metadata record:

~~~json
{
  "category": "security",
  "language": "vi",
  "visibility": "TENANT",
  "tenant_id": "tenant-17",
  "owner_id": "user-08",
  "document_id": "policy-2026-01",
  "chunk_index": 3
}
~~~

The TENANT document in this example belongs to tenant-17. owner_id may be the creator, while TENANT access is granted to members of that tenant per the defined policy. For PRIVATE documents, owner_id is the only user allowed to view it under this practice's rules.

### Attaching Metadata During Ingestion

The example below illustrates creating a Document for a chunk after content has been split. Access control values must come from a document record whose write permissions have been verified, never directly from metadata uploaded by the user.

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.ai.document.Document;

public Document createChunk(
        String chunkText,
        String category,
        String language,
        String visibility,
        String tenantId,
        String ownerId,
        String documentId,
        int chunkIndex) {

    if (chunkText == null || chunkText.isBlank()
            || category == null || category.isBlank()
            || language == null || language.isBlank()
            || visibility == null || visibility.isBlank()
            || tenantId == null || tenantId.isBlank()
            || ownerId == null || ownerId.isBlank()
            || documentId == null || documentId.isBlank()
            || chunkIndex < 0) {
        throw new IllegalArgumentException("chunk content and metadata must be complete");
    }

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("category", category);
    metadata.put("language", language);
    metadata.put("visibility", visibility);
    metadata.put("tenant_id", tenantId);
    metadata.put("owner_id", ownerId);
    metadata.put("document_id", documentId);
    metadata.put("chunk_index", chunkIndex);

    return new Document(chunkText, metadata);
}
~~~

After creating the chunks, write them to VectorStore:

~~~java
List<Document> chunks = splitDocument(sourceDocument).stream()
    .map(part -> createChunk(
        part.text(),
        sourceDocument.category(),
        sourceDocument.language(),
        sourceDocument.visibility().name(),
        sourceDocument.tenantId(),
        sourceDocument.ownerId(),
        sourceDocument.id(),
        part.index()))
    .toList();

vectorStore.add(chunks);
~~~

splitDocument represents the application's chunking step. The key point here is that authorization metadata is attached to every chunk before calling add. If you attach metadata only to the parent document without propagating it down to chunks, VectorStore will lack the fields needed to filter individual hits.

Never allow clients to set visibility to PUBLIC or alter tenant_id in metadata. The ingestion layer must verify whether the user is permitted to create documents in that category and scope, then construct normalized metadata itself.

## 3. Building the Filter.Expression

Spring AI provides FilterExpressionBuilder to construct structured metadata expressions. This DSL supports comparison operators and combinators such as AND, OR, and IN. With dynamic inputs, building structured expressions avoids concatenating filter strings from user data.

First, build the access condition:

~~~java
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

var b = new FilterExpressionBuilder();

var publicAccess = b.eq("visibility", "PUBLIC");

var tenantAccess = b.and(
    b.eq("visibility", "TENANT"),
    b.eq("tenant_id", tenantId)
);

var ownerAccess = b.and(
    b.eq("visibility", "PRIVATE"),
    b.eq("owner_id", userId)
);

var accessFilter = b.or(
    publicAccess,
    b.or(tenantAccess, ownerAccess)
);
~~~

The expression above corresponds to:

~~~text
visibility == PUBLIC
OR
(visibility == TENANT AND tenant_id == tenantId)
OR
(visibility == PRIVATE AND owner_id == userId)
~~~

Next, combine access permissions with category and language:

~~~java
var completeFilter = b.and(
    b.and(
        b.eq("category", category),
        b.eq("language", language)
    ),
    accessFilter
).build();
~~~

Calling build() turns the DSL expression into a Filter.Expression. Nesting preserves explicit condition grouping and avoids relying on operator precedence in a long flat string.

You can verify the logic by writing the equivalent filter expression in human-readable text:

~~~text
category == 'security'
AND language == 'vi'
AND
(
    visibility == 'PUBLIC'
    OR (visibility == 'TENANT' AND tenant_id == 'tenant-17')
    OR (visibility == 'PRIVATE' AND owner_id == 'user-42')
)
~~~

This representation is for human inspection of the logic. In production code, construct Filter.Expression with the builder and pass properly typed values. Avoid string-concatenating query parameters, tenantId, or userId directly into filter expressions.

## 4. Encapsulating Conditions in the Search Service

The service receives the question, category, and language from the search request. userId and tenantId are supplied by the server-side authentication layer.

Example using Java records for validated input types:

~~~java
public record KnowledgeSearchFilters(
    String category,
    String language
) {}

public record SearchPrincipal(
    String userId,
    String tenantId
) {}
~~~

SearchPrincipal here represents authenticated identity details. In a Spring Security application, an application adapter converts Authentication or a custom principal into this object. Never bind SearchPrincipal directly from client JSON.

The service builds the filter and calls VectorStore:

~~~java
import java.util.List;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private static final Set<String> ALLOWED_CATEGORIES =
        Set.of("security", "architecture", "operations", "development");

    private static final Set<String> ALLOWED_LANGUAGES =
        Set.of("vi", "en");

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(
            String query,
            KnowledgeSearchFilters filters,
            SearchPrincipal principal) {

        validate(query, filters, principal);

        var b = new FilterExpressionBuilder();

        var publicAccess = b.eq("visibility", "PUBLIC");

        var tenantAccess = b.and(
            b.eq("visibility", "TENANT"),
            b.eq("tenant_id", principal.tenantId())
        );

        var ownerAccess = b.and(
            b.eq("visibility", "PRIVATE"),
            b.eq("owner_id", principal.userId())
        );

        var accessFilter = b.or(
            publicAccess,
            b.or(tenantAccess, ownerAccess)
        );

        var metadataFilter = b.and(
            b.and(
                b.eq("category", filters.category()),
                b.eq("language", filters.language())
            ),
            accessFilter
        ).build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(8)
            .similarityThreshold(0.72)
            .filterExpression(metadataFilter)
            .build();

        return vectorStore.similaritySearch(request);
    }

    private void validate(
            String query,
            KnowledgeSearchFilters filters,
            SearchPrincipal principal) {

        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("query must not be blank");
        }

        if (filters == null
                || filters.category() == null || filters.category().isBlank()
                || !ALLOWED_CATEGORIES.contains(filters.category())
                || filters.language() == null || filters.language().isBlank()
                || !ALLOWED_LANGUAGES.contains(filters.language())) {
            throw new IllegalArgumentException("unsupported search filters");
        }

        if (principal == null
                || principal.userId() == null
                || principal.userId().isBlank()
                || principal.tenantId() == null
                || principal.tenantId().isBlank()) {
            throw new IllegalArgumentException("authenticated principal is required");
        }
    }
}
~~~

In this example:

- category and language are checked against allowlists of supported codes.
- userId and tenantId come from the authenticated principal.
- accessFilter is always combined into metadataFilter.
- SearchRequest carries the filter into the similarity search query.
- topK limits result count, while similarityThreshold filters by similarity score. These two parameters do not replace authorization checks.

The threshold 0.72 is illustrative only. In deployment, select the threshold from retrieval evaluations on your actual data and model. Changing the threshold may change result counts, but must never alter access control scope.

## 5. Why Filter Directly Inside the VectorStore Query?

An error-prone approach is fetching topK similarity results across the whole store and then filtering access permissions in Java:

~~~java
// Do not use this approach as a data protection boundary.
List<Document> candidates = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(query)
        .topK(8)
        .build()
);

return candidates.stream()
    .filter(document -> canRead(document, principal))
    .toList();
~~~

This approach has three flaws:

1. Unauthorized documents can occupy all topK slots, preventing legitimate high-similarity results from appearing.
2. Unauthorized content is retrieved from VectorStore and flows through the application layer before being discarded. This expands the surface area of sensitive data processed.
3. A change elsewhere could accidentally emit candidates to logs, traces, or APIs before the Java filter runs.

Pass the metadata filter into SearchRequest so the vector store narrows the candidate set during the search operation itself. The application layer can still re-verify permissions before opening source documents or performing sensitive actions. Metadata filtering is one layer of retrieval-level access control; it does not replace authentication, API authorization, or access policies on the underlying data store.

If a vector store or adapter does not fully support the required filter predicates, never silently run an ACL-free query and return results. Reject the request, choose storage with adequate filtering capabilities, or isolate indexes/collections per tenant when the architecture requires stronger boundaries.

## 6. Loading Sample Data and Running Queries

Create a small dataset to observe the effect of each condition. Keep content reasonably similar so similarity alone is not the sole factor determining results.

Suppose user-42 belongs to tenant-17 and searches category security, language vi:

| Document ID | category | language | visibility | tenant_id | owner_id | Expected Outcome |
|---|---|---|---|---|---|---|
| doc-01 | security | vi | PUBLIC | __GLOBAL__ | __SYSTEM__ | Allow |
| doc-02 | security | vi | TENANT | tenant-17 | user-08 | Allow |
| doc-03 | security | vi | TENANT | tenant-99 | user-12 | Deny |
| doc-04 | security | vi | PRIVATE | tenant-17 | user-42 | Allow |
| doc-05 | security | vi | PRIVATE | tenant-17 | user-77 | Deny |
| doc-06 | security | en | PUBLIC | __GLOBAL__ | __SYSTEM__ | Deny due to language |
| doc-07 | operations | vi | PUBLIC | __GLOBAL__ | __SYSTEM__ | Deny due to category |

The table above shows metadata conditions. In an actual search, results must also satisfy similarity threshold and topK. Therefore, when testing filters, use appropriate content/vector fixtures and thresholds so results excluded by similarity are not confused with results excluded by access permissions.

Example query:

~~~java
SearchPrincipal principal =
    new SearchPrincipal("user-42", "tenant-17");

KnowledgeSearchFilters filters =
    new KnowledgeSearchFilters("security", "vi");

List<Document> results = knowledgeSearchService.search(
    "Data access control policies",
    filters,
    principal
);
~~~

Allowed results may include chunks from doc-01, doc-02, and doc-04 if they meet the similarity threshold. Documents doc-03, doc-05, doc-06, and doc-07 must be excluded by metadata conditions, even if their content closely matches the query.

## 7. Extending Policy with Role Groups

Some knowledge bases grant access by role such as ADMIN, SECURITY_AUDITOR, or KNOWLEDGE_EDITOR. You can add a scalar metadata field required_role for documents with visibility ROLE.

Example:

~~~json
{
  "category": "security",
  "language": "vi",
  "visibility": "ROLE",
  "tenant_id": "tenant-17",
  "owner_id": "__SYSTEM__",
  "required_role": "SECURITY_AUDITOR",
  "document_id": "audit-guide-02",
  "chunk_index": 0
}
~~~

When the principal has a verified list of roles, add a role branch to accessFilter:

~~~java
String[] roleNames = principalRoles.toArray(String[]::new);

var accessFilter = b.or(
    publicAccess,
    b.or(tenantAccess, ownerAccess)
);

if (roleNames.length > 0) {
    var roleAccess = b.and(
        b.and(
            b.eq("visibility", "ROLE"),
            b.eq("tenant_id", principal.tenantId())
        ),
        b.in("required_role", (Object[]) roleNames)
    );

    accessFilter = b.or(accessFilter, roleAccess);
}
~~~

In this extension, principalRoles must come from the server-side authentication/authorization system. Never use a role list sent in the request body. If the user has no roles, omit the role branch from the expression. This avoids generating an empty IN condition whose behavior varies across adapters.

Verify that your vector store supports IN and the corresponding metadata type. Adapters differ in supported operators, data types, and array handling. If role metadata becomes complex, consider normalizing to one record/chunk per authorized group or using a dedicated ACL store to compute effective permissions before building the filter.

## 8. Testing to Prove Filters Work

A unit test checking only that the service calls similaritySearch is not enough to prove the adapter executes metadata filters properly. Combine two testing levels.

### Unit Tests for the Service

Use a mock VectorStore to verify the service builds a SearchRequest with query, topK, threshold, and Filter.Expression. This tests application-layer wiring, not backend filter execution.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class KnowledgeSearchServiceTest {

    @Test
    void sendsQueryWithMetadataFilter() {
        VectorStore vectorStore = org.mockito.Mockito.mock(VectorStore.class);
        when(vectorStore.similaritySearch(any(SearchRequest.class)))
            .thenReturn(List.of());

        KnowledgeSearchService service =
            new KnowledgeSearchService(vectorStore);

        service.search(
            "security policies",
            new KnowledgeSearchFilters("security", "vi"),
            new SearchPrincipal("user-42", "tenant-17")
        );

        ArgumentCaptor<SearchRequest> captor =
            ArgumentCaptor.forClass(SearchRequest.class);

        verify(vectorStore).similaritySearch(captor.capture());

        SearchRequest request = captor.getValue();
        assertEquals("security policies", request.getQuery());
        assertEquals(8, request.getTopK());
        assertNotNull(request.getFilterExpression());
    }
}
~~~

If the Spring AI version you use has getter or API signature differences, adjust the test to your project's pinned dependency API. The goal of this test is to ensure the service always attaches Filter.Expression to SearchRequest.

### Integration Tests with PGvector

To prove category, language, and ACL conditions are enforced in the backend, run integration tests against PostgreSQL with the PGvector extension. Use Testcontainers or a dedicated test PostgreSQL instance with the extension enabled.

Test steps:

1. Initialize the vector store schema and index with dimensions matching EmbeddingModel.
2. Create sample data covering cases doc-01 through doc-07 from the table.
3. Attach complete metadata to every Document/chunk before calling vectorStore.add.
4. Run a query with user-42, tenant-17, category security, and language vi.
5. Verify results contain no documents from tenant-99 and no PRIVATE documents owned by user-77.
6. Switch the principal to a tenant-99 user and verify TENANT results shift to the new tenant.
7. Change category or language and verify corresponding documents are excluded.
8. Re-run with vectors of varying similarity levels to confirm thresholds never alter ACL logic.

With PGvector, Spring AI's generic metadata filter is translated into JSON path query expressions over metadata. Ensure the schema, metadata data types, and adapter configuration align. If you rename schemas/tables or metadata fields, re-verify PGvector configuration and index plans.

## 9. Access Control Test Matrix

Use the following matrix as acceptance criteria for this practice:

| User | Tenant | Document | Outcome |
|---|---|---|---|
| user-42 | tenant-17 | PUBLIC of any tenant | Allow |
| user-42 | tenant-17 | TENANT belonging to tenant-17 | Allow |
| user-42 | tenant-17 | TENANT belonging to tenant-99 | Deny |
| user-42 | tenant-17 | PRIVATE owned by user-42 | Allow |
| user-42 | tenant-17 | PRIVATE owned by user-77 | Deny |
| user-77 | tenant-17 | PRIVATE owned by user-77 | Allow |
| user-77 | tenant-17 | PRIVATE owned by user-42 | Deny |
| user-99 | tenant-99 | TENANT belonging to tenant-99 | Allow |

Beyond the core matrix, include error test cases:

- category not in the supported allowlist.
- unsupported language.
- principal missing userId or tenantId.
- metadata missing visibility or containing an invalid visibility value.
- newly created chunk failing to inherit tenant_id/owner_id.
- vector store not supporting a required filter operator.
- backend failure while executing the filter.
- client sending another organization's tenantId in the request body.

For the last case, the service must ignore the client-supplied tenantId and use the tenantId from the principal. If a valid principal cannot be resolved, the query must fail.

## 10. Common Design Mistakes

**Filtering only by category and language.** These two conditions constrain topic and language, but do not check whether the user is permitted to read the document. ACL conditions must always be present in queries.

**Using tenantId from the request.** Users could swap tenantId to probe another organization's data. The current tenant must come from verified identity and membership checks.

**Attaching ACL only to the parent document.** VectorStore returns chunks. If chunk metadata lacks authorization fields, filtering may fail to enforce permissions.

**Filtering permissions after topK.** Unauthorized documents can fill topK slots and get read into the application layer. Apply filters inside the VectorStore query itself.

**Scoping OR incorrectly.** An expression like category AND language AND public OR tenant may be parsed as (category AND language AND public) OR tenant. Then the tenant branch bypasses category/language. Explicitly group the access expression and combine that group with content conditions via AND.

**Concatenating filter strings from input.** Directly splicing client values into a filter string risks syntax errors and expression-layer injection. Use FilterExpressionBuilder with validated values.

**Treating metadata filters as the sole authorization mechanism.** Every path accessing source documents, raw files, caches, or other APIs must still check permissions. Test the specific adapter's filter support and fail closed if the backend cannot enforce it.

**Failing to sync metadata when ACL changes.** When a document changes tenant, owner, or visibility, metadata across all related chunks must be updated or re-indexed. Updating only the source record leaves the vector store enforcing stale ACLs.

**Sharing an index without adequate tenant boundaries.** Metadata filtering is convenient for shared indexes, yet some systems require per-tenant collections/indexes, database row-level security, or defense in depth. Choose according to isolation requirements and backend capabilities.

## 11. Extension Exercises

After completing the basic example, implement the following extensions:

1. Add a new category and update the allowlist without modifying authorization logic.
2. Add the SECURITY_AUDITOR role and allow only users with this role to retrieve ROLE-visibility documents.
3. Write a test proving a tenant-17 user cannot retrieve TENANT documents belonging to tenant-99.
4. Write a test proving switching language from vi to en changes results without widening ACLs.
5. Simulate a chunk missing tenant_id and determine which ingestion step must reject the data.
6. Swap PGvector for another vector store supporting metadata filtering, then re-run the test matrix to uncover operator or data-type differences.
7. Design an ACL update workflow: identify document_id, locate all related chunks, update metadata, and verify with queries from authorized and unauthorized users.

This practice is complete when queries always combine category, language, and ACL; tenant/user come from the server-side principal; metadata is consistently attached to every chunk; and integration tests prove the backend never returns unauthorized documents.

## Conclusion

Vector queries for multi-tenant knowledge bases must combine semantic similarity with metadata filters. Category and language narrow down relevant content; visibility, tenant_id, and owner_id restrict which documents a user may view. Use FilterExpressionBuilder to construct structured expressions, attach them to SearchRequest before calling VectorStore, and verify behavior with integration tests against the real backend. Whenever ACLs change, update metadata across all chunks so index-level permissions always reflect current policy.

## References

- [Spring AI — Vector Databases and Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI API — SearchRequest](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/SearchRequest.html)
