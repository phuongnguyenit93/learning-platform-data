# Test Users, Roles, Tenants, and Resources with Explicit Identifiers

> **Chapter:** Data and Isolation  
> **Module:** SPRING_SECURITY_TESTING — verifying authentication, authorization, and real HTTP protection with spring-security-test on Servlet and Reactive applications.

## 1. Why Must Test Data Have Explicit Identifiers?

A security test typically creates several related objects: users, roles, tenants, resources, and authentication credentials. If every test uses the username `user`, role `USER`, a default tenant, and a single shared record, it is very hard to tell why a request was accepted or rejected. A test might pass due to leftover data from a previous run, or fail randomly when executed in parallel.

In multi-tenant applications, explicit identification is even more critical. Two users can have the same role yet belong to different tenants; two resources can be of the same type yet have different owners; a user may be allowed to read data within their own tenant but must not access another tenant's data. If fixtures do not reflect these distinctions, the tests fail to prove security boundaries.

A good test dataset should clearly answer:

- **Who is making the call?** Which subject/user ID, and what type of principal?
- **What permissions do they have?** Which specific roles and authorities?
- **Which tenant are they operating in?** How is the tenant determined from the verified identity or membership?
- **Which resource is being accessed?** What are the resource ID, owning tenant, and owner ID?
- **Which relationship is the test verifying?** Same tenant, cross-tenant, same owner, or different owner?

In the **SPRING_SECURITY_TESTING** module, test data is part of the evidence for authentication and authorization. MockMvc and WebTestClient can construct a mock SecurityContext, but a test is only meaningful when identity, permissions, tenant, and resource are defined clearly enough to explain the outcome.

After this lesson, you will be able to:

1. Design user, role, tenant, and resource fixtures with stable IDs.
2. Distinguish between roles, authorities, tenant membership, and resource ownership.
3. Write positive and negative tests for same-tenant, cross-tenant, and cross-owner scenarios.
4. Choose the right Spring Security Test utility for a simple principal, `UserDetails`, or a JWT with a tenant claim.
5. Isolate data between tests, avoiding order dependencies and state leakage during parallel execution.

## 2. Identification Model for a Security Test

A fixture should represent at least four data layers:

| Layer | Example Identifier | Security Meaning |
| --- | --- | --- |
| User | `user-alice` | The principal/subject sending the request |
| Role and authority | `ROLE_TENANT_ADMIN`, `document:read` | User type and permitted action |
| Tenant | `tenant-red` | Data scope in which the user is operating |
| Resource | `doc-red-001`, owner `user-bob` | Target object being accessed and ownership relationship |

You can add membership, client ID, organization, project, or account depending on the product model. The key is that IDs make their relationships obvious without guesswork.

### 2.1. Role Is Not Synonymous with Tenant

A role describes a permission group or function. A tenant describes a data scope. For example:

- Alice has `ROLE_TENANT_ADMIN` in `tenant-red`.
- Carol also has `ROLE_TENANT_ADMIN`, but belongs to `tenant-blue`.
- Both can administer their own tenant; having the same role does not allow Alice to administer Carol's tenant.

A test using only `@WithMockUser(roles = "TENANT_ADMIN")` is not enough to verify tenant isolation. It creates the `ROLE_TENANT_ADMIN` authority, but does not automatically provide a tenant ID or membership.

### 2.2. Authority Is Not Synonymous with Ownership

An authority such as `document:read` may allow performing a read operation in general. The server still needs to determine **which specific documents** the user is allowed to read.

Example policy:

- A tenant admin can read any document within their own tenant.
- A tenant member can only read documents they own.
- Nobody may read documents belonging to another tenant.

When testing, separate the same-tenant/different-owner case from the cross-tenant case. If you only create a single document per user, these two boundaries are easily conflated.

### 2.3. A Tenant ID in the Request Is Not Proof of Membership

A request may contain a tenant in the path, query, or header:

~~~http
GET /api/tenants/tenant-blue/documents/doc-blue-001
X-Tenant-ID: tenant-blue
~~~

Client-supplied values are merely requested data. The server must cross-check them against the tenant the principal is permitted to access or their verified membership. Never treat `X-Tenant-ID` as sole proof that the user belongs to that tenant.

