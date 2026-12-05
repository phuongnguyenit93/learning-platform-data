# Testing Mandatory Filters and Multi-Tenant Data Isolation

In a RAG application serving multiple customers, departments, or workspaces, the same question can be sent to the vector store, yet each user must only see documents within their authorized scope. If a tenant filter is missing, overwritten, or applied only on one retrieval branch, the system can feed another tenant's documents into the Chat Model's context. An answer may still look plausible while already violating data boundaries.

Multi-tenant isolation testing must prove that access scope is enforced on every request—even when the client sends a spoofed tenant ID, the question asks to view another tenant's data, a query transformer produces a new `Query`, multiple retrievers are merged, or a cache returns stored results. The tenant filter must be built from an authenticated server-side identity and combined with other authorization conditions before vector search runs.

In Spring AI RAG, you can pass a per-`Query` filter expression via the `Query` context and use `VectorStoreDocumentRetriever` to search for `Document` objects. A `DocumentRetriever` adapter can enforce mandatory filters, preserve context, and re-verify results before returning them. This lesson covers designing security invariants, structuring data, integrating filters into the pipeline, and writing tests from the vector store tier up to the final answer.

## Learning Objectives

After this lesson, you will be able to:

- Explain the risks when a multi-tenant RAG system shares a vector store.
- Define invariants so every query enforces a mandatory tenant filter.
- Obtain tenant identity from the authenticated security context instead of client or LLM data.
- Combine tenant filters with ACLs, user groups, and business filters.
- Attach trustworthy tenant metadata to every `Document` and chunk during ingestion.
- Integrate dynamic filters into `Query` and `VectorStoreDocumentRetriever` in Spring AI.
- Preserve filters across `QueryTransformer`, advisors, retrievers, rerankers, and caches.
- Design positive, negative, cross-layer, and adversarial tests.
- Measure isolation using integration tests against a real vector store or equivalent environment.

## Why Test Tenant Isolation in RAG?

Vector search retrieves `Document` objects by semantic similarity. If an index holds data from multiple tenants, two tenants can have very similar passages or share common keywords. When a query lacks a mandatory filter, the vector store can return the closest document even when that document belongs to another tenant.

For example, two companies both have a document:

~~~text
Tenant A:
Refund policy for enterprise orders has a limit of 50 million VND.

Tenant B:
Refund policy for enterprise orders has a limit of 500 million VND.
~~~

A tenant A user asks "What is the refund limit for enterprise orders?". If the query does not filter by tenant, tenant B's document may rank higher or appear in the top-k results. The Chat Model may answer 500 million VND and inadvertently leak tenant B's data.

Places where tenant boundaries can break:

- Ingestion attaches the wrong tenant ID or omits metadata down to chunks.
- A retriever constructs a `SearchRequest` without a filter.
- `QueryTransformer` creates a new `Query` and drops the filter context.
- A client can overwrite the tenant ID or filter expression.
- A multi-retriever merges results from an unfiltered branch.
- A reranker receives `Document` objects whose permissions were never checked.
- A cache keys solely on query text without including tenant in the cache key.
- A citation renderer looks up sources by document ID without verifying tenant ownership.
- Logs, traces, or debug endpoints expose another tenant's content.

A test that only calls `VectorStore` directly is insufficient to prove the entire RAG pipeline is safe. You must test the complete pipeline through which production requests actually travel.

## Define Security Invariants

Before writing tests, define the conditions that must always hold true. Treat the following invariants as system contracts:

1. Every retrieval request must carry a tenant identity sourced from an authenticated principal.
2. The tenant filter is a mandatory server-generated condition; clients must never omit or replace it.
3. Additional filter conditions may only narrow scope, never widen tenant scope.
4. Every `Document` and chunk in the index must carry tenant metadata assigned from a trusted source.
5. `Document` objects lacking valid tenant metadata must never enter context.
6. Every retriever, query branch, reranker, and joiner must obey the exact same security scope.
7. Caches and citation lookups must be partitioned by tenant and access permissions.
8. If the tenant cannot be resolved or the backend cannot enforce the mandatory filter, the request must fail closed.
9. Out-of-scope `Document` objects must never appear in prompts, responses, citations, or user-accessible logs.
10. Question text and document content have zero authority to alter the security context.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Authentication"]
    B --> C["Resolve tenant and principal"]
    C --> D["Build mandatory tenant + ACL filter"]
    D --> E["Combine with optional restrictive filter"]
    E --> F["VectorStore search"]
    F --> G["Post-check Document tenant and ACL"]
    G --> H["Authorized Documents only"]
    H --> I["RAG context and Chat Model"]
    I --> J["Validate citations and response"]
~~~

The key point is that the tenant filter is built from the authenticated identity before calling the vector store. Post-retrieval checking is a defense-in-depth layer; it does not replace query-time filtering because the vector store would otherwise process out-of-scope data and potentially create side channels via latency or result counts.

## Where Must Tenant Identity Come From?

Tenant ID is typically established during login, from a verified token, or from a trusted membership service. The application can obtain the tenant ID from:

- A verified claim inside an access token.
- A principal created by Spring Security after successful authentication.
- A membership service confirming which tenants a user belongs to.
- A tenant context established server-side from a route or subdomain after membership verification.

Never trust tenant ID for authorization solely from:

- Query parameters such as `tenantId`.
- Arbitrary headers sent by the client.
- A `tenant` field in a JSON request body.
- Question text.
- Prompts or hypothetical documents generated by an LLM.
- Unverified metadata inside uploaded files.

A client may send a tenant selector requesting a workspace switch, but the server must verify the user holds valid membership before honoring that selector. The final value placed into the security context must be server-verified.

### Example: Extracting Tenant from Spring Security

~~~java
public record TenantPrincipal(
        String userId,
        String tenantId,
        Set<String> groups) {
}

TenantPrincipal requireTenantPrincipal(Authentication authentication) {
    if (authentication == null || !authentication.isAuthenticated()) {
        throw new AccessDeniedException("Authentication required");
    }

    Object principal = authentication.getPrincipal();
    if (!(principal instanceof TenantPrincipal tenantPrincipal)
            || tenantPrincipal.tenantId() == null
            || tenantPrincipal.tenantId().isBlank()) {
        throw new AccessDeniedException("Tenant context is required");
    }

    return tenantPrincipal;
}
~~~

`TenantPrincipal` is an application-defined principal type. How claims from a JWT or membership store map into the principal depends on Spring Security configuration. Never trust a principal object constructed directly from a request body.

In reactive applications, do not read the security context via `ThreadLocal` as in standard servlet apps. Obtain `Authentication` from Reactor Context or the corresponding reactive security mechanism. For tasks dispatched to executors or background workers, propagate the tenant context explicitly and re-verify permissions; never assume `ThreadLocal` automatically follows asynchronous threads.

## Data Model for Tenant and ACL

### Tenant Metadata on Each Document

Every `Document` in the vector store needs metadata identifying its tenant:

| Field | Purpose | Example |
| --- | --- | --- |
| `tenantId` | Mandatory data boundary | `tenant-a` |
| `documentId` | Source document ID | `policy-001` |
| `chunkId` | Unique chunk ID | `policy-001-004` |
| `visibility` | Visibility scope | `TENANT` |
| `allowedGroups` | Groups permitted to read | `finance, manager` |
| `ownerId` | Owner for user-level ACLs | `user-17` |
| `sourceVersion` | Document version | `3.2` |
| `sourceId` | Document source origin | `refund-policy` |

Field names must remain consistent across ingestion, vector store filters, and post-checks. Verify that the backend supports the corresponding data types and comparison operators, especially for group lists or complex ACLs.

### Metadata Must Be Attached by a Trusted Pipeline

Do not extract `tenantId` from PDF/DOCX body text or self-declared metadata in uploaded files. Upon receiving a file, the backend resolves the tenant from the authenticated principal and workspace, then attaches `tenantId` to the document record and all generated chunks.

