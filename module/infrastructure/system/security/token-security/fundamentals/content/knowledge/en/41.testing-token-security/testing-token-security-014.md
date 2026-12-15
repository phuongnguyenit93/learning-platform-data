# Testing Multi-Tenant Isolation

## Learning Objectives

After this lesson, you will be able to:

- Explain tenant boundaries and why authenticating a user does not mean the user may access every tenant's data.
- Design tests verifying that tenant context is derived from verified identity and propagated throughout the request.
- Test cross-tenant access attempts across APIs, databases, caches, object storage, search, and asynchronous processing.
- Detect Broken Object Level Authorization (BOLA/IDOR) bugs and data leaks through list queries, batch endpoints, exports, and caches.
- Build multi-tenant test fixtures with easily distinguishable data, covering reads, writes, and denial cases.

## 1. What Is Multi-Tenant Isolation?

A multi-tenant application serves multiple organizations or customers on a shared system. Each tenant has its own data partition and access controls. For example, Tenant A and Tenant B share an order management service; users in A may view and act only on orders belonging to A, even if they know the ID of an order belonging to B.

**Tenant isolation** is the set of controls ensuring one tenant cannot read, modify, delete, infer, or unlawfully affect resources belonging to another tenant. This boundary must hold across every processing layer, not merely at login screens or the API gateway.

Distinguish three questions:

1. **Authentication:** Who sent the request? E.g., `user-17` was authenticated.
2. **Tenant membership/context:** Which tenant is that user operating within? E.g., `user-17` holds membership in Tenant A.
3. **Authorization:** Which actions may that user perform on specific resources inside that tenant? E.g., allowed to read `invoice-100` of A, not allowed to delete `invoice-100`.

A valid access token proves certain facts about issuer, subject, audience, and permissions per the token profile. It does not automatically prove the user can access every tenant or every object whose ID they submit.

## 2. Building a Trust Model for Tenants

### 2.1 Tenant ID Is Security-Sensitive Routing Data

A system may represent a tenant in a custom claim such as `tenant_id`, or derive tenant context from server-side verified memberships. `tenant_id` **is not a mandatory standard claim of JWT or OAuth 2.0**; it is an application convention defined in the token profile.

Illustrative access token example:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-17",
  "aud": "orders-api",
  "scope": "orders.read orders.write",
  "tenant_id": "tenant-a",
  "exp": 1893456000
}
~~~

The resource server may only use `tenant_id` after verifying the signature, allowed algorithm, issuer, audience, expiration, and other token constraints. Never decode a payload and trust claims immediately, because JWT payloads are readable even when unverified.

If a user belongs to multiple tenants, the system must define clearly how the active tenant is selected. Some designs issue separate tokens per tenant context; others store memberships and check the selected tenant server-side. In both cases, a client sending `X-Tenant-Id` or a tenant in the URL is only **requesting a context selection**, not proving permission to access that tenant.

### 2.2 Distinguishing Identifiers

| Value | Purpose | Safe Usage |
| --- | --- | --- |
| `sub` | Subject identifier within the issuer | Identify user/workload after verifying issuer |
| `tenant_id` | Tenant context per application profile | Check verified claim or current membership |
| `aud` | Target resource server for the token | Reject tokens not meant for the current API |
| `scope` / permissions | Granted action bounds | Combine with tenant and object-level permissions |
| Resource ID | Invoice, order, document identifier... | Query with tenant predicate and check permissions |
| `X-Tenant-Id` | Tenant the client wishes to select | Validate against trusted context/membership; never trust standalone |

Tenant ID does not replace object-level authorization. A user may belong to Tenant A yet still not be allowed to read every document in A. Conversely, holding a valid object ID never allows bypassing tenant boundaries.

### 2.3 Access Decision Rule

For every operation, decisions must bind at least four elements:

~~~text
subject + activeTenant + action + resource
~~~

For example: `user-17`, `tenant-a`, `action=read`, `resource=invoice-100`. The system must verify:

- `user-17`'s identity is authenticated.
- Tenant A is a valid context for the request.
- `invoice-100` belongs to Tenant A.
- `user-17` has permission to read that resource type.

Checking only roles like `USER` or `ADMIN` without binding to tenant is insufficient. Being an admin in Tenant A does not make someone an admin in Tenant B. If a system-wide platform administrator exists, that must be a separate privilege—explicitly granted, monitored, and tested independently.

## 3. Designing Test Datasets That Catch Leaks

Create at least two independent tenants with easily distinguishable data contents:

| Attribute | Tenant A | Tenant B |
| --- | --- | --- |
| Tenant ID | `tenant-a` | `tenant-b` |
| User | `user-a1` | `user-b1` |
| Role | `TENANT_ADMIN` | `TENANT_ADMIN` |
| Document ID | `doc-100` | `doc-200` |
| Data marker | `A-SECRET-ALPHA` | `B-SECRET-BETA` |

Also include a case where two tenants share the same local ID if the architecture permits it—for example, each tenant having `document_id=42` in separate schemas or partitions. This catches queries that filter only by object ID while forgetting tenant ID.

Fixtures must create users, memberships, tokens, and data through clear test setup mechanisms. Never reuse real production tokens. When tests finish, clean up data and caches for both tenants so test outcomes never depend on execution order.

**Testing principle:** test using data from both A and B in the same test scenario. If you create only Tenant A data, a query missing a tenant predicate can still pass tests unnoticed.

## 4. Tenant Isolation Test Matrix

### 4.1 Reading Data

| Caller | Resource | Expectation |
| --- | --- | --- |
| User A | Document A | Allow if permissions suffice |
| User A | Document B | Deny or return 404 per contract |
| User B | Document B | Allow if permissions suffice |
| User B | Document A | Deny or return 404 per contract |
| User A | Nonexistent ID | Return not-found response per contract |

Test single-object read endpoints, list endpoints, search, analytics, exports, and batch endpoints. A detail endpoint might filter tenant properly while a list endpoint leaks all records because a filter was omitted.

### 4.2 Creating, Updating, and Deleting

Using User A, attempt to modify or delete Document B by swapping IDs in the URL/body. The system must reject it and Tenant B's data must remain intact. Also test client-supplied tenant fields:

- Client A sends a body containing `tenantId=tenant-b`.
- Client A sends Tenant B in the path while token/context belongs to A.
- Client A switches tenant headers after authentication.
- Client A creates an object with B's tenant ID.

The server must take tenant from trusted context, check membership, and enforce policy. Never let clients overwrite tenant ownership via request fields. On creation, assign tenant ID from verified context; on updates, preserve the object's existing tenant ownership unless an authorized tenant-transfer workflow exists.

### 4.3 Secondary Access Paths

| Component | Common Bug | Test Case |
| --- | --- | --- |
| Database query | Missing tenant condition | Same object ID in two tenants; verify only the right tenant is fetched |
| Cache | Key lacks tenant | Read same resource ID from A then B; verify no shared entry |
| Search index | Query omits tenant filter | Search for B's marker as principal A; must return zero hits |
| Object storage | Predictable URL/key | User A cannot download B's file despite knowing the object key |
| Export/report | Job runs by ID without tenant binding | A's export contains only A's rows |
| Message queue | Consumer trusts tenant from unverified payload | Wrong-tenant or mismatched-resource events are rejected |
| Background job | Tenant context lost or leaked across workers | Two interleaved jobs access only their respective partitions |
| Audit/logs | Logs or dashboards merge tenants wrongly | Tenant users cannot view another tenant's operational data |

## 5. Checking Tenant at API and Service Layers

Tenant context should be constructed from the verified principal and passed explicitly across layers. Avoid accepting arbitrary tenants from requests and storing them in globals or `ThreadLocal` without safe set, restore, and clear mechanisms.

Simple Java example:

~~~java
record AuthenticatedPrincipal(
        String subject,
        String tenantId,
        java.util.Set<String> authorities) {}

record Document(
        String id,
        String tenantId,
        String content) {}