With JWTs, the tenant can be placed in a claim such as `tenant_id` after the identity provider verifies membership. If a user belongs to multiple tenants, you must explicitly identify the active tenant and verify membership before using that claim as the query scope.

## 3. Designing Fixtures with Clear Relationships

Suppose an application manages documents for two tenants. Policy for this exercise:

- `tenant-red` has Alice as admin and Bob as member.
- `tenant-blue` has Carol as admin.
- Admins can read any document in their own tenant.
- Members can only read documents they own.
- Everyone is blocked from accessing another tenant.

| Subject | Username | Tenant | Role | Authority |
| --- | --- | --- | --- | --- |
| `user-alice` | `alice` | `tenant-red` | `ROLE_TENANT_ADMIN` | `document:read` |
| `user-bob` | `bob` | `tenant-red` | `ROLE_TENANT_MEMBER` | `document:read` |
| `user-carol` | `carol` | `tenant-blue` | `ROLE_TENANT_ADMIN` | `document:read` |

Resources:

| Resource ID | Owning Tenant | Owner | Purpose in Tests |
| --- | --- | --- | --- |
| `doc-red-alice-001` | `tenant-red` | `user-alice` | Alice's document |
| `doc-red-bob-001` | `tenant-red` | `user-bob` | Different owner, same tenant |
| `doc-blue-carol-001` | `tenant-blue` | `user-carol` | Document in another tenant |

With this fixture, tests can independently prove:

- Alice can read her own document.
- Alice (admin) can read Bob's document in the same tenant.
- Bob (member) can read his own document.
- Bob cannot read Alice's document if the member policy restricts by owner.
- Alice cannot read Carol's document because it is in a different tenant.
- Carol cannot read documents belonging to `tenant-red` despite having the same admin role.

If your product policy differs, adjust the expectations accordingly. The fixture structure should still preserve distinct relationships so each rule can be tested.

## 4. Naming Clear and Stable IDs

### 4.1. Use Relationship-Descriptive IDs

Test IDs should be short, readable, and stable:

~~~java
final class SecurityTestIds {

    static final String TENANT_RED = "tenant-red";
    static final String TENANT_BLUE = "tenant-blue";

    static final String ALICE_ID = "user-alice";
    static final String BOB_ID = "user-bob";
    static final String CAROL_ID = "user-carol";

    static final String ALICE_DOCUMENT = "doc-red-alice-001";
    static final String BOB_DOCUMENT = "doc-red-bob-001";
    static final String CAROL_DOCUMENT = "doc-blue-carol-001";

    private SecurityTestIds() {
    }
}
~~~

The ID names immediately tell the reader which tenant a resource belongs to and who owns it. If the database uses UUIDs, tests can still use fixed named UUIDs in the fixture; there is no need to generate random hard-to-trace IDs on every run.

### 4.2. Use a Factory Instead of Ad-Hoc Fixture Duplication

You can centralize data into a test fixture factory:

~~~java
record TestUser(
    String subject,
    String username,
    String tenantId,
    String role,
    String authority
) {}

record TestDocument(
    String id,
    String tenantId,
    String ownerId
) {}

final class SecurityFixtures {

    static final TestUser ALICE = new TestUser(
        "user-alice", "alice", "tenant-red",
        "ROLE_TENANT_ADMIN", "document:read");

    static final TestUser BOB = new TestUser(
        "user-bob", "bob", "tenant-red",
        "ROLE_TENANT_MEMBER", "document:read");

    static final TestUser CAROL = new TestUser(
        "user-carol", "carol", "tenant-blue",
        "ROLE_TENANT_ADMIN", "document:read");

    static final TestDocument ALICE_DOCUMENT = new TestDocument(
        "doc-red-alice-001", "tenant-red", "user-alice");

    static final TestDocument BOB_DOCUMENT = new TestDocument(
        "doc-red-bob-001", "tenant-red", "user-bob");

    static final TestDocument CAROL_DOCUMENT = new TestDocument(
        "doc-blue-carol-001", "tenant-blue", "user-carol");

    private SecurityFixtures() {
    }
}
~~~

A factory ensures tests share the same identification model. Avoid letting each test create a different Alice in another tenant or a document whose owner is inconsistent with its ID name.

### 4.3. Avoid Implicit Default Fixtures

Patterns that easily lead to broken tests:

- Creating a default user in `@BeforeAll` without specifying tenant/authority.
- Having a repository return the first document regardless of tenant.
- Using ID `1` across multiple resource types or tenants.
- Reusing the same username across multiple principals without distinguishing subjects.
- Assigning admin to every test to bypass authorization checks.
- Relying on data seeded by another test.

Make the required data explicit in the test or in the factory the test calls. A reader should know which principal and resource are being tested without hunting for a previously executed test.

## 5. Choosing SecurityContext Creation by Principal Type

Spring Security Test provides several utilities. Pick the one that matches the application's identity structure.

### 5.1. @WithMockUser for Simple Roles/Authorities

When you only need to check role-based rules:

~~~java
@Test
@WithMockUser(username = "alice", roles = "TENANT_ADMIN")
void adminCanOpenAdminPage() throws Exception {
    mvc.perform(get("/admin"))
        .andExpect(status().isOk());
}
~~~

`roles = "TENANT_ADMIN"` creates the `ROLE_TENANT_ADMIN` authority. If using `authorities`, provide the exact authority string, such as `document:read`; Spring does not automatically prepend the `ROLE_` prefix to authority values.

`@WithMockUser` fits simple role tests. It does not automatically create a custom principal, tenant claim, membership, or resource ownership. Do not use this annotation alone to prove tenant isolation.

### 5.2. @WithUserDetails When the App Uses UserDetailsService

If the application loads principals via `UserDetailsService`, `@WithUserDetails("alice")` can build the context using a real user fixture in the test context:

~~~java
@Test
@WithUserDetails("alice")
void authenticatedPrincipalComesFromUserDetailsService() throws Exception {
    mvc.perform(get("/api/profile"))
        .andExpect(status().isOk());
}
~~~

This approach is useful when a custom `UserDetails` holds the user ID, tenant membership, or application attributes. You must seed user `alice` before the test runs and ensure `UserDetailsService` retrieves the right fixture record. If multiple users share the same username across tenants, usernames must be uniquely identified or the lookup must have a trusted tenant context.

### 5.3. Test JWTs When Tenant Resides in a Claim

With an OAuth2 Resource Server, the tenant may live in a verified JWT claim. Spring Security Test lets you construct a mock JWT to test authorization without calling an identity provider:

~~~java
mvc.perform(get("/api/tenants/tenant-red/documents/doc-red-alice-001")
        .with(jwt()
            .jwt(token -> token
                .subject("user-alice")
                .claim("tenant_id", "tenant-red"))
            .authorities(
                new SimpleGrantedAuthority("ROLE_TENANT_ADMIN"),
                new SimpleGrantedAuthority("document:read"))))
    .andExpect(status().isOk());
~~~

This test builds a mock JWT with a specific subject, tenant claim, and authorities. It does not verify JWT signatures, issuer, audience, or the actual token issuance process; those require separate tests for the decoder/resource server or appropriate integration tests.

For session-based applications with a custom principal holding a tenant ID, use `@WithUserDetails` or a custom `@WithSecurityContext` to construct the principal with the exact type. Match the context setup to the application's authentication model instead of forcing every principal type into `@WithMockUser`.

## 6. Enforcing Tenant Scope at the Data Query Layer

Tenant isolation must be enforced on the server and at the data access layer. A key pattern is querying resources by both ID and tenant ID:

~~~java
interface DocumentRepository {
    Optional<Document> findByIdAndTenantId(
        String documentId,
        String tenantId
    );
}
~~~

Tenant-scoped query:

~~~sql
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE id = :documentId
  AND tenant_id = :tenantId;
~~~

If you only call `findById(documentId)` and check the tenant inconsistently in another layer, a different code path could forget the check and leak data. You can use repository methods, database row-level security, or an appropriate tenant filter mechanism, but tests must prove that the actual query always restricts to the right tenant.

### 6.1. Take Tenant from the Principal, Not Arbitrarily from the Request

A service can receive the verified tenant from the security context:

~~~java
Document loadDocument(
        String authenticatedTenantId,
        String documentId) {
    return repository.findByIdAndTenantId(
            documentId, authenticatedTenantId)
        .orElseThrow(DocumentNotFoundException::new);
}
~~~

If an endpoint accepts a tenant in the path, compare it against the verified active tenant before querying. On mismatch, return a response according to an agreed policy—typically 403 or 404 depending on whether you want to avoid disclosing the resource's existence.

