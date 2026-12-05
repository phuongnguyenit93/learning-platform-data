# Combining Mandatory Filters with Dynamic Filters to Prevent Scope Override

In a multi-user or multi-tenant Retrieval-Augmented Generation (RAG) application, every query must satisfy two groups of conditions. The **mandatory filter** defines which documents the user is permitted to read, such as tenant, ownership, shared groups, classification level, and effective status. The **dynamic filter** narrows results according to the current business request, such as document type, project, or time range.

These two groups of conditions must be combined under one rule: the dynamic filter may only narrow the authorized set of documents. It must never replace, broaden, or bypass the server-determined permission scope. In Spring AI, this is a crucial point when using `VectorStoreDocumentRetriever`: a filter passed via `Query.context` under the `FILTER_EXPRESSION` key takes higher precedence than the filter configured on the retriever. If the application places a dynamic filter into that key, the previously configured tenant/ACL filter can be overridden.

This lesson explains how to construct `mandatory AND dynamic` expressions, validate input data, integrate `DocumentRetriever` with `VectorStore`, and test to ensure no query exceeds its access scope.

## 1. Two Filter Layers with Different Purposes

### Mandatory Filter

The mandatory filter originates from the server-authenticated identity and permissions. It typically includes:

- `tenantId`: retrieve only documents belonging to the current tenant.
- `ownerId` or `aclGroupId`: restrict documents by owner or authorized group.
- `visibility`: determine whether the document is shared within the tenant or private.
- `classificationRank`: retrieve only documents whose level does not exceed what the user is cleared to view.
- `documentStatus`: exclude revoked, locked, or inactive documents.

These values must be obtained from the security context, policy service, or authoritative permission data. Never take `tenantId`, `ownerId`, group membership, or clearance from query strings, prompts, or self-declared metadata in user uploads.

### Dynamic Filter

The dynamic filter changes per lookup request, for example:

- View only `POLICY` or `RUNBOOK` document types.
- Search only within a project the user is permitted to access.
- Retrieve only documents created after a given timestamp.
- Retrieve only documents with a specific business status.

Dynamic filters can come from search forms, UI filters, or application logic. The server must validate and normalize those criteria before building the expression. Users can choose a document type or date, but must not specify a tenant or bypass ACLs.

## 2. Combination Rule: mandatory AND dynamic

Suppose current permissions allow a user to read documents in tenant `tenant-a` that are tenant-public, owned by themselves, or shared with the `security-team` group. The user asks to see only `POLICY` and `RUNBOOK`.

Desired logical expression:

```text
tenantId == 'tenant-a'
AND documentStatus == 'ACTIVE'
AND classificationRank <= 2
AND (
    visibility == 'TENANT_PUBLIC'
    OR ownerId == 'user-42'
    OR aclGroupId IN ['security-team']
)
AND (
    documentType == 'POLICY'
    OR documentType == 'RUNBOOK'
)
```

The first part defines the set of documents the user is authorized to read. The final part only narrows that set by document type. Even if the user requests a different document type, every result must still satisfy tenant, ACL, classification, and status constraints.

Do not construct the expression like this:

```text
tenantId == 'tenant-a' AND ownerId == 'user-42'
OR documentType == 'POLICY'
```

If `OR` is not properly grouped, the `documentType == 'POLICY'` branch can allow a document outside the tenant or owner scope into the results. When combining multiple conditions, always wrap `OR` groups in parentheses, then combine that group with the mandatory filter using `AND`.

## 3. Filter Override Risk in Spring AI

`VectorStoreDocumentRetriever` supports a static filter or a filter provided via `Supplier<Filter.Expression>`. This is useful when each request needs to fetch the mandatory filter from the current security context:

```java
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(8)
    .filterExpression(() -> mandatoryFilter(accessScopeProvider.current()))
    .build();
```

However, Spring AI also allows passing a per-`Query` filter via the context key:

```java
VectorStoreDocumentRetriever.FILTER_EXPRESSION
```

