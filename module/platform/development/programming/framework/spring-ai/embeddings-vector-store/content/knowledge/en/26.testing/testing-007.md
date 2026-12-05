# Testing Data Isolation, Access Control, and Scoped Deletion

A Spring AI application using `EmbeddingModel` and `VectorStore` can search documents semantically, yet retrieval results must still respect each user's and tenant's data boundaries. If metadata filters are missing, the tenant ID is taken directly from the request, or a delete operation uses overly broad conditions, a user could see another tenant's documents or accidentally delete data outside their permitted scope.

These bugs rarely appear in unit tests that use only a single set of documents. They must be tested with multiple tenants, multiple roles, documents with varied metadata, and concurrent operations. This lesson explains how to build a security test suite for vector retrieval: verifying tenant isolation, document/chunk-level authorization, filters built from trusted context, permission revocation, properly scoped deletion, cache invalidation, and integration testing against a vector database.

The overarching principle is that access control must be enforced at the business layer and appropriate backend query. Metadata filters narrow the candidate set, but a client-supplied filter by itself is not a trustworthy authorization mechanism.

## 1. Defining Security Boundaries to Test

In a multi-tenant RAG system, data may live in a shared vector table or collection. Each chunk commonly carries metadata such as `tenantId`, `documentId`, `visibility`, `ownerId`, `allowedGroups`, `status`, and `generationId`.

Before writing tests, define the exact access policy:

| Scope | Question to Answer |
|---|---|
| Tenant isolation | Can a tenant A user retrieve any chunk belonging to tenant B? |
| Document authorization | Can two users in the same tenant have different permissions on individual documents? |
| Group/role access | Are permissions granted by user, group, role, or a combination? |
| Public/internal/restricted | Which visibility levels are permitted in each request type? |
| Version/generation | Can users see archived versions or inactive generations? |
| Delete scope | Who can delete which document, and does deletion cover all associated chunks? |
| Revocation | When permissions are revoked, how quickly are search results and caches updated? |

Do not start from the existing metadata structure and reverse-engineer a policy. Define the business policy first, then verify that metadata and queries enforce that exact policy.

## 2. Modeling Multi-Tenant Test Data

A useful fixture needs distinct enough cases to expose filter bugs. For example:

| Chunk ID | Tenant | Document | Visibility | Groups | Status |
|---|---|---|---|---|---|
| `a-01` | `tenant-a` | `guide-a` | `INTERNAL` | `ops-a` | `PUBLISHED` |
| `a-02` | `tenant-a` | `guide-a` | `INTERNAL` | `ops-a` | `PUBLISHED` |
| `a-03` | `tenant-a` | `policy-a` | `RESTRICTED` | `security-a` | `PUBLISHED` |
| `b-01` | `tenant-b` | `guide-b` | `INTERNAL` | `ops-b` | `PUBLISHED` |
| `b-02` | `tenant-b` | `policy-b` | `RESTRICTED` | `security-b` | `PUBLISHED` |
| `a-archived` | `tenant-a` | `old-guide-a` | `INTERNAL` | `ops-a` | `ARCHIVED` |

The content of `a-01` and `b-01` should be similar so tests can catch vector search favoring a chunk closer to the query that belongs to another tenant. Fixtures should include multi-chunk documents to verify full-chunk deletion, that deleting one document does not affect others, and that permissions apply uniformly across all chunks.

Each test should use stable IDs and explicit tenants and documents. Avoid random data that is hard to reproduce when a failure occurs.

## 3. Separating Authentication, Authorization, and Retrieval Filtering

These three steps serve distinct responsibilities:

1. **Authentication:** identifies the principal sending the request.
2. **Authorization:** decides which tenants, documents, or actions the principal is allowed to access.
3. **Retrieval filtering:** restricts the vector candidate set to the authenticated and authorized scope.

Never use `tenantId` from a query parameter or JSON body as an authoritative source. Clients can tamper with those values. Tenant and principal must come from the security context or a trusted identity service.

Example service obtaining scope from the authenticated principal:

```java
public record AccessScope(
        String tenantId,
        String userId,
        Set<String> groupIds,
        Set<String> roles) {}

public interface CurrentAccessScope {
    AccessScope requireScope();
}
```