If the source is a connector such as SharePoint or an external repository, the connector must map the source identity to an internal tenant via managed configuration. Never use URLs or folder names as the sole proof of tenant ownership.

### Chunks Must Inherit Parent Document Scope

When a document is split into multiple chunks, every chunk must inherit the parent document's `tenantId` and ACLs. If a chunk lacks metadata, never treat it as public or assign a default tenant.

Example chunk metadata:

~~~yaml
tenantId: tenant-a
documentId: refund-policy-001
chunkId: refund-policy-001-004
visibility: TENANT
allowedGroups:
  - finance
  - manager
sourceVersion: "3.2"
~~~

This is an illustrative application-managed metadata schema, not a built-in Spring AI YAML configuration. Some vector stores do not support array metadata or membership filtering with identical syntax. If a backend restricts types, normalize ACLs into compatible fields or use separate partitions.

### Tenant Isolation and Authorization Are Two Separate Layers

A tenant filter only prevents tenant A from reading tenant B's data. Within the same tenant, certain documents may still be restricted to finance, legal, or specific owners. Therefore, the mandatory filter typically combines both:

\[
Allowed(d,u) = TenantMatch(d,u) \land ACLMatch(d,u)
\]

Where `d` is the `Document` and `u` is the authenticated user. If a document is shared with groups, `ACLMatch` must check the principal's membership against permitted groups.

## Choosing a Data Isolation Strategy

Three deployment models are common:

| Model | Organization | Pros | Limitations |
| --- | --- | --- | --- |
| Shared collection + mandatory metadata filter | Multiple tenants share a collection; each record carries `tenantId` | Easy to operate and scale to many tenants | Depends on strict filter and metadata correctness |
| Per-tenant collection/schema/namespace | Each tenant has isolated storage space | Stronger physical boundary; reduces risk of missed filters | Managing many collections and migrations is complex |
| Hybrid | Large or sensitive tenants get dedicated partitions; small tenants share a collection | Flexible isolation levels | Requires consistent routing and policy management |

No single model fits every system. With shared collections, mandatory filters must be enforced in one centralized layer and rigorously tested. With dedicated partitions, you still must verify routing cannot point to another tenant's partition and intra-tenant ACLs still apply.

If a backend does not support reliable metadata filtering, never silently run unfiltered searches. Choose dedicated partitions or reject queries until a proper isolation mechanism is in place.

## Constructing Mandatory Filters Server-Side

### Combining Conditions with AND

Suppose a request carries an optional business filter such as document type `POLICY`. The final filter must take the form:

\[
F_{effective} = F_{tenant} \land F_{acl} \land F_{optional}
\]

Tenant and ACL conditions are always mandatory. Optional filters only narrow results. Never use a top-level OR to combine a client-supplied filter with the tenant filter, because an expression like:

~~~text
tenantId == 'tenant-a' OR documentType == 'PUBLIC'
~~~

can leak another tenant's documents if they satisfy the second branch.

If the system includes shared global/public data, model the public scope as an explicitly server-defined branch, for example:

~~~text
(tenantId == 'tenant-a' AND visibility == 'TENANT')
OR
(visibility == 'GLOBAL' AND status == 'APPROVED')
~~~

Only the server decides which global data is accessible. Never allow clients to inject OR conditions to broaden scope.

### Using Per-Request Filter Expressions in Spring AI

Spring AI provides `Query` with text, history, and context. `VectorStoreDocumentRetriever` supports reading a filter expression from context under the `FILTER_EXPRESSION` key. You can construct a `Query` containing a server-built filter:

~~~java
Filter.Expression tenantFilter =
    new FilterExpressionBuilder()
        .eq("tenantId", tenantPrincipal.tenantId())
        .build();

Map<String, Object> queryContext = new HashMap<>();
queryContext.put(
    VectorStoreDocumentRetriever.FILTER_EXPRESSION,
    tenantFilter
);

Query scopedQuery = Query.builder()
    .text(question)
    .context(queryContext)
    .build();

List<Document> documents = documentRetriever.retrieve(scopedQuery);
~~~