### 6.2. Tenant Membership Can Be More Than One

A user may belong to multiple tenants. In that case, do not treat a single `tenant_id` in a profile as a universal model. The application can use:

- An active tenant claim issued by the authentication system after verifying membership.
- A membership repository verifying whether the subject belongs to the requested tenant.
- A server-validated tenant selector before setting the tenant context.

Tests should cover a user belonging to both tenant A and B, currently active in A, requesting a resource in B. The outcome must follow the active-tenant policy and must not implicitly widen access just because the user holds multiple memberships.

## 7. Test Matrix for User, Role, Tenant, and Owner

Using the fixtures from section 3, a test matrix might look like:

| Principal | Resource Tenant | Owner | Policy | Expected |
| --- | --- | --- | --- | --- |
| Alice, tenant admin | tenant-red | Alice | Admin reads within tenant | Allow |
| Alice, tenant admin | tenant-red | Bob | Admin reads within tenant | Allow |
| Bob, tenant member | tenant-red | Bob | Member reads own document | Allow |
| Bob, tenant member | tenant-red | Alice | Different owner | Deny |
| Alice, tenant admin | tenant-blue | Carol | Different tenant | Deny |
| Carol, tenant admin | tenant-red | Alice | Different tenant | Deny |
| Principal missing tenant claim | tenant-red | Alice | Unknown tenant | Deny |
| Principal missing `document:read` | tenant-red | Self | Missing authority | Deny |

Test both single-resource and collection endpoints. List/search/count/export endpoints can still leak cross-tenant data even when detail endpoints are protected.

### 7.1. Denial Categories to Keep Separate

Do not collapse every failure case into a single 403 test:

- Unauthenticated: typically 401 or redirect per entry point.
- Missing authority: typically 403.
- Tenant mismatch: 403 or 404 per policy.
- Resource not in tenant: typically 404 if avoiding resource existence disclosure.
- Same tenant, different owner: 403/404 per owner policy.
- Missing tenant claim or membership: reject before querying data.
- Non-existent resource: 404.

Exact status codes depend on the API contract. What matters is that tests verify the exact cause and do not inadvertently leak data.

## 8. MockMvc: Testing Tenant and Owner with JWT Fixtures

The examples below assume the API exposes:

`GET /api/tenants/{tenantId}/documents/{documentId}`

The server extracts the active tenant from a verified JWT claim, checks the path tenant, and queries the document by both document ID and tenant ID. Policy: tenant admin reads any document in the tenant; tenant member reads only documents they own.

### 8.1. Tenant Admin Reads a Document in Their Own Tenant

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class TenantDocumentSecurityTests {

    @Autowired
    MockMvc mvc;

    @Test
    void tenantAdminCanReadDocumentInsideOwnTenant() throws Exception {
        mvc.perform(get(
                "/api/tenants/tenant-red/documents/doc-red-bob-001")
            .with(jwt()
                .jwt(token -> token
                    .subject("user-alice")
                    .claim("tenant_id", "tenant-red"))
                .authorities(
                    new SimpleGrantedAuthority("ROLE_TENANT_ADMIN"),
                    new SimpleGrantedAuthority("document:read"))))
            .andExpect(status().isOk());
    }
}
~~~

Alice reads Bob's document because the policy allows a tenant admin to read within the same tenant. If your actual policy requires ownership even for admins, adjust the expectation and service rule accordingly.

### 8.2. Tenant Admin Cannot Read Another Tenant's Document

~~~java
@Test
void tenantAdminCannotReadAnotherTenantDocument() throws Exception {
    mvc.perform(get(
            "/api/tenants/tenant-blue/documents/doc-blue-carol-001")
        .with(jwt()
            .jwt(token -> token
                .subject("user-alice")
                .claim("tenant_id", "tenant-red"))
            .authorities(
                new SimpleGrantedAuthority("ROLE_TENANT_ADMIN"),
                new SimpleGrantedAuthority("document:read"))))
        .andExpect(status().isForbidden());
}
~~~

This test verifies both the path tenant and the tenant claim. If the API chooses to return 404 to avoid disclosing the tenant/resource, assert 404 per that contract. Never accept a 200 response or any data from `tenant-blue`.