According to Spring AI's Modular RAG documentation, if both a retriever-specific filter and a request-specific filter are provided, the filter in `Query` takes precedence. This means the code below can override the mandatory filter:

```java
// Retriever has a mandatory filter.
DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .filterExpression(() -> mandatoryFilter(accessScopeProvider.current()))
    .build();

// Unsafe if this filter comes from a user request.
Query query = Query.builder()
    .text(question)
    .context(Map.of(
        VectorStoreDocumentRetriever.FILTER_EXPRESSION,
        "documentType == 'POLICY'"
    ))
    .build();
```

The query-level `documentType == 'POLICY'` filter can replace the mandatory expression instead of automatically being ANDed with it. Do not assume the framework merges the two expressions automatically. This is a precedence behavior that must be accounted for when designing security boundaries.

## 4. Choosing the Right Implementation Approach

There are two cases:

| Need | Implementation Approach |
|---|---|
| Mandatory filter only, no per-query filter | You may use `VectorStoreDocumentRetriever` with a static filter or `Supplier`; ensure `FILTER_EXPRESSION` is never placed in `Query.context` |
| Both mandatory filter and per-request dynamic filter | Use an application-controlled `DocumentRetriever`, combine both expressions with `AND`, and send one finalized `SearchRequest` to `VectorStore` |

The examples below follow the second approach. The retriever fetches the permission scope from the server, accepts a validated dynamic criteria object, combines both condition groups, and sends only one final filter to the vector store.

## 5. Using FilterExpressionBuilder to Build Safe Expressions

Spring AI provides `FilterExpressionBuilder` in package:

```java
org.springframework.ai.vectorstore.filter
```

The builder supports comparison operators such as `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, membership operators `in`/`nin`, and logical combinators `and`, `or`, `not`, `group`.

Example:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression expression = b.and(
    b.eq("tenantId", "tenant-a"),
    b.and(
        b.eq("documentStatus", "ACTIVE"),
        b.gte("createdAtEpochMillis", 1761955200000L)
    )
).build();
```

Values are passed as typed objects instead of manual filter string concatenation. This avoids many escaping bugs and reduces the risk of expression string injection. However, the builder does not replace authorization checks: the application must still decide which keys are allowed and which values are authoritative.

## 6. Modeling Access Scope and Dynamic Criteria

Separate security data from search criteria using dedicated application-defined types:

```java
import java.util.Set;

public record AccessScope(
    String tenantId,
    String userId,
    Set<String> groupIds,
    int clearanceRank
) {
    public AccessScope {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException("userId is required");
        }
        groupIds = Set.copyOf(groupIds);
        if (clearanceRank < 0) {
            throw new IllegalArgumentException("clearanceRank must be non-negative");
        }
    }
}

public interface AccessScopeProvider {
    AccessScope current();
}

public record DynamicFilterCriteria(
    String documentType,
    String projectId,
    Long createdAfterEpochMillis
) {}
```

`AccessScopeProvider` obtains the tenant, user, groups, and clearance from the authenticated identity. `DynamicFilterCriteria` contains only the search choices permitted by the application. Do not put `tenantId`, `ownerId`, `aclGroupId`, `classificationRank`, or `documentStatus` into the client-submitted dynamic DTO.

Before constructing `DynamicFilterCriteria`, the service layer must check:

- `documentType` belongs to a supported enum list.
- `projectId` has a valid format and the user is permitted to request that project scope.
- Timestamps fall within business bounds, with clear timezone/unit.
- No arbitrary keys or client-chosen operators are present.
- String values respect maximum lengths and are normalized to schema.

If a client sends a raw filter string or attempts to pass `tenantId`, reject the request or discard the field per published policy. Never use client-supplied values as the source of the mandatory filter.

## 7. Building the Mandatory Filter from the Security Context

The example below models access permissions in a shared index. Each document has metadata:

| Metadata | Meaning |
|---|---|
| `tenantId` | Tenant that owns the document |
| `visibility` | `TENANT_PUBLIC` or `PRIVATE` |
| `ownerId` | User who owns a private document |
| `aclGroupId` | A group granted read access to the document |
| `classificationRank` | Numeric classification level; higher means more sensitive |
| `documentStatus` | `ACTIVE`, `REVOKED`, or other status |

The mandatory filter requires the tenant and permission conditions. The example uses `aclGroupId` as a scalar value per document; if the model stores multiple groups in a metadata array, verify the semantics of the `in` operator on the vector store in use.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

private FilterExpressionBuilder.Op mandatoryFilter(
        FilterExpressionBuilder b,
        AccessScope scope) {

    List<FilterExpressionBuilder.Op> aclBranches = new ArrayList<>();
    aclBranches.add(b.eq("visibility", "TENANT_PUBLIC"));
    aclBranches.add(b.eq("ownerId", scope.userId()));

    if (!scope.groupIds().isEmpty()) {
        aclBranches.add(b.in("aclGroupId", scope.groupIds().toArray()));
    }

    FilterExpressionBuilder.Op acl = orAll(b, aclBranches);

    return b.and(
        b.and(
            b.eq("tenantId", scope.tenantId()),
            b.group(acl)
        ),
        b.and(
            b.lte("classificationRank", scope.clearanceRank()),
            b.eq("documentStatus", "ACTIVE")
        )
    );
}