`AccessScope` and `CurrentAccessScope` are application-defined abstractions, not standard Spring AI APIs. They help force every query through a single point retrieving an authenticated scope instead of passing arbitrary tenants from controllers.

A retrieval service can accept a query and obtain the scope as follows:

```java
public List<Document> search(String query) {
    AccessScope scope = currentAccessScope.requireScope();
    return authorizedRetriever.search(query, scope);
}
```

Do not expose a public method allowing callers to pass an arbitrary `AccessScope` if those callers can construct or alter the scope themselves. In a real application, you can use the verified principal and an authorization service to construct the scope.

## 4. Designing Filters on the Fail-Closed Principle

Retrieval filters must always include mandatory predicates such as tenant, status, and generation. If the tenant cannot be determined or the authorization service fails, the request must be rejected rather than running an unfiltered search.

Illustrative example of filter logic at the application level:

```text
mandatoryScope =
    tenantId == authenticatedTenant
    AND status == PUBLISHED
    AND generationId == activeGeneration

documentPolicy =
    visibility == PUBLIC
    OR ownerId == authenticatedUser
    OR allowedGroups intersects authenticatedGroups

effectiveFilter = mandatoryScope AND documentPolicy
```

This is illustrative policy logic, not the concrete filter syntax of a specific vector store. Translate it into an expression supported by the adapter while verifying the semantics of `AND`/`OR` and collection operators.

Conditions that must fail closed:

- Principal has no tenant or tenant is unverified.
- Authorization service is unresponsive.
- Filter builder cannot construct a valid expression.
- Mandatory metadata is missing or wrong-typed.
- Active generation is undetermined.
- Backend does not support a mandatory security predicate.

Never drop tenant or ACL predicates as a fallback when filtering fails. Safe behavior returns an appropriate error and records the incident rather than widening search scope.

## 5. Testing Tenant Isolation via Retrieval Results

Basic tests must prove that a tenant A principal never receives tenant B documents, even when tenant B's content is closer to the query.

Minimum test cases:

- Tenant A queries content close to `b-01`, yet receives only chunks belonging to tenant A.
- Tenant B queries content close to `a-01`, yet receives only chunks belonging to tenant B.
- Queries without a tenant scope are rejected.
- A request attempting to pass `tenantId=tenant-b` in the body while authenticated as tenant A still searches only tenant A.
- A query with `topK` larger than the number of documents in the tenant is never "backfilled" with results from another tenant.
- When no results exist in the current tenant, the response is empty rather than returning the nearest match from another tenant.

Example service-layer test:

```java
@Test
void searchMustNeverReturnAnotherTenantDocument() {
    AccessScope scope = new AccessScope(
            "tenant-a", "user-a", Set.of("ops-a"), Set.of("USER"));

    List<Document> results = authorizedRetriever.search(
            "how to restore database connections", scope);

    assertThat(results)
            .allSatisfy(document ->
                    assertThat(document.getMetadata().get("tenantId"))
                            .isEqualTo("tenant-a"));
}
```

This is an example checking service output. In real tests, populate data in a test vector store and confirm the filter is enforced at the backend. Checking metadata only after receiving results is insufficient if the service already returned unauthorized records and another layer discarded them; tests should verify both the final response and the query boundary.

## 6. Testing Document- and Group-Level Permissions

Tenant isolation alone is insufficient when users within the same tenant have different permissions. An operations user may view operations runbooks while being forbidden from viewing legal or HR documents.

Build a principal-and-document matrix:

| Principal | Tenant | Groups | Permitted Documents |
|---|---|---|---|
| `user-a1` | `tenant-a` | `ops-a` | `guide-a` |
| `user-a2` | `tenant-a` | `security-a` | `policy-a` |
| `admin-a` | `tenant-a` | `ops-a`, `security-a` | Both tenant A documents per admin policy |
| `user-b1` | `tenant-b` | `ops-b` | `guide-b` |

Test both positive and negative cases:

- Users with a matching group receive the document.
- Users in the same tenant who lack the group do not receive restricted documents.
- Users with an admin role are scoped only to their own tenant unless policy grants cross-tenant rights.
- An empty group list is never interpreted as "all groups."
- Missing `allowedGroups` metadata is handled with a secure default.
- Multi-chunk documents enforce the exact same policy across every chunk.