interface DocumentRepository {
    java.util.Optional<Document> findByIdAndTenantId(
            String documentId, String tenantId);
}

final class DocumentService {
    private final DocumentRepository repository;

    DocumentService(DocumentRepository repository) {
        this.repository = repository;
    }

    Document getDocument(
            AuthenticatedPrincipal principal, String documentId) {
        if (principal == null || principal.tenantId() == null) {
            throw new SecurityException("missing_tenant_context");
        }

        return repository.findByIdAndTenantId(
                        documentId, principal.tenantId())
                .orElseThrow(() ->
                        new DocumentNotFoundException(documentId));
    }
}
~~~

The repository must execute queries with a tenant predicate, for example:

~~~sql
SELECT id, tenant_id, content
FROM documents
WHERE id = :documentId
  AND tenant_id = :trustedTenantId;
~~~

`trustedTenantId` in the query must come from the verified principal/context. Never take it from body or query parameters without checking membership. When using an ORM, inspect generated SQL or test the repository directly to confirm the tenant filter actually appears in executed queries.

Unit test example for the service:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Optional;
import java.util.Set;
import org.junit.jupiter.api.Test;

class DocumentServiceTest {
    @Test
    void tenantAReadsOnlyItsOwnDocument() {
        DocumentRepository repository =
                mock(DocumentRepository.class);
        var service = new DocumentService(repository);
        var tenantA = new AuthenticatedPrincipal(
                "user-a1", "tenant-a", Set.of("DOCUMENT_READ"));
        var documentA = new Document(
                "doc-100", "tenant-a", "A-SECRET-ALPHA");

        when(repository.findByIdAndTenantId(
                "doc-100", "tenant-a"))
                .thenReturn(Optional.of(documentA));

        Document result = service.getDocument(tenantA, "doc-100");

        assertEquals("tenant-a", result.tenantId());
        assertEquals("A-SECRET-ALPHA", result.content());
        verify(repository).findByIdAndTenantId(
                "doc-100", "tenant-a");
        verifyNoMoreInteractions(repository);
    }

    @Test
    void tenantACannotReadDocumentOwnedByTenantB() {
        DocumentRepository repository =
                mock(DocumentRepository.class);
        var service = new DocumentService(repository);
        var tenantA = new AuthenticatedPrincipal(
                "user-a1", "tenant-a", Set.of("DOCUMENT_READ"));

        when(repository.findByIdAndTenantId(
                "doc-200", "tenant-a"))
                .thenReturn(Optional.empty());

        assertThrows(DocumentNotFoundException.class,
                () -> service.getDocument(tenantA, "doc-200"));
        verify(repository).findByIdAndTenantId(
                "doc-200", "tenant-a");
    }
}
~~~

Service tests confirm tenant propagation. However, mocking the repository does not prove SQL/databases filter by tenant. Include integration tests against a real database or test container to verify queries, constraints, and row-level security if used by the architecture.

## 6. Testing JWTs and Tenant Context

With token-based authentication, test at least these cases:

1. Verified token has `tenant_id=tenant-a`; requests to A's resources succeed per permissions.
2. A's token requests a resource belonging to B; reject even when the caller knows the exact ID.
3. Token lacks tenant context when the API requires a tenant; reject safely.
4. Token has a tenant claim with an invalid signature or modified payload; reject for failed token verification.
5. Token has an invalid issuer or audience; reject before running business logic.
6. Client sends tenant B in headers/body while verified token/context is A; must not switch to B.
7. Multi-tenant user selects B; server checks B membership and current permissions before creating B context.
8. Membership is revoked after token issuance; behavior must match the system's freshness/revocation policy.

### Multi-Tenant Users

Suppose `user-17` holds memberships in both A and B. Belonging to both tenants does not mean a single request can mix data from A and B. Every request needs one explicit tenant context; all queries, cache keys, events, and audit records must bind to that context.