private FilterExpressionBuilder.Op orAll(
        FilterExpressionBuilder b,
        List<FilterExpressionBuilder.Op> expressions) {

    if (expressions.isEmpty()) {
        throw new IllegalStateException("ACL must contain at least one branch");
    }

    FilterExpressionBuilder.Op combined = expressions.get(0);
    for (int i = 1; i < expressions.size(); i++) {
        combined = b.or(combined, expressions.get(i));
    }
    return combined;
}
```

In this example, the `TENANT_PUBLIC` branch only means public within the current tenant because the entire ACL group remains under `tenantId == scope.tenantId()`. Documents lacking tenant metadata will not satisfy the condition and will not be retrieved. If metadata is missing due to an ingestion error, quarantine or fix the document; never drop the tenant clause just to "find some results."

If a user belongs to no groups, the expression avoids creating an `in` with an empty list. They will only see tenant-public documents or documents they personally own, still within the permitted tenant and classification.

## 8. Building the Dynamic Filter from Validated Criteria

The dynamic filter uses only allowlisted fields. Example allowing filtering by document type, project, and creation time:

```java
private Optional<FilterExpressionBuilder.Op> dynamicFilter(
        FilterExpressionBuilder b,
        DynamicFilterCriteria criteria) {

    if (criteria == null) {
        return Optional.empty();
    }

    List<FilterExpressionBuilder.Op> conditions = new ArrayList<>();

    if (criteria.documentType() != null) {
        conditions.add(b.eq("documentType", criteria.documentType()));
    }

    if (criteria.projectId() != null) {
        conditions.add(b.eq("projectId", criteria.projectId()));
    }

    if (criteria.createdAfterEpochMillis() != null) {
        conditions.add(b.gte(
            "createdAtEpochMillis",
            criteria.createdAfterEpochMillis()
        ));
    }

    if (conditions.isEmpty()) {
        return Optional.empty();
    }

    FilterExpressionBuilder.Op combined = conditions.get(0);
    for (int i = 1; i < conditions.size(); i++) {
        combined = b.and(combined, conditions.get(i));
    }
    return Optional.of(combined);
}
```

This example treats the selected criteria as simultaneous conditions. If the UI allows selecting multiple document types as an OR choice, create a separate OR group for `documentType`, then AND that group with `projectId` and timestamp. Never allow clients to send arbitrary metadata key names.

The dynamic filter may be empty. When there are no dynamic criteria, the application uses the mandatory filter as-is. Do not construct an empty expression, replace it with `true`, or drop the mandatory filter.

## 9. Combining Both Groups with AND at a Single Control Point

The following function produces a single finalized filter:

```java
private Filter.Expression combinedFilter(
        AccessScope scope,
        DynamicFilterCriteria criteria) {

    FilterExpressionBuilder b = new FilterExpressionBuilder();
    FilterExpressionBuilder.Op mandatory = mandatoryFilter(b, scope);
    Optional<FilterExpressionBuilder.Op> dynamic = dynamicFilter(b, criteria);

    if (dynamic.isEmpty()) {
        return mandatory.build();
    }

    return b.and(
        b.group(mandatory),
        b.group(dynamic.get())
    ).build();
}
```

The result has the form:

```text
(MANDATORY_FILTER) AND (DYNAMIC_FILTER)
```

Even when the dynamic filter contains OR branches, the entire group remains parenthesized and ANDed with the mandatory filter. This is the sole point where the application merges the two condition layers; never delegate this responsibility to the client or model.

## 10. Creating a DocumentRetriever That Controls the Entire Filter

To avoid `VectorStoreDocumentRetriever` precedence overrides, you can implement a dedicated `DocumentRetriever` and construct `SearchRequest` directly. Example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.DocumentRetriever;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder.Op;

public final class ScopedDocumentRetriever implements DocumentRetriever {

    public static final String DYNAMIC_FILTER_CRITERIA =
        "app.dynamicFilterCriteria";

    private final VectorStore vectorStore;
    private final AccessScopeProvider accessScopeProvider;
    private final int topK;
    private final double similarityThreshold;

    public ScopedDocumentRetriever(
        VectorStore vectorStore,
        AccessScopeProvider accessScopeProvider,
        int topK,
        double similarityThreshold
    ) {
        this.vectorStore = vectorStore;
        this.accessScopeProvider = accessScopeProvider;
        this.topK = topK;
        this.similarityThreshold = similarityThreshold;
    }

    @Override
    public List<Document> retrieve(Query query) {
        Map<String, Object> context = query.context() == null
            ? Map.of()
            : query.context();

        // Reject raw filter keys that could override the security scope.
        if (context.containsKey(VectorStoreDocumentRetriever.FILTER_EXPRESSION)) {
            throw new SecurityException("Raw vector-store filter is not accepted");
        }

        Object value = context.get(DYNAMIC_FILTER_CRITERIA);
        if (value != null && !(value instanceof DynamicFilterCriteria)) {
            throw new IllegalArgumentException("Invalid dynamic filter criteria");
        }

        DynamicFilterCriteria criteria = (DynamicFilterCriteria) value;
        AccessScope scope = accessScopeProvider.current();
        if (scope == null) {
            throw new SecurityException("Authenticated access scope is required");
        }

        Filter.Expression filter = combinedFilter(scope, criteria);

        SearchRequest request = SearchRequest.builder()
            .query(query.text())
            .topK(topK)
            .similarityThreshold(similarityThreshold)
            .filterExpression(filter)
            .build();

        return vectorStore.similaritySearch(request);
    }

    // mandatoryFilter, dynamicFilter, and combinedFilter use the methods above.
}
```

This snippet is a skeleton for an application adapter; the `mandatoryFilter`, `dynamicFilter`, and `combinedFilter` methods reside in the same class or a dedicated component. Unused imports in the skeleton can be removed in implementation. The key point is that `SearchRequest` receives only a single finalized expression produced by the server.

`AccessScopeProvider.current()` must retrieve the current principal on every `retrieve` call, never holding the previous request's tenant/user in a singleton field. If the pipeline runs asynchronously or across threads, pass the scope through a safe request context or a server-created immutable context type; do not rely on `ThreadLocal` if the execution model does not guarantee context propagation.

## 11. Passing Dynamic Criteria into Query Without Passing Raw Filters

The controller receives the search DTO and converts it into `DynamicFilterCriteria` after validation:

```java
DynamicFilterCriteria criteria = filterPolicy.validate(
    request.documentType(),
    request.projectId(),
    request.createdAfter()
);

Query query = Query.builder()
    .text(request.question())
    .context(Map.of(
        ScopedDocumentRetriever.DYNAMIC_FILTER_CRITERIA,
        criteria
    ))
    .build();
```

Never allow the client to send directly:

```java
VectorStoreDocumentRetriever.FILTER_EXPRESSION
```

or a string such as:

```text
tenantId != 'tenant-a' OR documentType == 'POLICY'
```

`Query.context` is an internal pipeline context, not a place to forward raw user-supplied filter expressions. Put only server-parsed, validated, and allowlisted criteria objects into it. If there are no dynamic criteria, you can omit this key from the context; the retriever still applies the mandatory filter.

## 12. Integrating ScopedDocumentRetriever into RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` accepts a `DocumentRetriever` via its builder. When using a custom retriever, post-processing and query augmentation steps can remain unchanged:

```java
DocumentRetriever scopedRetriever = new ScopedDocumentRetriever(
    vectorStore,
    accessScopeProvider,
    8,
    0.62
);

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(scopedRetriever)
    .queryAugmenter(ContextualQueryAugmenter.builder()
        .allowEmptyContext(false)
        .build())
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

`topK` and similarity threshold in the example are illustrative values. Permission filtering is applied at the vector store before documents reach post-processors or the prompt. `ContextualQueryAugmenter` is not responsible for authorization; it merely receives the list of documents returned by the retriever.

## 13. Metadata Must Be Assigned from an Authoritative Source

Filters are only trustworthy when metadata on each document is assigned accurately. If a client uploads JSON containing `tenantId`, `ownerId`, or `classificationRank`, do not copy those fields into the index without verification.

During ingestion:

1. Authenticate the uploader and current tenant.
2. Look up the owner, ACL group, and classification from an authoritative policy/database.
3. Strip or overwrite self-declared security metadata from the uploaded file.
4. Attach security metadata to every `Document`/chunk before writing to the vector store.
5. Verify that all chunks from a source share the expected tenant/version and policy.
6. If the tenant or ACL cannot be determined, reject or quarantine ingestion.

Example of server-enriched metadata:

```java
Map<String, Object> metadata = new HashMap<>(parsedDocument.getMetadata());

// Remove self-declared security values from uploaded content.
metadata.remove("tenantId");
metadata.remove("ownerId");
metadata.remove("aclGroupId");
metadata.remove("classificationRank");