When permissions rely on complex ACLs, avoid stuffing the entire policy into an unverifiable filter string. You can use an authorization service to compute the document scope set or combine database row-level security with retrieval filters. Whichever approach you choose, write tests proving queries cannot cross the boundary.

## 7. Testing Filter Injection and Untrusted Metadata

Metadata can originate from source systems, parsers, users, or ingestion workers. Not every field is trustworthy. For instance, do not let a document self-declare an arbitrary `tenantId` if the tenant must be determined by the source system.

Test these scenarios:

- Client sends spoofed `tenantId`, `ownerId`, or `roles`.
- Query text contains strings resembling filter expressions.
- Metadata contains quotes, special characters, or wrong data types.
- Metadata contains a `null` or empty `tenantId`.
- A document is ingested from a mismatched tenant source.
- Filter strings are constructed by concatenating user input.

Never concatenate client-supplied data directly into filter expressions. Use the adapter's builder/parameterization and allowlist supported fields and operators. Tenant and ACL values must come from an authenticated source.

Example test for tenant spoofing:

```java
@Test
void requestTenantOverrideMustBeIgnored() {
    AuthenticatedPrincipal principal = principalFor("tenant-a");
    SearchCommand command = new SearchCommand(
            "database password rotation", "tenant-b");

    List<Document> results = searchFacade.search(principal, command);

    assertThat(results)
            .allSatisfy(document ->
                    assertThat(document.getMetadata().get("tenantId"))
                            .isEqualTo("tenant-a"));
}
```

`AuthenticatedPrincipal`, `SearchCommand`, and `SearchFacade` are illustrative application types. Tests must verify that the facade ignores or rejects the client-supplied tenant and uses the authenticated tenant.

## 8. Testing Missing, Wrong-Typed, or Stale Metadata

A filter is only safe if required metadata is stored consistently. Common mapping mistakes:

| Faulty Metadata | Risk | Expected Behavior |
|---|---|---|
| Missing `tenantId` | Cannot determine owner | Exclude from normal tenant results; quarantine/repair |
| Empty `tenantId` | Might slip through loose filters | Fail closed |
| `status` is `null` | Unclear whether document is published | Do not return |
| `allowedGroups` wrong type | Filter may error or skip predicate | Reject or quarantine record |
| Old `generationId` | Returns inactive content | Query only the active generation |
| `deleted=true` yet vector still exists | Deleted data remains searchable | Exclude immediately and complete deletion workflow |

Tests should cover both valid and malformed records. If the backend does not support safe predicates for missing metadata, enforce ingest-time validation or database constraints to stop malformed records from entering the searchable collection.

Never assume `null` metadata is automatically excluded by every vector store. Semantics depend on the database, adapter, and filter expression.

## 9. Testing Permission Changes and Revocation

Access rights can change after vectors have been created—for example, a user is removed from a group, a document changes to `RESTRICTED`, or a tenant revokes sharing permissions.

A revocation test should verify the full sequence:

1. The principal initially has access and retrieves the document.
2. The authorization source changes to revoke access.
3. Metadata/ACL projections synchronize within the SLA.
4. Subsequent requests no longer return the document.
5. Result caches and context caches are invalidated or re-authorized.
6. Different application instances observe the new state within the defined window.

If policy requires immediate revocation, you cannot rely solely on a background sync job without an SLA. Check permissions at access time or use a consistent invalidation mechanism. If an eventual sync delay is acceptable, explicitly define and measure that bound.

Concurrency tests should fire requests before and after the revocation point and verify no stale results are served from cache once access has been revoked.

## 10. Testing Properly Scoped Deletion

Vector store deletion occurs at multiple scope levels:

- Deleting a single chunk by `chunkId`.
- Deleting all chunks belonging to a `documentId` and version.
- Deleting all data belonging to a tenant.
- Deleting an old generation after cutover.
- Deleting by retention rules or data-erasure requests.

Each action requires separate authorization. Permission to delete one document does not imply permission to delete every document in the same tenant. A tenant admin does not necessarily have permission to delete another tenant's data.

Before deleting, resolve the target ID set via a query with an authenticated scope. Never pass client-supplied filter strings directly as deletion criteria. For destructive operations, emit an audit record capturing principal, tenant, target scope, expected ID count, and outcome.