If a token carries a single tenant, switching tenants typically requires a context-issuance or exchange workflow that validates membership. If a token carries a list of tenants, that list still requires verification and the request must select a single context per policy. Never treat a list of tenants in a token as permission to access every object without checking specific roles and rights.

If memberships can be revoked while tokens remain valid, define clearly whether the system uses short token TTLs, introspection, revocation events, or online membership checks. Tests must prove behavior post-revocation rather than assuming stale claims self-update.

## 7. Testing Database Isolation

### 7.1 Shared Database, Shared Schema

This model typically puts a `tenant_id` column on every tenant-owned table. Test:

- Every SELECT, UPDATE, DELETE, and JOIN scopes by tenant.
- Foreign keys or table relationships prevent linking a Tenant A object to a Tenant B object outside policy.
- Unique constraints include tenant when identifiers only need uniqueness per tenant, e.g., `(tenant_id, external_code)`.
- Pagination, counts, and aggregates calculate solely over the current tenant's data.
- Bulk updates/deletes do not omit the tenant predicate.

A common bug is filtering list queries by tenant while single-object fetches use plain `findById(id)`. Test both paths.

### 7.2 Schema-per-Tenant or Database-per-Tenant

When each tenant has its own schema or database, tests must verify connection routing targets the right tenant, transactions are not mistakenly reused, and pools do not retain session/schema state from earlier requests. Create two tenants with distinct markers, send interleaved requests over the same connection pool, and confirm zero cross-talk.

### 7.3 Row-Level Security

If the database supports Row-Level Security (RLS), test:

- Policies are enabled on the right tables and right application roles.
- Tenant context is set inside the transaction prior to queries.
- Connection pools reset session variables after transactions.
- Application roles lack unintended `BYPASSRLS` privileges.
- Batch jobs, stored procedures, and migrations do not inadvertently bypass policies.

RLS is defense-in-depth, not a replacement for application-layer authorization. Tests must prove both database policies and business permission controls work.

## 8. Caching, Search, Files, and Asynchronous Processing

### Caching

Cache keys must include tenant whenever data is tenant-scoped. For example:

~~~text
document:tenant-a:doc-100
document:tenant-b:doc-100
~~~

Test the same resource key across two tenants. Send A's request first, then B's; confirm B does not receive A's entry. Repeat in order B then A to catch cache poisoning or key bugs. Inspect object caches, query-result caches, permission-decision caches, and CDN/gateway caches if present.

### Search and Analytics

Search queries must apply tenant filters server-side. Never rely on browser-supplied filters. Test:

- Keywords appearing only in B's data never show up for user A.
- Facets, counts, autocomplete, and suggestions do not reveal document names or counts from B.
- Dashboards and summary reports count only permitted data.
- Large exports do not drop tenant filters on subsequent pages.

### Object Storage

File paths should include tenant or use server-side mappings. Knowing an object key must not suffice to download a file. With signed URLs, test that user A cannot request a URL for B's file; issued URLs must have bounded lifetimes and appropriate permissions. Never log signed URLs or credentials.

### Message Queues and Background Jobs

Events must carry tenant context from a trusted source and bind to the corresponding resource. Consumers must verify events, processing permissions, and tenant ownership before acting. Never trust a `tenantId` field inside a message merely because the JSON is well-formed.

Run jobs A and B interleaved on the same worker pool. Verify context is passed explicitly and never leaks via thread reuse, coroutines, callbacks, or retries. If job A fails, cleanup must clear context before the worker picks up job B.

## 9. Error Responses and Anti-Enumeration

When user A requests an object belonging to B, the API may return `403 Forbidden` or `404 Not Found` depending on the contract and requirements against disclosing object existence. Whichever is chosen, keep it consistent across read, edit, delete, export, and batch endpoints. Never return bodies containing tenant owners, customer names, metadata, or clues confirming the object exists in another tenant.

Distinguish:

- `401 Unauthorized`: missing valid credentials or invalid token.
- `403 Forbidden`: authenticated, yet denied the action per contract.
- `404 Not Found`: resource does not exist or is intentionally hidden to avoid disclosure.