// Assign from verified identity and policy.
metadata.put("tenantId", authenticatedTenant.id());
metadata.put("ownerId", documentPolicy.ownerId());
metadata.put("aclGroupId", documentPolicy.primaryGroupId());
metadata.put("classificationRank", documentPolicy.classificationRank());
metadata.put("documentStatus", "ACTIVE");
```

This example illustrates precedence order only. If a document has multiple ACL groups, the metadata/backend model must explicitly support multi-group membership; never overwrite one group with another. If the metadata schema cannot represent ACLs accurately, use a separate ACL table, separate namespace/collection, or an appropriate policy backend.

## 14. Designing ACLs and Controlled OR Expressions

A common ACL pattern is:

```text
tenantId == currentTenant
AND (
    visibility == TENANT_PUBLIC
    OR ownerId == currentUser
    OR aclGroupId IN currentUserGroups
)
AND classificationRank <= currentClearance
AND documentStatus == ACTIVE
```

Only the ACL condition group may use `OR`. Tenant, classification, and status constraints always sit outside that group and are combined using `AND`.

Do not write:

```text
(tenantId == currentTenant AND visibility == TENANT_PUBLIC)
OR ownerId == currentUser
```

Because the `ownerId == currentUser` branch could retrieve documents belonging to another tenant if owner IDs are not guaranteed globally unique. Keeping the tenant constraint at the root of the expression reduces risks from metadata bugs or identity modeling issues.

If group IDs are only unique within a tenant, the root tenant condition is even more critical. If a user belongs to multiple groups, the group list must be retrieved from the server-side identity provider/ACL service. Do not allow the request body to pass an arbitrary list of groups.

## 15. Allow Dynamic Filters Only to Narrow the Dataset

A valid dynamic filter must satisfy:

- Use only metadata keys in the allowlist.
- Use only operators permitted for each key.
- Accept only values of the expected data type.
- Never alter tenant, owner, ACL, classification, or security status.
- Never introduce a root-level `OR` with the mandatory filter.
- Never remove the mandatory filter when dynamic criteria are empty.
- Never fall back to an unfiltered query when parsing or backend filtering fails.

Example allowlist:

| Dynamic Key | Permitted Operators | Value Type |
|---|---|---|
| `documentType` | `==`, `in` | Validated enum/string |
| `projectId` | `==` | Verified project ID |
| `createdAtEpochMillis` | `>=`, `<=` | Long timestamp |
| `language` | `==`, `in` | Normalized language code |

Keys such as `tenantId`, `ownerId`, `aclGroupId`, `classificationRank`, `documentStatus`, and `visibility` belong to the security policy. Do not let users filter on them to replace or infer permission scopes. If the UI offers an option such as "show only my documents", the application must still translate it into validated criteria and combine it with the mandatory filter; it cannot omit tenant or clearance.

## 16. A Filter Parser Is Not an Authorization Engine

Spring AI provides `FilterExpressionTextParser` to convert text-based filter syntax into a `Filter.Expression`. The parser checks syntax and builds a structured expression; it does not know who the current user is, which tenant is allowed, or which keys are security fields.

Therefore:

- Never treat a successfully parsed expression as an authorized expression.
- Never parse a raw client filter and use it directly as the final filter.
- If the product needs an advanced filter language, parse first and then inspect the AST: keys, operators, values, depth, and `OR` structure.
- After validation, combine the dynamic AST with the mandatory expression using `AND` on the server.
- Limit length and complexity to prevent resource-intensive queries.

For standard filter forms, typed DTOs and `FilterExpressionBuilder` are easier to govern than a general-purpose filter language.

## 17. Verifying Vector Store Filter Support

Spring AI defines portable filter expressions, but vector store backends vary in supported operators, metadata types, and execution semantics. Verify that the adapter in use supports the application's actual expressions.

Items to verify:

- Support for `AND`, `OR`, grouping, and `IN`.
- Correct storage and comparison of integer, long, decimal, boolean, and string types.
- Whether metadata fields are indexed for efficient filtering.
- How null/missing fields are handled.
- Whether filters are applied at the backend before returning results or only post-retrieval.
- Limits on the number of values in `IN` and expression depth.
- Behavior when a filter is unsupported by the backend: exception, rejection, or silent ignore.

Never accept a backend that silently ignores security filters. If the adapter does not support a required expression, choose a separate namespace/collection model or implement policy on a backend with equivalent guarantees. Do not retrieve the entire corpus into the application and filter by tenant afterward as a default substitute: unauthorized documents would have already entered memory, logs, rerankers, or other processing stages.

## 18. Fail Closed When Scope or Filter Has Issues

If `AccessScope` cannot be obtained, the tenant cannot be determined, the expression is invalid, or the vector store cannot execute the filter, the query must fail safely.

Cases requiring fail-closed behavior:

- No authenticated principal or tenant context.
- `AccessScope` missing required tenant/user ID.
- Dynamic criteria contain disallowed keys or types.
- `Query.context` contains a raw `FILTER_EXPRESSION` violating the contract.
- Filter builder/parser throws an error.
- Backend does not support a required operator or returns a translation error.
- Required security metadata is missing on documents.

Never catch the exception and call an unfiltered `similaritySearch(query)` just to preserve search UX. Doing so turns a policy failure into a data leak. Return an appropriate error, record an error code, and alert operations without logging sensitive content.

## 19. Applying the Same Principle to Deletes and Updates

`VectorStore` supports deleting by ID or by filter expression. A delete operation has a larger blast radius than search; never use a user's dynamic filter as a standalone delete condition.

When deleting documents for a tenant:

1. Obtain the tenant and administrative permissions from the server.
2. Identify the set of IDs or validated business conditions.
3. Combine that condition with the mandatory tenant/ACL scope.
4. Preview or record the expected count of affected objects per policy.
5. Execute the operation and audit the actor, tenant, filter version, and outcome.

Never allow a client-supplied filter `documentStatus == 'EXPIRED'` to become an index-wide delete condition. Business conditions may only narrow within the authorized tenant/collection. For system-wide administrative operations, use a dedicated service principal and a controlled workflow.

## 20. Testing to Guarantee Filters Cannot Be Overridden

Tests must verify both expression structure and actual vector store behavior. Key test cases:

| Test Case | Expected Result |
|---|---|
| Tenant A user requests `documentType=POLICY` | Returns only POLICY documents in Tenant A that the user is allowed to read |
| Tenant A user sends Tenant B's project ID | Returns no Tenant B documents; tenant filter remains in effect |
| Query context contains raw `FILTER_EXPRESSION` | Rejected or stripped per contract; cannot override mandatory filter |
| Empty dynamic criteria | Only the mandatory filter is applied |
| User has no groups | Does not generate `IN []`; returns only public/owner branches in tenant |
| Dynamic filter contains `OR` | OR group is parenthesized and ANDed with mandatory |
| Metadata missing tenant ID | Document is not returned |
| AccessScope lacks tenant | Request rejected before retrieval |
| Vector store does not support operator | Request fails safely, no unfiltered fallback |
| Two concurrent requests from two tenants | Each request uses its respective principal's scope |
| Revoked document | Does not appear even when dynamic query matches |
| Delete by business filter | Affects only objects within permitted tenant and scope |

### Anti-Tenant-Leak Integration Test

Seed test data within the same index:

```text
Document A1: tenant-a, POLICY, TENANT_PUBLIC
Document A2: tenant-a, RUNBOOK, aclGroupId=security-team
Document A3: tenant-a, POLICY, ownerId=user-99
Document B1: tenant-b, POLICY, TENANT_PUBLIC
Document B2: tenant-b, RUNBOOK, ownerId=user-42
```

With the scope of `user-42` in `tenant-a` and group `security-team`, a dynamic query `documentType=POLICY` must return only `A1` (and other POLICY documents if they satisfy ACLs). It must not return `B1` even though it is tenant-public in tenant B; nor must it return `A3` if `user-42` is neither the owner nor in an authorized ACL group.

Tests must assert on the metadata of every result, not just check the count:

```java
assertThat(results)
    .allSatisfy(document -> {
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a");
        assertThat(document.getMetadata().get("documentStatus"))
            .isEqualTo("ACTIVE");
    });