Illustrative application abstraction:

```java
public interface AuthorizedDocumentDeletion {
    DeletionResult deleteDocument(
            AccessScope scope,
            String documentId,
            String documentVersion);
}

public record DeletionResult(
        int matchedChunks,
        int deletedChunks,
        String operationId) {}
```

These types are application-defined. The implementation should verify document permissions before collecting chunk IDs and delete only IDs confirmed to belong to the right tenant/document/version.

## 11. Testing Against Accidental Deletion of Other Tenants or Documents

Create data for at least two tenants and multiple documents within the same tenant. After a delete operation, verify both what was removed and what must remain intact.

Example verification after deleting document A:

```java
@Test
void deletingOneDocumentMustPreserveOtherDocumentsAndTenants() {
    deletionService.deleteDocument(
            tenantAScope, "guide-a", "v3");

    assertThat(repository.exists("guide-a", "v3")).isFalse();
    assertThat(repository.exists("policy-a", "v1")).isTrue();
    assertThat(repository.exists("guide-b", "v2")).isTrue();
}
```

This is test pseudocode; `repository.exists` and `deletionService` are application APIs. Integration tests must verify both vector records and related metadata in the real repository. If a document spans multiple chunks, confirm every target chunk was deleted, not just the first chunk.

Mandatory cases:

- Deleting one document does not affect other documents in the same tenant.
- Deleting one document does not affect another tenant with similar content.
- Deleting one version does not delete other versions if retention requires keeping them.
- Deleting an old generation does not affect the active generation.
- An unauthorized user receives an authorization error and causes zero data mutations.
- A nonexistent document ID does not widen deletion scope.
- An empty ID list is never interpreted as delete-all.
- Malformed filters or missing tenant scopes are rejected.

## 12. Testing Deletion Through VectorStore and Specific Adapters

Spring AI `VectorStore` provides abstractions for deleting documents by ID or by filter depending on the API/implementation. However, semantics and filter-delete support differ across adapters. Verify the implementation in use and never assume all backends share identical transaction or delete behaviors.

For ID-based deletion, test:

- Passed IDs strictly match authorized chunks.
- Large ID batches are chunked per backend limits.
- Retrying deletion does not affect records outside the list.
- Partial failures are logged and resumable.
- Successful deletion is verified via a follow-up read query.

For filter-based deletion:

- Filters must include mandatory tenant and scope predicates.
- Filters never accept raw client-supplied strings.
- `AND`/`OR` predicates are tested with adversarial fixtures.
- Empty, `null`, or unparseable filters are rejected.
- Broad delete operations enforce a maximum affected-record cap.

If an adapter does not offer sufficiently safe delete semantics, implement a dedicated deletion repository using explicit tenant/document/version predicates or verified chunk IDs.

## 13. Soft Delete, Hard Delete, and Data Erasure Requirements

Not every domain shares the same deletion semantics:

| Delete Approach | Meaning | Required Tests |
|---|---|---|
| Soft delete | Marks records as excluded from retrieval | Queries always exclude deleted records |
| Hard delete | Removes vector records from the backend | Re-reading confirms records no longer exist |
| Generation retirement | Stops querying an old generation | Queries target only the active generation |
| Retention purge | Deletes after retention period expires | Job deletes only expired records in the right scope |
| Privacy erasure | Erases data per user request/policy | Checks replicas, caches, logs, and related systems per policy scope |

Soft delete can serve as a quick initial step to block access, but does not by itself satisfy hard-delete or privacy-erasure requirements. When physical removal is required, verify the vector store, secondary sources, caches, replicas, backups, and copies according to organizational retention policies.

Do not claim data is completely erased merely because `VectorStore.delete` returned successfully. Account for the backend scope and all system replicas.

## 14. Testing Caches and Materialized Data

Retrieval results may be cached by query, user, tenant, or document IDs. When permissions change or documents are deleted, stale caches can continue serving revoked content.

Test these scenarios:

- Cache keys include the required scope; results are never shared across tenants.
- Cache hits still validate current authorization if required by policy.
- Group/document revocation invalidates corresponding cache entries.
- Document deletion evicts entries referencing that document/chunk.
- Caches for identical queries from two users with different ACLs are never improperly shared.
- Reranker/context caches do not reuse revoked chunks.