Tests must not assert only status codes. Inspect bodies, headers, response timing if enumeration is a risk, audit events, and absence of side effects. Ensure error responses never expose internal IDs or other tenants' data.

## 10. Common Testing Pitfalls

| Pitfall | Why Simple Tests Miss It | How to Catch It |
|---|---|---|
| Checking only roles | Both A and B have `ADMIN` roles | Use the same role in both tenants and test cross-access |
| Trusting tenant from request | Tests always send the matching tenant | Tamper with headers, paths, queries, and bodies to point to another tenant |
| Querying by ID alone | Test IDs do not collide across tenants | Use identical local IDs in A/B or inspect SQL predicates |
| Testing only detail APIs | List/search/export endpoints use different code paths | Test every query and aggregation path |
| Cache key missing tenant | Tests run single-tenant or cold caches | Run A/B sequentially in both orders |
| Context leaking across threads | Tests run sequentially on one thread | Run concurrently and reuse worker/thread pools |
| Jobs trusting tenant in payload | Test events are always built by valid producers | Send forged events or tenant-resource mismatches |
| Testing only reads | Write paths use different queries | Try cross-tenant create/update/delete/bulk operations |
| Stale memberships in tokens | Never tests membership revocation | Revoke membership then call API per freshness policy |
| Conflating platform admin and tenant admin | Same role name | Separate platform-wide privileges from tenant-scoped privileges |

## 11. Regression Testing Plan

A regression suite can be organized in layers:

1. **Unit tests:** tenant selection policies, membership checks, object authorization, and tenant-aware cache keys.
2. **Repository integration tests:** real queries across at least two tenants, including reads, writes, joins, counts, and bulk operations.
3. **API integration tests:** A's token calling endpoints with B's resources; confirm rejection and zero side effects.
4. **Infrastructure tests:** caches, search, object storage, queues, and worker pools never mix tenant contexts.
5. **Concurrency tests:** parallel A/B requests sharing connection pools/caches/workers without leaking data.
6. **Regression tests:** every cross-tenant bug ever discovered gets a dedicated fixture and reproduction test.

For systems with many endpoints, build a shared contract test: create a Tenant A principal, create a Tenant B resource, call the endpoint with B's ID, and assert the response and data state. This contract should cover each operation type and any approved business exceptions.

## 12. Pre-Release Checklist

- [ ] Tenant context comes from a verified token or server-side validated membership.
- [ ] Client-supplied tenant values cannot override trusted context.
- [ ] Every object operation checks both tenant ownership and action permissions.
- [ ] Fixtures include at least two tenants with distinct marker data.
- [ ] Tested single reads, lists, search, counts, exports, creates, updates, deletes, and batches.
- [ ] Repository queries, JOINs, bulk operations, and pagination all enforce tenant predicates.
- [ ] Cache keys, search filters, object storage, and signed URLs are tenant-bound.
- [ ] Queue events and background jobs verify tenant-resource mappings.
- [ ] Tested membership revocation and multi-tenant users.
- [ ] Tested concurrent requests and connection/thread reuse.
- [ ] Error responses do not leak data or existence of another tenant's resources.
- [ ] Platform-wide administrators are separated and tested under their own policy.

## Key Takeaways

**Authenticating the right user is not enough to guarantee tenant isolation.** Every access must bind a verified identity to a trusted tenant context, an action, and a specific resource. Strong tests require at least two tenants, cross-access attempts across every data path, and post-operation state verification. Tenant filters must hold end-to-end across APIs, services, databases, caches, search, file storage, and background processing.

### References

- OWASP API Security Top 10 — API1: Broken Object Level Authorization (BOLA): https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/
- OWASP Authorization Cheat Sheet — checking permissions on every request and deny-by-default principle: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- IETF RFC 7519 — JSON Web Token (JWT), registered claims and token verification: https://www.rfc-editor.org/rfc/rfc7519
- IETF RFC 9700 — Best Current Practice for OAuth 2.0 Security: https://www.rfc-editor.org/rfc/rfc9700