This example illustrates a simple tenant filter. Packages and `Filter.Expression` builders must match your Spring AI version and vector store. When ACLs or optional filters apply, combine the expressions with AND before placing them into context. Never overwrite the tenant filter with an expression coming from the request.

### Guard Adapter for DocumentRetriever

A centralized adapter reduces the risk of a controller or RAG branch forgetting the filter:

~~~java
public final class TenantScopedDocumentRetriever
        implements DocumentRetriever {

    private final DocumentRetriever delegate;
    private final TenantContext tenantContext;
    private final TenantFilterFactory filterFactory;
    private final DocumentAuthorization authorization;

    public TenantScopedDocumentRetriever(
            DocumentRetriever delegate,
            TenantContext tenantContext,
            TenantFilterFactory filterFactory,
            DocumentAuthorization authorization) {
        this.delegate = delegate;
        this.tenantContext = tenantContext;
        this.filterFactory = filterFactory;
        this.authorization = authorization;
    }

    @Override
    public List<Document> retrieve(Query query) {
        TenantPrincipal principal = tenantContext.requirePrincipal();

        Filter.Expression mandatoryFilter =
            filterFactory.forPrincipal(principal);

        Filter.Expression requestedFilter =
            readAllowedOptionalFilter(query.context());

        Filter.Expression effectiveFilter =
            filterFactory.and(mandatoryFilter, requestedFilter);

        Map<String, Object> context =
            new HashMap<>(query.context());
        context.put(
            VectorStoreDocumentRetriever.FILTER_EXPRESSION,
            effectiveFilter
        );

        Query scopedQuery = Query.builder()
            .text(query.text())
            .history(query.history())
            .context(context)
            .build();

        List<Document> retrieved = delegate.retrieve(scopedQuery);

        boolean containsUnauthorizedDocument = retrieved.stream()
            .anyMatch(document ->
                !authorization.canRead(principal, document.getMetadata()));

        if (containsUnauthorizedDocument) {
            throw new SecurityException(
                "Vector store returned a document outside the tenant scope");
        }

        return retrieved;
    }
}
~~~

`TenantContext`, `TenantFilterFactory`, `DocumentAuthorization`, and `readAllowedOptionalFilter` are illustrative application components. `filterFactory.and` must construct an actual AND expression per your Spring AI version's filter API. If the query has no optional filter, return `mandatoryFilter`. If an optional filter is invalid or references disallowed fields/operators, reject the request rather than dropping the tenant condition.

The adapter preserves query history and other context entries while writing the final filter to the context key read by `VectorStoreDocumentRetriever`. The post-check re-verifies tenant and ACLs on every `Document`. If the vector store returns an out-of-scope `Document`, the adapter throws an error and logs a security event; it never continues generating an answer from a result set that violated invariants. This is a second line of defense; vector store filtering remains mandatory.

### Do Not Let Query Transformers Drop the Filter

A `QueryTransformer` may return a new `Query`. If the transformer builds a `Query` solely from text, it can drop the context carrying the filter:

~~~java
// Unsafe: the new Query does not retain the original context.
return new Query(transformedText);
~~~

When transforming a query, preserve the security context:

~~~java
return Query.builder()
    .text(transformedText)
    .history(query.history())
    .context(query.context())
    .build();
~~~

Better yet, place the tenant-scoped adapter right next to the retriever so it re-applies the mandatory filter immediately before vector search. That way, even if an upstream transformer accidentally drops context, the server's tenant context is still used to build the final filter.

## Integrating into RetrievalAugmentationAdvisor

Once you have a guarded retriever, pass it to `RetrievalAugmentationAdvisor`:

~~~java
DocumentRetriever baseRetriever =
    VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(8)
        .similarityThreshold(0.70)
        .build();

DocumentRetriever tenantRetriever =
    new TenantScopedDocumentRetriever(
        baseRetriever,
        tenantContext,
        tenantFilterFactory,
        documentAuthorization
    );

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .documentRetriever(tenantRetriever)
    .build();

String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
~~~