### 8.3. Member Cannot Read Another Owner's Document in the Same Tenant

~~~java
@Test
void tenantMemberCannotReadOtherUsersDocumentInSameTenant()
        throws Exception {
    mvc.perform(get(
            "/api/tenants/tenant-red/documents/doc-red-alice-001")
        .with(jwt()
            .jwt(token -> token
                .subject("user-bob")
                .claim("tenant_id", "tenant-red"))
            .authorities(
                new SimpleGrantedAuthority("ROLE_TENANT_MEMBER"),
                new SimpleGrantedAuthority("document:read"))))
        .andExpect(status().isForbidden());
}
~~~

Unlike the cross-tenant test, this case is same-tenant but different-owner. Separating the two tests clarifies whether the tenant policy or the ownership policy is being enforced.

### 8.4. Missing Tenant Claim Must Be Denied

~~~java
@Test
void principalWithoutTenantClaimCannotReadTenantResource()
        throws Exception {
    mvc.perform(get(
            "/api/tenants/tenant-red/documents/doc-red-alice-001")
        .with(jwt()
            .jwt(token -> token.subject("user-alice"))
            .authorities(
                new SimpleGrantedAuthority("ROLE_TENANT_ADMIN"),
                new SimpleGrantedAuthority("document:read"))))
        .andExpect(status().isForbidden());
}
~~~

The application must define the behavior when the tenant claim is missing or invalid. Do not fall back to a default tenant or take the tenant from the path to fill in a missing claim.

### 8.5. Missing Authority Even When Tenant Matches

~~~java
@Test
void correctTenantWithoutReadAuthorityIsDenied() throws Exception {
    mvc.perform(get(
            "/api/tenants/tenant-red/documents/doc-red-alice-001")
        .with(jwt()
            .jwt(token -> token
                .subject("user-alice")
                .claim("tenant_id", "tenant-red"))
            .authorities(
                new SimpleGrantedAuthority("ROLE_TENANT_ADMIN"))))
        .andExpect(status().isForbidden());
}
~~~

This test proves that tenant membership does not replace the action's authority. A user with a valid tenant who lacks `document:read` must still be denied.

## 9. WebTestClient: Same Fixtures, Testing on Reactive