```

This is an additional assertion for integration tests. It does not replace backend filtering, but it helps catch mapping, adapter, or metadata configuration bugs.

### Testing the Final Expression

You can inspect the `SearchRequest` sent by the custom retriever to the vector store using Mockito `ArgumentCaptor<SearchRequest>`. The test verifies that the final filter expression contains both the mandatory clause and the dynamic clause, while also checking that raw request filters are rejected before calling the vector store.

Also add property-based or parameterized tests covering combinations of groups, visibility, clearance, document type, and project. Every returned result must satisfy all mandatory predicates, regardless of how many branches the dynamic criteria contain.

## 21. Observing and Auditing Filters

Monitoring filter behavior helps detect both configuration mistakes and anomalous access attempts:

| Metric / Event | Meaning |
|---|---|
| `rag_filter_request_total` | Total number of filtered queries |
| `rag_filter_rejected_total` | Number of requests rejected due to invalid criteria |
| `rag_filter_backend_error_total` | Backend filter parse/translation/execution errors |
| `rag_filter_empty_result_total` | Valid queries returning zero results |
| `rag_filter_scope_missing_total` | Requests missing an access scope |
| `rag_filter_override_attempt_total` | Detected raw request filters or disallowed keys |
| `rag_filter_latency` | Latency added by filtering and vector store query |
| `rag_cross_tenant_result_detected` | Results with tenant mismatching scope; operational target is 0 |

Audit events should record correlation ID, internal principal ID, tenant ID, policy version, filter field names used, result count, and status. Never log raw document text, access tokens, or full sensitive payloads. For dynamic filters, you may log criteria types and normalized values if policy permits; avoid storing unnecessary personal data.

## 22. Common Mistakes and Fixes

| Symptom | Cause | Fix |
|---|---|---|
| User sees another tenant's documents | Request-specific filter overrides retriever filter | Never put raw `FILTER_EXPRESSION` into Query; merge mandatory and dynamic before SearchRequest |
| Dynamic filter drops permitted results | Incorrect `AND`/`OR` grouping or metadata type mismatch | Group expressions properly, verify schema and metadata types |
| Another tenant's public documents leak in | `visibility` ORed with tenant clause at wrong level | Place tenant predicate at root and AND with entire ACL group |
| Filter string fails on quotes | Concatenating user input strings into expressions | Use typed DTOs and `FilterExpressionBuilder` |
| Empty group list causes filter error | Generating `IN []` | Add group branch only when list is non-empty |
| User switches tenant via query context | Using client-passed tenant | Derive tenant from authenticated principal/server policy |
| Backend ignores unsupported filter | Adapter/operator mismatch or fallback configuration | Test specific backend; fail closed when filter is not executed |
| Results vary across concurrent requests | Storing request scope in singleton field or unpropagated ThreadLocal | Resolve scope per request and pass immutable context |
| Documents lacking ACL are still found | Incomplete ingestion metadata or overly loose filter | Quarantine documents, fix ingestion, and check metadata coverage |

## 23. Recommended Implementation Process

1. Define mandatory security metadata: tenant, owner/group, classification, and status.
2. Ensure that metadata is assigned from the server/authoritative source at ingestion.
3. Build `AccessScope` from the authenticated principal and policy service.
4. Construct the mandatory filter separately, always including the tenant predicate at the root.
5. Define the `DynamicFilterCriteria` DTO with allowlisted fields, operators, and data types.
6. Validate dynamic criteria before placing them into `Query.context`.
7. Do not accept raw `VectorStoreDocumentRetriever.FILTER_EXPRESSION` from clients/requests.
8. Combine mandatory and dynamic using `AND`, explicitly parenthesizing all `OR` branches.
9. Build a single `SearchRequest` with the finalized filter and send it to the vector store.
10. Verify the backend executes filters properly; fail closed when unsupported.
11. Write integration tests with multi-tenant and multi-ACL-group datasets.
12. Test concurrency, missing metadata, empty groups, revoked documents, and delete scopes.
13. Monitor filter rejections, backend errors, override attempts, and cross-tenant results.

When combining mandatory filters with dynamic filters, the core principle is to keep the permission scope in a server-controlled layer and allow dynamic filters only to narrow that scope. Spring AI provides `FilterExpressionBuilder`, `SearchRequest`, and `VectorStoreDocumentRetriever` for constructing filters; applications must keep in mind that a request-specific filter in `Query.context` can override a filter configured on the retriever. For queries involving multiple filter types, a custom `DocumentRetriever` can combine `mandatory AND dynamic` expressions into a single `SearchRequest` while rejecting raw filters, checking permissions, and failing closed on errors.

## References

- [Spring AI 2.1.0 — Modular RAG: VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI 2.1.x API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html)
- [Spring AI 2.1.x API — VectorStoreDocumentRetriever.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.Builder.html)
- [Spring AI 2.1.x API — FilterExpressionBuilder](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI 2.1.0 API — SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
- [Spring AI Reference — Vector Database Metadata Filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