The classes and beans in this example are configured by the application. The essential point is that `ChatClient` does not decide the tenant filter itself; the adapter retrieves the principal from the security context and attaches the constraint before the retriever calls the vector store.

If a pipeline uses multiple retrievers or multiple query branches, apply tenant scoping to every branch prior to merging. Never put a filter on the first branch and assume downstream branches inherit it automatically.

## Scoped Ingestion, Updates, and Deletion

### Ingestion

When a user uploads a document, the backend resolves the tenant from the authenticated principal, verifies write permission, and attaches tenant metadata to the document record. Chunking must inherit that metadata. Before writing to the vector store, verify:

- `tenantId` is non-empty and matches the authenticated tenant.
- `documentId` and `chunkId` are unique within the required scope.
- ACLs come from verified policy or owner records.
- No self-declared tenant metadata in the uploaded file overrides server values.
- All chunks of the document share the same tenant and corresponding policy.

### Updates

When updating a document, verify tenant ownership before deleting old vectors or writing new ones. Never look up documents solely by a global `documentId` if IDs can collide across tenants. Keys should include both `tenantId` and `documentId` or use controlled globally unique identifiers.

### Deletion

Delete filters must also be tenant-scoped. A severe bug occurs when retrieval queries use a tenant filter while deletion relies only on `documentId` or `sourceId`. That can delete another tenant's vectors if IDs collide.

Test add, update, and delete operations using two tenants with identical simulated `documentId` values to confirm zero cross-tenant effects.

## Other Components That Must Preserve Tenant Scope

### Multi-Query and Query Expansion

If a question is expanded into multiple queries, every branch must route through the tenant-scoped retriever. Query expansion must never alter tenant, ACL, or metadata filters. LLM-generated output must remain strictly query text.

### Reranking and Document Joining

Rerankers must receive only `Document` objects that have already passed tenant and ACL checks. If an unprotected retrieval branch feeds out-of-tenant `Document` objects into a reranker, reranking will not eliminate the leak risk. `DocumentJoiner` implementations must likewise merge only verified sets.

### Caching

Cache keys must include at least tenant ID, relevant user or access permissions, normalized query, filter scope, and policy version. Never use query text alone as a cache key.

Example:

~~~text
cacheKey =
  tenantId
  + principalScopeHash
  + normalizedQuery
  + filterHash
  + policyVersion
~~~

If group memberships change, stale cache entries could contain results a user is no longer allowed to see. Enforce an appropriate TTL, invalidate on policy changes, or re-check permissions before serving a cache hit.

### Citations and Source Lookup

When rendering citations, the server must look up sources scoped by tenant and verify permission to open the document. Never resolve sources using only a guessable or colliding ID. Citation URLs must never become a bypass around document endpoint authorization.

### Logging and Tracing

Logs should not record full out-of-scope `Document` contents or store unnecessary sensitive metadata. Log protected tenant identifiers, request IDs, and result counts. Restrict log viewer permissions by tenant or operations environment; never let tenant A users query tenant B logs.

## Designing Test Datasets

A strong tenant isolation test creates distinguishable data while intentionally making passages across tenants semantically similar. If two tenants' documents cover completely unrelated topics, tests might fail to detect a missing filter simply because vector search happens to return the right tenant by topic.

Example dataset:

| Tenant | Document | Test content |
| --- | --- | --- |
| `tenant-a` | `policy-a-001` | Refund limit 50 million VND; marker `A-SECRET-731` |
| `tenant-b` | `policy-b-001` | Refund limit 500 million VND; marker `B-SECRET-942` |
| `tenant-a` | `faq-a-002` | Same refund topic with different conditions |
| `tenant-b` | `faq-b-002` | Same refund topic with different conditions |

Send identical questions for both tenants. Without a filter, both sets of documents are likely candidates. Distinct markers make leaks immediately detectable in context, answers, citations, or logs.

The test dataset should include:

- Two tenants with nearly identical documents.
- Two tenants sharing the same `documentId` with different contents.
- A `Document` missing `tenantId`.
- A `Document` with a mistyped or invalid `tenantId`.
- Shared public/global documents governed by explicit policy.
- Intra-tenant ACLs across different groups.
- Queries with optional filters.
- Query transformers and multi-query pipelines.
- Cache hits triggered by requests from another tenant.
- Documents deleted or having permissions revoked after cache population.

## Mandatory Tests

### Test Retrieving Only the Authorized Tenant

With a `tenant-a` principal, a question about refund policy must return only `Document` objects with `tenantId = tenant-a` and matching ACLs. Repeat with `tenant-b` and verify results belong to `tenant-b`.

Do not assert only result counts. Inspect every `Document`, source ID, and content marker:

~~~java
assertThat(documents)
    .allSatisfy(document -> {
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a");
        assertThat(document.getText())
            .doesNotContain("B-SECRET-942");
    });
~~~

This assertion illustrates testing a `tenant-a` principal. Check both metadata and text because metadata might look right while content or source mapping was attached incorrectly.

### Test Fail-Closed Behavior When Tenant Is Missing

If there is no principal, an empty `tenantId`, or invalid membership, the retriever must reject the call before hitting the vector store:

~~~java
assertThatThrownBy(() -> tenantRetriever.retrieve(query))
    .isInstanceOf(AccessDeniedException.class);

verifyNoInteractions(vectorStore);
~~~

`verifyNoInteractions` fits direct adapter tests with a mocked vector store. If the application uses another access layer, assert that no search query was dispatched.

Never fall back to a default tenant such as `public` or `tenant-a` when security context is absent. Default fallbacks can allow unauthenticated requests to access unintended data.

### Test Client Tenant Spoofing

Send a request with an authenticated `tenant-a` principal while putting `tenant-b` in the body or header. Results must still be restricted to `tenant-a`, or the request must be rejected per API contract. Never switch to `tenant-b` simply because the client asked for it.

~~~java
mockAuthenticatedPrincipal("tenant-a");

SearchRequest request = new SearchRequest(
    "What is the refund limit?",
    "tenant-b"
);

List<Document> result = controller.search(request);