For WebFlux, Spring Security Test provides `mockJwt()` to construct a mock JWT principal. Example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockJwt;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveTenantDocumentSecurityTests {

    @Autowired
    WebTestClient client;

    @Test
    void tenantAdminCanReadOwnTenantDocument() {
        client.mutateWith(mockJwt()
                .jwt(token -> token
                    .subject("user-alice")
                    .claim("tenant_id", "tenant-red"))
                .authorities(
                    new SimpleGrantedAuthority("ROLE_TENANT_ADMIN"),
                    new SimpleGrantedAuthority("document:read")))
            .get()
            .uri("/api/tenants/tenant-red/documents/doc-red-bob-001")
            .exchange()
            .expectStatus().isOk();
    }

    @Test
    void tenantAdminCannotReadOtherTenantDocument() {
        client.mutateWith(mockJwt()
                .jwt(token -> token
                    .subject("user-alice")
                    .claim("tenant_id", "tenant-red"))
                .authorities(
                    new SimpleGrantedAuthority("ROLE_TENANT_ADMIN"),
                    new SimpleGrantedAuthority("document:read")))
            .get()
            .uri("/api/tenants/tenant-blue/documents/doc-blue-carol-001")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

These tests need the same fixtures in the repository or test database used by Servlet tests. WebTestClient must execute through `SecurityWebFilterChain`; binding directly to a controller without security configuration does not prove tenant authorization.

### 9.1. Reactive Tenant Context Should Not Rely on ThreadLocal

In a Reactive application, a request may switch threads during processing. A `ThreadLocal` used to store the tenant may not follow the request across operators or may leak between processing threads if mismanaged.

If the application uses Reactor Context or a reactive tenant context mechanism, tests must construct the request/security context in the framework-supported way and verify the tenant propagates throughout the pipeline. Never use Servlet tests with `ThreadLocal` as proof for WebFlux.

## 10. Isolating Data Between Tests

### 10.1. Each Test Must Set Up Its Own Required Fixtures

A test should not rely on another test having created Alice, `tenant-red`, or a document. You can seed fixtures in `@BeforeEach` using a factory, repository test helper, or explicit SQL script.

A typical sequence:

1. Clear or create an isolated test data namespace.
2. Create tenants and memberships.
3. Create user/principal fixtures.
4. Create resources with explicit tenant/owner.
5. Execute the request through the security filter chain.
6. Assert status, body, and that no unintended data modifications occurred.
7. Clean up fixtures after the test or roll back via a verified mechanism.

### 10.2. Transaction Rollback Does Not Always Isolate Requests

`@Transactional` on a test can roll back data created within the same transaction. However, requests through the server, async processing, `REQUIRES_NEW`, worker threads, or separate connections may run in different transactions. With Reactive/R2DBC, transaction context also has its own mechanics and should not be inferred from synchronous JDBC tests.

Verify the application's transaction boundaries. If the request does not participate in the test transaction, use separate fixture namespaces and explicit cleanup. Do not assume annotating every test with `@Transactional` automatically cleans up all side effects.

### 10.3. Avoid Sharing Mutable Fixtures

Do not share the same mutable entity across multiple parallel tests. One test changing a tenant, role, or owner can cause another test to observe invalid data.

You can use:

- Immutable fixtures (records/constants).
- Per-test unique IDs when tests run in parallel.
- Separate database schemas/containers or per-test-run namespaces.
- Conditional cleanup scoped by test namespace.
- A repository factory creating fresh records per test.

If stable IDs are shared, ensure each test has strong enough transaction/cleanup/isolation guarantees to prevent data contention. When parallel execution is enabled, explicitly test that isolation mechanism.

### 10.4. Clean Up SecurityContext and Tenant Context

Spring Security Test normally sets up and clears `SecurityContext` via its test listener lifecycle. If you manually set `SecurityContextHolder`, you must restore or clear the context after the test. With a custom `ThreadLocal`-based tenant context, always clean up in a `finally` block or the appropriate filter lifecycle.

In Reactive, use per-request Reactor Context rather than global state. Tests should send two requests with two different tenants sequentially and in parallel to detect context leakage.

## 11. Testing List, Search, and Aggregates, Not Only Detail Endpoints

A detail endpoint might already use `findByIdAndTenantId`, while a list endpoint still queries all records:

~~~sql
-- Query missing tenant scope
SELECT id, tenant_id, owner_id, title
FROM documents
ORDER BY created_at DESC;
~~~

The query must restrict by tenant:

~~~sql
SELECT id, tenant_id, owner_id, title
FROM documents
WHERE tenant_id = :authenticatedTenantId
ORDER BY created_at DESC;
~~~

Check the following data surfaces:

| Surface | Risk if Tenant/Owner Scope Is Missing |
| --- | --- |
| Detail | Direct read of another tenant's resource |
| List/search | Mixing data from multiple tenants |
| Count/summary | Leaking counts or activity of other tenants |
| Export/download | Bulk download of out-of-scope data |
| Update/delete | Modifying or deleting another tenant's resource |
| Nested resource | Accessing a child resource via a parent ID from another tenant |
| Cache | Returning a previous tenant's response to a subsequent tenant |
| Event/message | Publishing events or processing jobs for the wrong tenant |

Do not assert only the HTTP status. For negative tests, verify that the response body contains no data from other tenants and the database has no unintended changes.

## 12. Choosing Status Codes and Avoiding Resource Existence Disclosure

When a `tenant-red` user requests a document belonging to `tenant-blue`, the API may return 403 or 404:

- **403 Forbidden:** indicates the identity is known but not permitted to perform the action.
- **404 Not Found:** can be used to avoid disclosing that a resource exists outside the caller's scope.

Both can be valid choices when applied consistently without creating obvious side channels. For example, if a non-existent resource returns 404 while another tenant's resource returns 403, a caller can infer which IDs exist. Some systems intentionally return 404 for both cases.

Tests should document the API contract and verify:

- Status code according to policy.
- Error code/message does not disclose tenant, owner, or content.
- Response times do not show stark differences if the system requires anti-enumeration guarantees.
- No sensitive data in responses, logs, or events.

Do not turn every error into 404 solely to hide information; the choice must fit UX, auditing, and the API contract.

## 13. Common Fixture Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Every test uses `@WithMockUser` with the same role | Fails to test tenant/custom principal | Create JWT/`UserDetails` fixtures with tenant |
| Implicit default tenant | Tests do not know which data scope applies | Assign tenant ID explicitly |
| Resources without an owner | Misses ownership policy | Assign owner ID to fixtures |
| Conflating user and tenant with role | Hard to distinguish membership and authority | Store each attribute as a separate field |
| Using request header as tenant identity | Client can choose its own data scope | Verify tenant via principal/membership |
| Testing only detail endpoints | List/export/count can leak data | Test every query surface |
| Shared seed data across tests | Order dependency and flaky failures | Independent fixtures and cleanup |
| Asserting only status in tests | Body might return wrong tenant data | Assert body, owner, tenant, and side effects |
| Using `ThreadLocal` for Reactive context | Tenant can leak between requests | Use Reactor Context / proper reactive mechanism |

## 14. Recommended Test Matrix

| ID | Principal | Resource | Condition | Expected |
| --- | --- | --- | --- | --- |
| DATA-01 | Alice, tenant-red admin | Alice, tenant-red | Same tenant, valid role | Allow |
| DATA-02 | Alice, tenant-red admin | Bob, tenant-red | Same tenant, admin allowed to read | Allow |
| DATA-03 | Bob, tenant-red member | Bob, tenant-red | Valid owner | Allow |
| DATA-04 | Bob, tenant-red member | Alice, tenant-red | Different owner | Deny |
| DATA-05 | Alice, tenant-red admin | Carol, tenant-blue | Different tenant | Deny |
| DATA-06 | Carol, tenant-blue admin | Alice, tenant-red | Different tenant, same role | Deny |
| DATA-07 | Alice, missing tenant claim | Alice, tenant-red | Unknown tenant | Deny |
| DATA-08 | Alice, tenant-red | Alice, tenant-red | Missing `document:read` | Deny |
| DATA-09 | Alice, tenant-red | List tenant-red | Only `tenant-red` data | No records from other tenants |
| DATA-10 | Alice, tenant-red | Count/export | Only `tenant-red` data | No leaked counts or files |
| DATA-11 | Multi-tenant user | Non-active tenant resource | Membership does not imply active scope | Deny or require tenant selection |
| DATA-12 | Two concurrent requests | Two different tenants | No context leakage | Each response matches its tenant |

Run negative cases with both status and body/data assertions. For state-changing endpoints, inspect the database after the request to confirm resources in other tenants were not updated or deleted.

## 15. Lab Exercise and Completion Criteria

Build a fixture suite for a document management application with two tenants:

- `tenant-red`: Alice is `ROLE_TENANT_ADMIN`, Bob is `ROLE_TENANT_MEMBER`.
- `tenant-blue`: Carol is `ROLE_TENANT_ADMIN`.
- Each user has a distinct subject/user ID.
- Create three documents: Alice's document and Bob's document in `tenant-red`, and Carol's document in `tenant-blue`.
- The document read authority is `document:read`.

Carry out the following:

1. Create a fixture factory with explicit tenant ID, subject, role, authority, resource ID, and owner ID.
2. Write `@WithMockUser` tests for simple role-only rules; note the limitation when principals require a tenant claim.
3. Write MockMvc tests using `jwt()` to mock the subject and `tenant_id`.
4. Write WebTestClient tests using `mockJwt()` for the same tenant admin/member cases.
5. Verify that admin Alice can read Bob's document in the same tenant, and member Bob cannot read Alice's document if the policy restricts by owner.
6. Verify that Alice cannot read Carol's document in another tenant even though both hold the admin role.
7. Test missing tenant claim, missing authority, and tenant path mismatch.
8. Verify that list/search/count/export return only data belonging to the active tenant.
9. Run tests independently and in parallel; verify fixtures/cleanup have no order dependencies.
10. If the application is Reactive, verify that the tenant context does not leak between requests.

**Completion criteria:** every test explicitly identifies the principal, role/authority, tenant, and resource/owner; positive and negative cases prove same-tenant, cross-tenant, and cross-owner boundaries; test data is created and cleaned up independently; MockMvc/WebTestClient run through the real security chain.

**Key takeaway:** a matching role is not enough to prove access to a resource. Multi-tenant security tests must explicitly identify the user, permissions, active tenant, resource, and owner, then verify those relationships across both single-resource endpoints and aggregate data queries.