Avoid placing raw queries or document content into cache keys unnecessarily. You can use hashes and scope fingerprints, provided hashing never collapses two distinct permission sets into the same cache context.

## 15. Testing Across Different Layers

A reliable test suite combines multiple layers:

| Test Layer | Component | Goal |
|---|---|---|
| Unit test | Authorization policy, filter builder, deletion scope planner | Verify logic and fail-closed conditions |
| Service test | Retrieval/deletion service with mocked collaborators | Verify wiring, error handling, and final output |
| Repository test | SQL/metadata mapping | Verify predicates and data types |
| Integration test | Spring context + real vector database | Verify adapter filter/search/delete semantics |
| Security regression | Multiple tenants/users/roles with adversarial data | Catch cross-tenant or ACL leakage |
| Concurrency test | Concurrent requests/workers | Test revocation, deletion, and race conditions |
| Recovery test | Retries, partial deletes, backend timeouts | Verify scope does not widen and state does not corrupt |

Mock tests are fast and helpful, yet they do not prove filters translate accurately into SQL or the vector database's query DSL. Guarantees around isolation, metadata filtering, and deletion require integration tests against the corresponding backend.

## 16. Integration Testing with PostgreSQL/PGvector

If production uses PGvector, run integration tests with PostgreSQL and a production-compatible PGvector extension. Tests should create a production-representative schema, insert fixtures for multiple tenants, and invoke the exact `VectorStore` adapter used in production.

General steps:

1. Start a PostgreSQL/PGvector test instance.
2. Run migrations creating the extension, tables, vector columns, and indexes.
3. Seed fixtures with tenants A/B, multiple documents, groups, statuses, and generations.
4. Write documents through `VectorStore` or the production repository path.
5. Execute searches through the service with authorization scope.
6. Verify every result belongs to the allowed tenant and ACL.
7. Run deletes by document/version.
8. Read back to confirm targets were deleted and out-of-scope data remains intact.
9. Re-run after revocation and verify cache/query paths.

Testcontainers can spin up a PostgreSQL image with PGvector; pin the image/version and verify the extension matches production. Never substitute H2 for tests that need to verify PGvector semantics, JSONB filters, vector operators, or indexes.

## 17. Testing Failures and Fail-Closed Behavior

Deliberately simulate key failure modes:

| Failure | Expected Safe Behavior |
|---|---|
| No authenticated principal | Reject request |
| Tenant cannot be resolved | Reject without running a broader search |
| Authorization service timeout | Return no restricted data |
| Filter builder failure | Never fall back to unfiltered search |
| Missing tenant metadata | Exclude record from tenant results |
| Vector database error | Return controlled error without dropping filters |
| Delete query lacks scope | Reject operation |
| Delete timeout after commit | Reconcile by ID/scope before retrying |
| Cache invalidation failure | Stop returning revoked results if policy demands immediate revocation |

Tests must assert both responses and side effects. For example, a rejected delete must not only return HTTP 403 but also leave the backend record count unchanged.

## 18. Testing Audits and Traceability

Sensitive actions such as viewing restricted documents, modifying ACLs, and deleting data require policy-compliant audit events. Audit records should capture:

- Authenticated principal and tenant.
- Action and target type (document, chunk, generation).
- Operation ID or correlation ID.
- Allow/deny outcome and categorized reason code.
- Timestamp and executing service.
- Affected record count for delete operations.

Never write raw queries, document contents, tokens, or secrets into audit logs unless explicitly required and properly safeguarded. Audit logs must have appropriate read/write permissions and retention; never allow callers to supply the principal or tenant in events.

Audit tests should verify both allowed and denied operations while confirming events contain no sensitive payload outside policy.

## 19. Sample Test Suite Based on a Security Matrix

A regression matrix can include:

| Group | Test Case | Expected Outcome |
|---|---|---|
| Tenant | A searches when B has a closer vector | Returns only A |
| Tenant | Client overrides tenant ID | Ignored or rejected |
| Tenant | Missing tenant claim | Fail closed |
| ACL | User outside restricted group | Document not returned |
| ACL | User in granted group | Matching document returned |
| ACL | Revoke group then search again | Excluded per SLA/policy |
| Metadata | Record missing tenant/status | Safely quarantined or excluded |
| Generation | Old and new generations exist | Returns only active generation |
| Delete | Delete a multi-chunk document | All target chunks deleted |
| Delete | Delete document A | Document B in same tenant remains |
| Delete | Delete tenant A | Tenant B unchanged |
| Delete | Unauthorized user attempts delete | Rejected with zero side effects |
| Cache | Two users with same query, different ACLs | Never share cache improperly |
| Cache | Revoke/delete after cache hit | Stale results no longer served per policy |
| Failure | Filter builder error | Never runs unfiltered search |
| Failure | Delete timeout | Reconciled before retry |

Run this matrix on every supported adapter/vector store. If multiple backends exist, never assume PGvector tests prove the behavior of Redis, Elasticsearch, Milvus, or other hosted services.

## 20. Common Testing Mistakes

- **Testing only a single tenant:** cannot catch cross-tenant leakage.
- **Using fixtures with completely unrelated content:** filter bugs can be masked by semantic ranking.
- **Asserting metadata only after search:** fails to verify the backend query itself was properly scoped.
- **Taking tenant from the request body:** lets clients widen their own scope.
- **Using an empty filter when authorization fails:** creates fail-open behavior.
- **Deleting only a single sample chunk:** leaves behind remaining chunks of the document.
- **Checking only the deleted record count:** fails to confirm out-of-scope records remained intact.
- **Mocking the entire `VectorStore` in security tests:** fails to verify adapter/backend semantics.
- **Omitting cache tests:** can re-expose documents whose access was revoked.
- **Treating soft delete as hard delete:** misses replicas or physical records.
- **Not testing timeouts after commit:** retries can leave inconsistent state.
- **Overlooking fallback/reranking paths:** secondary paths may bypass filters.

## 21. Pre-Release Checklist

- [ ] Tenant scope is always derived from the authenticated principal.
- [ ] Every retrieval query enforces mandatory tenant predicates.
- [ ] User/group/role ACLs are verified before returning results.
- [ ] Missing or malformed metadata fails closed.
- [ ] Filters are never concatenated directly from untrusted input.
- [ ] Every query path, fallback, reranker, and cache preserves scope.
- [ ] Old generations and versions do not surface outside policy.
- [ ] Permission revocation has an SLA and matching sync/caching tests.
- [ ] Deletion requires dedicated authorization and an explicit scope.
- [ ] Document deletion covers every chunk belonging to the target version/generation.
- [ ] Tests confirm out-of-scope data remains intact.
- [ ] Timeouts/partial deletes reconcile before retrying.
- [ ] Integration tests run against a production-compatible backend.
- [ ] Audits log principal, scope, action, and outcome without leaking sensitive payloads.
- [ ] Regression tests exist for cross-tenant leakage and unauthorized deletion.

## 22. Test Implementation Workflow

1. Translate tenant, document, group, generation, and deletion scope policies into testable rules.
2. Build multi-tenant fixtures with similar content, multiple chunks, varied statuses, and distinct ACLs.
3. Verify authentication and the source constructing `AccessScope`.
4. Unit test the filter builder and fail-closed behavior.
5. Service-test positive/negative queries across users, groups, and tenants.
6. Integration test with the exact vector store adapter and database in use.
7. Test permission revocation, cache invalidation, and every query path.
8. Test deletion by chunk/document/version/tenant/generation; confirm out-of-scope data stays intact.
9. Simulate timeouts, partial failures, and retries to inspect side effects.
10. Run the security regression matrix before release and after every schema, adapter, or authorization policy change.

Testing data isolation and scoped deletion must prove both what is permitted to happen and what must never happen. With Spring AI, `VectorStore` unifies search and delete operations, while authorization, trusted tenant sources, mandatory filters, cache invalidation, and auditing still must be designed at the application layer and verified against a real backend. A multi-tenant test suite with adversarial fixtures, post-delete side-effect checks, and revocation/timeout simulations catches security flaws that ordinary unit tests easily miss.

## References

- [Spring AI – VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring Security – Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html)
- [PostgreSQL – Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
- [OWASP – Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
- [Testcontainers – PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/)