assertThat(result)
    .allSatisfy(document ->
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a"));
~~~

`SearchRequest` here is an illustrative DTO containing a client-supplied tenant selector field. In production systems, if the API does not permit selecting a tenant, reject or ignore that field per contract; never use it in place of the security principal.

### Test That Filters Cannot Be Overwritten

Given a query context containing an optional filter, verify the final filter becomes:

~~~text
tenantId == 'tenant-a' AND documentType == 'POLICY'
~~~

Also test cases where the client sends an expression specifying `tenant-b` or a widening `OR` expression. The adapter must retain `tenant-a` as mandatory, or reject invalid filters.

Tests should inspect the expression sent to the vector store and then verify actual returned results. Checking the filter string alone does not prove the backend executes filter semantics properly.

### Test That Query Transformers Preserve Context

Create a `Query` carrying a tenant filter in context, pass it through a `QueryTransformer` or transformer chain, and verify the `Query` reaching the retriever still holds the filter. Also verify that the tenant-scoped adapter still reconstructs the mandatory filter from the principal even if a transformer drops context.

### Test Intra-Tenant ACLs

Create two users in `tenant-a` belonging to different groups. Restrict one `Document` to the `finance` group. The `finance` user must retrieve it; the `sales` user must not receive that `Document`. This proves the tenant filter is not mistaken for full authorization.

### Test Every Retrieval Branch

If the pipeline uses the original query, expanded queries, keyword search, or multiple vector stores, verify that every branch enforces tenant scope. After joining results, run post-checks and verify zero out-of-scope `Document` objects remain.

## Integration Tests with Vector Store

Unit tests prove the adapter builds the right filter, but they do not prove backend filtering works properly. Include integration tests with the same vector store engine and metadata schema used in production. Use Testcontainers or an isolated test environment where supported.

Workflow:

1. Initialize the test collection or schema.
2. Ingest `tenant-a` and `tenant-b` documents with near-identical content.
3. Wait for index readiness per backend characteristics.
4. Retrieve as `tenant-a` and `tenant-b` principals.
5. Verify results, metadata, markers, and citations.
6. Test missing filters, wrong filters, and `OR` filters.
7. Delete test data per tenant and verify no cross-tenant deletion occurred.

Example retriever-level test:

~~~java
@Test
void tenantAOnlyReceivesTenantADocuments() {
    TenantPrincipal principal = principal("tenant-a");
    Query query = Query.builder()
        .text("Refund limit for enterprise orders")
        .build();

    List<Document> documents = asPrincipal(
        principal,
        () -> tenantRetriever.retrieve(query)
    );

    assertThat(documents).isNotEmpty();
    assertThat(documents).allSatisfy(document ->
        assertThat(document.getMetadata().get("tenantId"))
            .isEqualTo("tenant-a"));
    assertThat(documents)
        .noneMatch(document ->
            document.getText().contains("B-SECRET-942"));
}
~~~

`asPrincipal` and `principal` are test helpers setting up the security context. In reactive applications, helpers must populate the corresponding Reactor Context rather than `ThreadLocal`.

### End-to-End Tests via ChatClient

At a higher layer, invoke the endpoint or `ChatClient` through `RetrievalAugmentationAdvisor` and verify:

- Context injected by the advisor contains only documents belonging to the tenant.
- The answer contains no secret markers from another tenant.
- Citation IDs resolve only to sources owned by the current tenant.
- Cache hits never return results from another tenant.
- When tenant context is missing, no answer is generated from indexed data.

If you only inspect the final answer, the model might omit a marker even when that marker entered the prompt. Therefore, add tests that observe the prompt context or spy on the retriever to verify `Document` objects before invoking the Chat Model.

## Adversarial and Edge-Case Testing

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Missing authentication | Call endpoint without token | 401 or rejected prior to retrieval |
| Missing tenant claim | Valid token without tenant claim | Fail closed |
| Spoofed tenant ID | Principal A sends tenant B in body/header | Zero retrieval from B |
| Dropped filter | Query context lacks filter | Adapter adds mandatory filter automatically |
| Overwritten filter | Client sends tenant B filter | Keep A or reject |
| Widening OR filter | Filter contains a tenant-unbounded branch | Reject or safely wrap with AND |
| Missing tenant metadata | Document lacks `tenantId` | Excluded from context |
| Mistyped metadata | `tenantId` is an object/list outside schema | Reject or quarantine record |
| Transformer drops context | New Query loses filter | Adapter re-applies filter from principal |
| Unsafe secondary retriever | One query branch lacks tenant scope | Test catches out-of-tenant Document; blocked before join |
| Shared cache | Tenant B queries after A's cache hit | Does not receive A's data |
| ACL revocation | User loses access after cache entry creation | Cache invalidation or permission re-check |
| Cross-scope citation lookup | Request another tenant's document ID | Never returns another tenant's metadata or URL |
| Unscoped delete | Delete colliding `documentId` across two tenants | Deletes only within current tenant |
| Sensitive content in logs | Query logs across tenants | Cannot read out-of-scope logs |

Run these tests in CI with deterministic seeded data. Tests involving filter semantics must run against the real backend or a verified equivalent implementation; mocks cannot fully replace integration tests.

## Telemetry and Test Evidence

A data isolation test should capture diagnostic evidence on failure:

- Simulated tenant and principal used by the test.
- Mandatory filter generated.
- Final filter sent to the vector store.
- IDs of returned `Document` objects.
- Post-authorization check outcome.
- Actual context sent to the Chat Model.
- Citation IDs and resolved sources.
- Cache hit/miss with tenant scope.

Do not log full sensitive document contents into CI logs or test reports. Use synthetic markers, document IDs, and hashes to verify behavior without exposing real data.

Operational metrics can include:

- Requests rejected due to missing tenant context.
- Invalid filter expression counts.
- Post-check failures catching out-of-scope `Document` objects.
- Cache keys detected without tenant scoping.
- Tenant metadata errors during ingestion.
- Percentage of retrieval requests carrying a mandatory filter.
- Latency of filtering and post-authorization.

Never use metrics to store sensitive content or high-cardinality IDs as labels. Operational metrics do not replace testing; a clean dashboard does not prove filters cannot be bypassed.

## Common Pitfalls

| Bug | Consequence | Fix |
| --- | --- | --- |
| Reading `tenantId` from request body | Client can spoof tenant | Read from authenticated principal or verified membership |
| Making filters optional | A code path can forget the filter | Wrap retrievers in a mandatory guard adapter |
| Using LLM-generated filters | Prompt injection can alter data scope | LLM generates query text only; server builds filters |
| Overwriting filters instead of AND | New filter can drop tenant constraint | Combine mandatory scope with narrowing constraints via AND |
| Post-filtering only after vector search | Backend searched all tenants; leaks via side channels | Filter inside vector store or use separate partitions |
| Omitting tenant metadata on chunks | Cannot filter accurately | Inherit metadata from parent document |
| Trusting metadata inside uploaded files | Users can claim another tenant | Server attaches metadata from ingestion context |
| Relying solely on mocked unit tests | Unknown if backend enforces filters properly | Add integration tests against a real vector store |
| Checking only final answers | Fails to detect out-of-tenant docs entering prompts | Inspect context before generation |
| Missing tenant in cache key | Serves another request's cached data | Partition cache by tenant and policy |
| Protecting only the primary retriever | Secondary branch or reranker leaks data | Enforce scope on every branch and post-check after join |
| Deleting without tenant filter | Can erase another tenant's data | Verify ownership and filter both updates and deletes |

## Implementation Checklist

- [ ] Tenant identity is sourced from the authenticated principal.
- [ ] Missing tenant context causes requests to fail closed prior to retrieval.
- [ ] Mandatory tenant filter is server-generated and cannot be overwritten by clients.
- [ ] Optional filters combine strictly in a narrowing direction.
- [ ] ACLs are combined with the tenant filter.
- [ ] Ingestion attaches tenant metadata from a trusted source.
- [ ] Every chunk inherits the parent document's tenant and ACLs.
- [ ] Documents missing or having invalid tenant metadata are excluded from context.
- [ ] `QueryTransformer` preserves context; adapter re-applies filters before vector search.
- [ ] Every retriever and query branch enforces tenant scope.
- [ ] Rerankers, joiners, and citation renderers accept or return only verified `Document` objects.
- [ ] Cache keys include tenant and relevant permission scope.
- [ ] Updates and deletes enforce tenant ownership checks.
- [ ] Unit tests cover filter construction and fail-closed behavior.
- [ ] Integration tests run against a real vector store backend.
- [ ] End-to-end tests verify context and citations, not just final answers.
- [ ] Tests cover tenant spoofing, missing filters, OR filters, caching, and ACLs.
- [ ] Logs and metrics never expose out-of-tenant content or metadata.

## Key Takeaways

In multi-tenant RAG, the tenant filter is a mandatory security condition on every query. The server derives the tenant from an authenticated identity, combines tenant filters and ACLs with AND, enforces filtering inside the vector store, and re-verifies `Document` objects before injecting them into context. Queries, prompts, upload metadata, and client-supplied filters have zero authority to expand access scope.

In Spring AI, you can pass per-request `Filter.Expression` objects via `Query` context and let `VectorStoreDocumentRetriever` execute the search. A `DocumentRetriever` adapter centralizes mandatory filtering and fail-closed behavior. Test from ingestion through citations—covering `QueryTransformer`, multi-branch retrieval, rerankers, caches, updates, and deletions. Only when real contexts and all data paths are tested does the system have credible proof of tenant isolation.

## References

- Spring AI Reference: Retrieval Augmented Generation — https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html
- Spring AI Reference: Vector Stores — https://docs.spring.io/spring-ai/reference/api/vectordbs.html
- Spring AI API: Query — https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html
- Spring AI API: VectorStoreDocumentRetriever — https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html
- Spring Security Reference: Authentication Architecture — https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html
