# Testing Authorization by Object, Tenant, Property, and Function

An API can validate JWTs successfully, check `USER` or `ADMIN` roles, and run correct business logic, yet still let users read or alter someone else's data. For instance: Alice logs in legitimately and swaps `projectId` in the URL for Bob's project ID; a tenant admin accesses another tenant's reports; a regular user injects `"role":"ADMIN"` into JSON to escalate privileges; or a caller hits an admin-only endpoint directly even though its button is hidden in the UI.

In the **Testing** chapter of the **INTEGRATION_API_REST** module, this lesson focuses on testing **authorization** across four levels: **object**, **tenant**, **property/field**, and **function**. Learners build permission matrices, verify HTTP contracts, and write automated tests with Java, Spring Security, MockMvc, and a database.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish authentication from authorization, and recognize BOLA/IDOR, tenant isolation, BOPLA, and BFLA.
2. Design a `subject × tenant × resource × action × property` matrix covering both allowed and denied cases.
3. Test object ownership, ACLs, memberships, per-tenant roles, nested paths, batch/list endpoints, and field-level read/write permissions.
4. Verify HTTP `401`, `403`, `404`, `200/204`, bodies, persistence state, and side effects—never status alone.
5. Use Spring Security Test to simulate identities at the web layer and structure integration tests proving enforcement truly runs.
6. Spot blind spots from fake JWTs, mocked services, caching, non-atomic checks, and membership changes mid-request.

## 2. Four Authorization Axes Commonly Missed

| Axis | Question the Backend Must Answer | Common Vulnerability | Negative Test Example |
|---|---|---|---|
| **Object** | Is this user allowed to act on **this specific record**? | BOLA (Broken Object Level Authorization), IDOR | Alice guesses Chloe's private project ID in the same tenant |
| **Tenant** | Are data and permissions scoped to the **accessed tenant**? | Cross-tenant data access / tenant escape | Tenant B admin changes the URL to tenant A |
| **Property** | Who may **read** or **write** each attribute of an object? | BOPLA (Broken Object Property Level Authorization), mass assignment | Sending `ownerId`, `tenantId`, or `billingAccountNumber` in PATCH |
| **Function** | Is this principal allowed to **invoke this action/endpoint**? | BFLA (Broken Function Level Authorization) | Viewer calls `POST /reports/export` or `DELETE /projects/{id}` |

In OWASP API Security Top 10 (2023), these map to API1:2023 **Broken Object Level Authorization**, API3:2023 **Broken Object Property Level Authorization**, and API5:2023 **Broken Function Level Authorization**. They are related yet distinct: permission to view a project **does not** imply permission to edit it; permission to edit a project **does not** imply permission to change `ownerId`; being tenant A admin **does not** make someone tenant B admin.

An allow decision should evaluate full context:

```text
allow(subject, action, resource, tenant, property, context)
  = authenticated(subject)
    AND validTenantMembership(subject, tenant)
    AND resource.tenantId == tenant
    AND canAccessObject(subject, resource)
    AND canPerformFunction(subject, action, tenant)
    AND canAccessProperty(subject, action, property, resource)
    AND businessPreconditionsSatisfied
```

This formula is a mental model, not advice to cram all predicates into one giant expression. In real apps, enforcement is distributed sensibly across filters/controllers, service policies, and DB queries/updates; tests must span all of those layers.

**Identifiers are not permissions:** random UUIDs hinder guessing but never replace authorization. Signed JWTs, `USER` roles, `tenantId` in URLs, or possessing a valid token never by themselves prove access to individual resources.

## 3. Building Consistent Fixtures Before Testing

Consider a multi-tenant project management API with these endpoints:

```http
GET    /api/tenants/{tenantId}/projects
GET    /api/tenants/{tenantId}/projects/{projectId}
PATCH  /api/tenants/{tenantId}/projects/{projectId}
GET    /api/tenants/{tenantId}/projects/{projectId}/billing
POST   /api/tenants/{tenantId}/reports/export
DELETE /api/tenants/{tenantId}/projects/{projectId}
```

**Fixed sample data:**

| Label | Tenant | Subject | Role in Tenant | Relationship to Projects |
|---|---|---|---|---|
| Alice | A | `alice` | `EDITOR` | Owner of project P1 |
| Bob | A | `bob` | `VIEWER` | Shared **read** ACL on P1 |
| Chloe | A | `chloe` | `EDITOR` | Owner of P2; no ACL on P1 |
| Admin A | A | `admin-a` | `TENANT_ADMIN` | Manages tenant A's projects |
| Dave | B | `dave` | `TENANT_ADMIN` | Owner of P3 in B; not a member of A |
| Mallory | None | `mallory` | No membership | No access to A or B |

Resources:

- **P1:** `tenantId=A`, `owner=alice`, name `"Portal"`, normal description, plus sensitive `billingAccountNumber`.
- **P2:** `tenantId=A`, `owner=chloe`, name `"Analytics"`.
- **P3:** `tenantId=B`, `owner=dave`, name `"Inventory"`.

Authorization contract for this example:

- `GET project`: owner, user with shared read ACL, or **same-tenant** `TENANT_ADMIN` may read public fields.
- `PATCH project`: owner with `EDITOR` role, or same-tenant `TENANT_ADMIN`, may update `name`/`description`.
- `GET project/billing`: only same-tenant `TENANT_ADMIN` with matching scope may read masked/restricted billing details.
- `POST reports/export` and `DELETE project`: only same-tenant `TENANT_ADMIN` with the matching functional permission.
- No ordinary update endpoint permits clients to change `tenantId`, `ownerId`, `status`, `billingAccountNumber`, or membership roles.
- For resources outside visibility scope, the API consistently returns `404` to conceal existence. If a user can see an object yet lacks permission for an action, the API may return `403`. This is an **example contract policy**; other APIs may choose `403` consistently as long as data never leaks and tests match the policy.

Fixtures must distinguish at least two scenarios: **foreign tenant** and **same tenant without object ACL**. Creating only two users in two tenants misses bugs where membership is checked but object ACL/ownership is skipped.

## 4. Designing an Authorization Test Matrix

Minimum matrix for P1:

| Subject | GET P1 | PATCH P1 (name) | GET P1/billing | Export tenant A |
|---|---|---|---|---|
| Alice (A/EDITOR, owner) | Allow | Allow | Deny | Deny |
| Bob (A/VIEWER, read ACL) | Allow | Deny | Deny | Deny |
| Chloe (A/EDITOR, no ACL) | Deny | Deny | Deny | Deny |
| Admin A (A/TENANT_ADMIN) | Allow | Allow | Allow | Allow |
| Dave (B/TENANT_ADMIN) | Deny | Deny | Deny | Deny |
| Mallory (no membership) | Deny | Deny | Deny | Deny |
| No access token | `401` | `401` | `401` | `401` |

**Every "subject + action" pair must also run across multiple IDs:** P1 in A, P2 in A, and P3 in B. For write operations, check **database state before and after**. For endpoints emitting events, exporting reports, or sending emails, confirm **zero side effects** when denied.

Store matrices as data sources for parameterized tests. Do not cram every rule into one massive test method: group tests by object, tenant, property, and function axes so any failure pinpoints the vulnerability class.

### 4.1. Cases Required for Every Resource

1. **Positive case:** authorized caller succeeds and receives only allowed fields.
2. **Same-tenant foreign object:** caller holds tenant membership without ownership or ACL.
3. **Cross-tenant object:** caller holds high privileges in B while targeting A's resource ID.
4. **Path spoofing:** `tenantId` in URL differs from the object's true `tenant_id`, even if the user belongs to both A and B.
5. **Method variations:** try `GET`, `PATCH`, `PUT`, `DELETE`, `POST`, including bulk/nested routes if exposed.
6. **Denied mutations:** DB, audit/queues, emails, payments, and webhooks remain untouched on rejection.
7. **Post-change policies:** after revoking membership/ACL or transferring ownership, new requests enforce the updated policy within system latency bounds.

Also test `HEAD` when generated from `GET` and `OPTIONS` if custom routes or sensitive metadata exist. HTTP `405 Method Not Allowed` on unsupported methods **does not prove** supported methods are protected.

## 5. Testing Object-Level Authorization: BOLA/IDOR

### 5.1. Common Vulnerability Pattern

Controller checking authentication only:

```java
@GetMapping("/api/tenants/{tenantId}/projects/{projectId}")
public ProjectResponse get(@PathVariable UUID tenantId,
                           @PathVariable UUID projectId) {
    return mapper.toResponse(
            projectRepository.findById(projectId).orElseThrow());
}
```

Here `tenantId` is accepted yet **never used to scope the query**, and no owner/ACL check runs. Any authenticated user can swap `projectId` to view other people's data.

A subtler bug checks `project.tenantId == tenantId` while forgetting the **subject's** permission on that tenant and project. Even when both tenant checks pass, Chloe must still be barred from viewing P1 without an ACL.

### 5.2. Service-Layer Enforcement Pattern

The snippet assumes `TenantMembershipRepository`, `ProjectRepository`, and `ProjectAclRepository` methods implemented by the app, with Spring Security verifying bearer tokens:

```java
@Service
public class ProjectQueryService {
    private final TenantMembershipRepository memberships;
    private final ProjectRepository projects;
    private final ProjectAclRepository acls;

    public ProjectQueryService(TenantMembershipRepository memberships,
                               ProjectRepository projects,
                               ProjectAclRepository acls) {
        this.memberships = memberships;
        this.projects = projects;
        this.acls = acls;
    }

    @PreAuthorize("hasAuthority('SCOPE_projects:read')")
    @Transactional(readOnly = true)
    public ProjectResponse getProject(UUID tenantId,
                                      UUID projectId,
                                      Authentication authentication) {
        String subject = authentication.getName();

        TenantRole role = memberships.roleOf(subject, tenantId)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));

        // Query already constrains tenantId in WHERE.
        Project project = projects.findByIdAndTenantId(projectId, tenantId)
                .orElseThrow(() ->
                        new ResponseStatusException(HttpStatus.NOT_FOUND));

        boolean allowed = role == TenantRole.TENANT_ADMIN
                || subject.equals(project.getOwnerSubject())
                || acls.canRead(projectId, subject);

        if (!allowed) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND);
        }

        // Map only fields belonging to the public DTO.
        return new ProjectResponse(
                project.getId(),
                project.getName(),
                project.getDescription());
    }
}

public record ProjectResponse(UUID id, String name, String description) {}
```

To make this work, enable `@EnableMethodSecurity` and appropriate security config. `roleOf`, `findByIdAndTenantId`, and `canRead` are project repository contracts—not all are auto-derived by Spring Data. `subject` must come from the verified identity; never read arbitrary `userId` query params.

Key points to test:

- Having `projects:read` scope alone is insufficient for P1; ACL/ownership and tenant membership must still be checked.
- `findByIdAndTenantId` blocks pairing P1's ID with tenant B.
- Returning `ProjectResponse` with three fields prevents `billingAccountNumber` on the entity from serializing automatically.
- Calling a service method from another entry point still needs enforcement; never rely on frontend button hiding.
- `@Transactional(readOnly = true)` is not a security boundary—only a transaction semantics/data-access hint.

**Race-condition note:** if ACLs or ownership change concurrently with a write, “read permission → process → unconditional UPDATE” invites TOCTOU. For critical writes, use conditional `UPDATE ... WHERE tenant_id=? AND ...` checking role/owner/version in the DB or appropriate consistent locks, then check affected row counts.

### 5.3. Nested and Bulk Routes: Verify Parent–Child Relationships

Example APIs:

```http
GET /api/tenants/A/projects/P1/tasks/T7
POST /api/tenants/A/projects/P1/tasks
POST /api/tenants/A/projects/bulk-export
Content-Type: application/json

{"projectIds":["P1","P3"]}
```

Tests must confirm `T7.projectId == P1`, `P1.tenantId == A`, and subject access on P1/T7. Never call `taskRepository.findById(T7)` alone while trusting P1 in the URL.

For bulk-export, define the policy upfront: **reject the whole batch if any ID is unauthorized**, or **return only authorized items** under a clear contract. Either way, foreign-tenant or unpermitted items must never leak into results. Test mixed `[P1, P3]`, nonexistent IDs, duplicate IDs, empty lists, and oversized arrays.

For list/search endpoints, test pagination, search filters, sorting, total counts, cursors, and aggregates. A `SELECT COUNT(*)` or cached prior page can leak foreign-tenant project counts even when the item list is filtered.

## 6. Testing Tenant Isolation

Tenants are **security boundaries**, not merely a UI filter column `tenant_id`. Common mistakes:

- Server trusts client-sent `X-Tenant-Id`, query params, or bodies without checking membership on the verified identity.
- List endpoint filters `WHERE tenant_id=?`, yet detail endpoint uses `findById(id)`.
- A join constrains `task.project_id` properly yet omits tenant checks on joined tables.
- Global admins or an `admin` scope get treated mistakenly as `TENANT_ADMIN` across all tenants.
- File/object storage, search indexes, Redis caches, or export jobs use keys missing tenant scope.
- Tokens carry stale memberships after revocation while the server skips enforcement-point verification.

### 6.1. Never Trust a Tenant ID Just Because It Is in the Path

A request from Dave (tenant B admin):

```http
GET /api/tenants/A/projects/P1 HTTP/1.1
Authorization: Bearer <dave-token>
```

Must be blocked because Dave lacks membership in A. Dave must also be blocked when trying:

```http
GET /api/tenants/B/projects/P1 HTTP/1.1
Authorization: Bearer <dave-token>
```

In the second call, membership in B is valid yet P1 belongs to A. **Both subject membership and the object's real tenant must match**—checking only one is broken.

For users belonging to multiple tenants, changing the tenant in the URL must switch the authorization and query scope accordingly. If the app tracks an `activeTenant` in session, enforce consistency across activeTenant, membership, URL tenant, and object, and document that rule clearly.

### 6.2. Testing Tenant-Scoped Queries

One way to set a repository boundary:

```java
interface ProjectRepository extends JpaRepository<Project, UUID> {
    Optional<Project> findByIdAndTenantId(UUID id, UUID tenantId);

    Page<Project> findByTenantId(UUID tenantId, Pageable pageable);
}
```

However, adding a repository filter **does not automatically verify** the user belongs to the queried tenant. Services must still enforce membership, roles, and per-object ACLs per policy.

For native SQL, entity associations, ORM filters, row-level security (RLS), or database-per-tenant, tailor tests to the actual architecture. PostgreSQL RLS adds defense in depth, yet misconfigured policies, connections using RLS-bypassing roles, or leaked session tenant context across connection pools remain real risks. None replaces identity-based integration tests.

### 6.3. Leaks via Caches and Auxiliary APIs

Scenarios to test:

| Data Source | Isolation-Breaking Scenario |
|---|---|
| Response cache / CDN | Alice calls GET P1; Dave calls a similar URL and receives Alice's cached body |
| Redis | Keys use `projectId` alone where IDs collide or cross namespaces |
| Search index | Name search returns hits from another tenant |
| Download/export | File download URL still works after permission revocation or from another tenant |
| Webhook/job result | `jobId` lookup endpoint forgets creator and tenant checks |
| Count/aggregate | `totalElements` or revenue stats aggregate across all tenants |
| Logs/errors | Error messages expose SQL, other tenant names, or object snapshots |

For sensitive user/tenant-dependent responses, prefer `Cache-Control: private, no-store` or explicitly permission-partitioned caches. `Vary: Authorization` participates in HTTP caching yet must not be treated as authorization or assumed to segment caches cleanly across all claims/ACLs.

## 7. Testing Property-Level Authorization: Reading and Writing Are Separate Problems

A resource might contain:

```json
{
  "id": "P1",
  "tenantId": "A",
  "name": "Portal",
  "description": "Web portal",
  "ownerId": "alice",
  "status": "ACTIVE",
  "billingAccountNumber": "1234567890123456",
  "internalNotes": "Internal discount pricing"
}
```

Here, Bob's `GET project` may return only `id`, `name`, `description`. Alice's `PATCH project` may write only `name` and `description`. Even Alice as owner cannot modify `tenantId`, `ownerId`, `status`, or `billingAccountNumber` via the normal update endpoint.

### 7.1. Testing Sensitive Property Reads

For each role, assert not just `200` but the **returned field list**:

- Bob can view P1, yet `billingAccountNumber`, `internalNotes`, `ownerId`, and internal permission metadata must be absent unless permitted by contract.
- Bob's `GET /projects/P1/billing` must fail; Admin A receives only permitted masked data (e.g., last four digits), never full account numbers unless validly required.
- Test collections, details, search, CSV/Excel/PDF exports, download links, error responses, and WebSocket/event payloads in scope. A safe detail DTO does not guarantee list projections are safe.
- Test `fields=billingAccountNumber`, `include=internalNotes`, `sort=billingAccountNumber`, `filter[...]`, or nested `expand=...` if dynamic projections/queries exist. Never let query parameters bypass field policies.

**Technical caveat:** a missing top-level JSON field does not prove the value was not exposed elsewhere—such as `metadata.billing` or an error header. Inspect all contracted output locations for sensitive attributes.

### 7.2. Testing Mass Assignment and Unauthorized Writes

Vulnerable controller pattern:

```java
@PatchMapping("/projects/{id}")
public Project update(@PathVariable UUID id,
                      @RequestBody Project incoming) {
    Project existing = repository.findById(id).orElseThrow();
    BeanUtils.copyProperties(incoming, existing);
    return repository.save(existing);
}
```

If clients send `ownerId` or `tenantId` in JSON, entity binding or bulk property copying allows overwriting protected fields. Endpoint role checks **are insufficient** when the endpoint updates arbitrary fields.

Clearer pattern:

```java
public record UpdateProjectRequest(
        @NotBlank @Size(max = 120) String name,
        @Size(max = 1000) String description
) {}

@Transactional
public void updateProject(UUID tenantId,
                          UUID projectId,
                          Authentication actor,
                          UpdateProjectRequest request) {
    Project project = findAndAuthorizeWrite(
            tenantId, projectId, actor);
    project.setName(request.name());
    project.setDescription(request.description());
    // Never accept tenantId, ownerId, role, status, billing...
}
```

`findAndAuthorizeWrite` is an illustrative business method: it must check tenant membership, scope/action, ownership or tenant admin, and prevent races as required. This is not a complete service and requires `@Valid` on the controller parameter to activate Bean Validation.

Attack payload:

```http
PATCH /api/tenants/A/projects/P1 HTTP/1.1
Authorization: Bearer <alice-token>
Content-Type: application/json

{
  "name": "Portal updated",
  "ownerId": "mallory",
  "tenantId": "B",
  "status": "APPROVED",
  "billingAccountNumber": "9999999999999999"
}
```

Two common valid contracts exist:

1. **Strict allowlist:** reject requests containing unsupported fields—typically `400 Bad Request`—and ensure zero changes are persisted.
2. **Ignore unknown fields:** silently drop unsupported fields and process permitted ones if agreed as the public contract; never persist ignored fields.

When abnormal input detection is desired, strict validation is usually preferable. With Jackson and DTOs, configure rejection of unknown properties (e.g., `FAIL_ON_UNKNOWN_PROPERTIES`) or explicit field validation; merely using a DTO **does not guarantee** unknown JSON triggers an error. Test whichever policy you adopt rather than assuming library defaults.

### 7.3. PATCH, JSON Patch, and Nested Properties

With `application/json-patch+json`, an attacker might send:

```json
[
  {"op":"replace","path":"/name","value":"Portal updated"},
  {"op":"replace","path":"/ownerId","value":"mallory"}
]
```

**Allowlist-validate paths** across all operations, including `move`, `copy`, `test`, array indexes, and nested paths. Test a patch combining one valid step and one unauthorized step: per atomic update contracts, the entire patch must fail with zero partial writes. With JSON Merge Patch, distinguish explicit null (clear/nullify) from omitted fields and protect nested objects.

If a client sends `PUT` instead of `PATCH`, “replacing the whole resource” must never unlock system fields. Field permissions apply across all write paths, including create, import, and bulk updates.

## 8. Testing Function-Level Authorization: BFLA

BFLA occurs when an API lets an unauthorized caller invoke a function, e.g.:

```http
POST /api/tenants/A/reports/export
DELETE /api/tenants/A/projects/P1
POST /api/tenants/A/users/bob/promote
POST /api/internal/jobs/rebuild-index
```

The frontend may hide `Export`, `Delete`, and `Promote` buttons, yet attackers call URLs directly. Enforce checks backend-side on **every route and HTTP method**.

A Spring Security config can enforce scopes at the HTTP layer while the service enforces tenant roles and objects:

```java
@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {
    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .csrf(csrf -> csrf.disable()) // Only for stateless bearer APIs.
            .sessionManagement(sm -> sm.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST,
                    "/api/tenants/*/reports/export")
                    .hasAuthority("SCOPE_reports:run")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

**Do not stop at `SCOPE_reports:run`.** A JWT carrying that scope only indicates API-level issuer authorization; the export service must still verify the subject is `TENANT_ADMIN` of the tenant in the URL. Dave, tenant B admin holding `SCOPE_reports:run`, must still be blocked from exporting tenant A. Never infer tenant rights from a global `ROLE_ADMIN` if admin privileges are tenant-scoped.

`csrf.disable()` is appropriate only for header-based bearer tokens with zero cookie-based automatic auth; session/cookie APIs still require CSRF protection.

Mandatory function-level cases:

- Viewer calls export/delete/promote and is blocked, creating no new jobs or DB edits.
- Tenant A admin succeeds in A; using the same privilege in tenant B fails.
- User lacking the functional scope is blocked **even when** holding an object ACL.
- User holding the scope yet lacking the required tenant role is still blocked.
- Caller tries alternate HTTP methods hitting the same logic: `POST`, `PUT`, `PATCH`, `DELETE`, legacy route versions, bulk routes, internal/admin routes.
- An admin whose role was revoked cannot perform new actions once membership updates.

When a function runs asynchronously, check permissions at **job creation**, **result reading/download**, and **worker execution context**. Unpredictable job IDs still require authorization.

## 9. HTTP Contract on Denial

| Scenario | Common HTTP Status | What to Test |
|---|---|---|
| Missing/invalid token/credentials | `401 Unauthorized` | No data returned; bearer schemes include appropriate `WWW-Authenticate` |
| Valid token lacking scope/function permission | `403 Forbidden` | Zero side effects; error omits resource names |
| Missing resource **or hidden by policy** | `404 Not Found` | Identical error shape, no distinguishing leaks in body |
| Schema violation or forbidden fields in strict DTO | `400 Bad Request` | Zero fields persisted |
| Unsupported HTTP method | `405 Method Not Allowed` | Never treat as proof the underlying action is protected |
| Version or business state conflict | `409 Conflict` or `412 Precondition Failed` | Checked only after authorization per non-disclosure policy |

`401` means unauthenticated; `403` means identified principal lacks permission. Some APIs intentionally return `404` for out-of-scope objects, requiring uniform error bodies, logging, and timing so existence never leaks through messages, headers, or response times. Do not force every API to use `404`: pick a rule and verify it consistently.

Error example using `application/problem+json`:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404
}
```

Never return `"projectId P1 belongs to tenant A owned by Alice"` to out-of-tenant callers. On rejections, verify `Location`, `Link`, redirects, ETag, and exception-handler bodies never leak unauthorized information.

## 10. Writing Spring Security and MockMvc Tests

Use `spring-boot-starter-test` and `spring-security-test` matching your project's Spring Boot version. Use `@SpringBootTest` + `@AutoConfigureMockMvc` to traverse security filters, controllers, and services, backed by a test database with concrete fixtures so real enforcement runs.

The example below **assumes** tenants A/B, users, and P1/P2/P3 from Section 3 are seeded. UUIDs below are illustrative fixture IDs; create matching fixtures in your project. The snippet focuses on security assertions rather than replacing full test/repository files.

```java
@SpringBootTest
@AutoConfigureMockMvc
class ProjectAuthorizationIT {
    private static final UUID TENANT_A =
        UUID.fromString("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
    private static final UUID TENANT_B =
        UUID.fromString("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb");
    private static final UUID P1 =
        UUID.fromString("11111111-1111-4111-8111-111111111111");

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    private RequestPostProcessor actor(String subject, String scope) {
        return jwt()
            .jwt(token -> token.subject(subject))
            .authorities(new SimpleGrantedAuthority("SCOPE_" + scope));
    }

    @Test
    void unauthenticatedRequestIsRejected() throws Exception {
        mvc.perform(get("/api/tenants/{t}/projects/{p}", TENANT_A, P1))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void ownerCanReadProjectWithoutSensitiveFields() throws Exception {
        mvc.perform(get("/api/tenants/{t}/projects/{p}", TENANT_A, P1)
                .with(actor("alice", "projects:read")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(P1.toString()))
            .andExpect(jsonPath("$.name").value("Portal"))
            .andExpect(jsonPath("$.billingAccountNumber").doesNotExist())
            .andExpect(jsonPath("$.internalNotes").doesNotExist())
            .andExpect(jsonPath("$.ownerId").doesNotExist());
    }

    @Test
    void sameTenantWithoutObjectAclCannotRead() throws Exception {
        mvc.perform(get("/api/tenants/{t}/projects/{p}", TENANT_A, P1)
                .with(actor("chloe", "projects:read")))
            .andExpect(status().isNotFound());
    }

    @Test
    void tenantAdminCannotEscalateToAnotherTenant() throws Exception {
        mvc.perform(get("/api/tenants/{t}/projects/{p}", TENANT_A, P1)
                .with(actor("dave", "projects:read")))
            .andExpect(status().isNotFound());

        // URL tenant is B, yet object P1 actually belongs to A.
        mvc.perform(get("/api/tenants/{t}/projects/{p}", TENANT_B, P1)
                .with(actor("dave", "projects:read")))
            .andExpect(status().isNotFound());
    }

    @Test
    void viewerCannotPatchAndDatabaseRemainsUnchanged() throws Exception {
        String before = jdbc.queryForObject(
            "SELECT name FROM projects WHERE id = ?",
            String.class, P1);

        mvc.perform(patch("/api/tenants/{t}/projects/{p}", TENANT_A, P1)
                .with(actor("bob", "projects:write"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"name":"Hacked"}
                    """))
            .andExpect(status().isForbidden());

        String after = jdbc.queryForObject(
            "SELECT name FROM projects WHERE id = ?",
            String.class, P1);
        assertThat(after).isEqualTo(before);
    }
}
```

In this example: `jwt()` is imported from `SecurityMockMvcRequestPostProcessors.jwt`, `get/patch` from `MockMvcRequestBuilders`, matchers from `MockMvcResultMatchers`, and `assertThat` from AssertJ. Standard imports are added by the IDE upon implementation.

**Important:** `jwt()` in Spring Security Test simulates an authenticated `JwtAuthenticationToken` for the request, enabling tests of scope rules and in-app object/tenant policies. It **does not test verification of real JWT signatures, issuers, audiences, expirations, or algorithms**. Maintain a separate integration test suite sending signed bearer tokens from a test issuer/IdP or testing `JwtDecoder` configuration to verify ingress authentication. `@WithMockUser` is also handy for simple role tests, yet does not model real JWT claims/tenants.

### 10.1. Testing Forbidden Fields

If the PATCH contract chooses a **strict allowlist**, submit a payload with forbidden fields:

```java
@Test
void cannotMassAssignSecuritySensitiveProperties() throws Exception {
    mvc.perform(patch("/api/tenants/{t}/projects/{p}", TENANT_A, P1)
            .with(actor("alice", "projects:write"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "name": "Portal renamed",
                  "ownerId": "mallory",
                  "tenantId": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
                  "status": "APPROVED"
                }
                """))
        .andExpect(status().isBadRequest());

    // Read DB after request to prove no field was altered.
}
```

This adds a method to `ProjectAuthorizationIT` above. For `400` to work, the server must reject properties outside the DTO; if the contract ignores unknown fields, adjust the expected status and assert DB values for forbidden fields remain unchanged. Also add a valid `PATCH` updating only `name`/`description` to verify the policy does not accidentally block legitimate edits.

### 10.2. Testing Administrative Functions

```java
@Test
void scopeAloneDoesNotGrantCrossTenantExport() throws Exception {
    mvc.perform(post("/api/tenants/{t}/reports/export", TENANT_A)
            .with(actor("dave", "reports:run")))
        .andExpect(status().isNotFound());

    // Also assert no new export job exists in DB/queue.
}

@Test
void tenantRoleAloneDoesNotReplaceRequiredScope() throws Exception {
    mvc.perform(post("/api/tenants/{t}/reports/export", TENANT_A)
            .with(actor("admin-a", "projects:read")))
        .andExpect(status().isForbidden());
}
```

Testing routes/functions beyond filters is essential: a test mocking the export service via `when(service.export(...)).thenReturn(...)` bypasses service-level authorization logic and passes even when real backend policies are broken. Keep at least one integration path exercising real enforcement code.

### 10.3. Matrix-Driven Parameterized Tests

```java
@ParameterizedTest
@CsvSource({
    "alice,    200",
    "bob,      200",
    "chloe,    404",
    "admin-a,  200",
    "dave,     404",
    "mallory,  404"
})
void readPermissionMatrix(String subject, int expectedStatus)
        throws Exception {
    mvc.perform(get("/api/tenants/{t}/projects/{p}", TENANT_A, P1)
            .with(actor(subject, "projects:read")))
        .andExpect(status().is(expectedStatus));
}
```

This test uses the helpers/constants from Section 10; with matching fixtures and a `404` hidden-object policy, it guards both object and tenant boundaries. Still, status-only is just one layer: verify bodies and side effects for every critical permission.

Remember that `@PreAuthorize` and repository checks rely on Spring proxies. Tests instantiating classes directly, calling self-invoked methods inside the same object, or mocking services/policies can miss security aspects active in production.

## 11. Deep Testing: Zero Data Leaks and Zero Side Effects

A case returning “the right denial HTTP code” can still be vulnerable if the server performed partial work before denying. For writes/exports/charges, enforce the sequence: authenticate → authorize → validate with non-disclosure policy → mutate, wrapping updates in proper transactions.

Postcondition checklist:

| Unauthorized Action | Status Alone Is Insufficient; Also Verify |
|---|---|
| `PATCH P1` by Bob | Name, owner, tenant, status, version, and audit events unchanged aside from legitimate denial logging |
| `DELETE P1` by Dave | Project still exists; linked records/background tasks untouched |
| `POST /reports/export` by Viewer | No export job created, no file written, no email sent |
| Bulk edit with `[P1, P3]` | P3 untouched; if all-or-nothing, P1 also untouched |
| GET detail by user outside ACL | No project name, owner, or billing data in body/headers/errors |
| GET list from tenant B | No P1/P2 in `items`, `count`, `nextCursor`, `facets`, or caches |
| GET report after permission revoked | Old download URL or object-storage token fails past expiry/policy |

Writing a security audit entry “user denied” may be an **intended** security side effect; tests should not demand all audit tables remain immutable. Define “zero business side effects” explicitly.

### 11.1. Property-Based and Mutation Testing

Once the basic matrix is solid, randomly generate combinations across:

```text
subjects      = [alice, bob, chloe, adminA, dave, mallory]
tenants       = [A, B]
resources     = [P1, P2, P3, randomUnknownId]
actions       = [read, patch, delete, export, readBilling]
properties    = [name, description, ownerId, tenantId, status, billing]
```

For each combination, evaluate expected allow/deny against an independent policy oracle. Avoid copying production conditions into the oracle: if implementation logic is flawed, an identical oracle shares the bug. Express strong invariants directly:

- No tenant ever reads another tenant's objects.
- Only owners with proper roles or tenant admins modify allowed content.
- `tenantId`/`ownerId` can never change through content endpoints.
- Denied requests produce zero business side effects.
- Revoked permissions block subsequent requests.

In mutation testing, intentionally remove `tenant_id` predicates, drop `canRead`, or widen field allowlists: the suite must fail. This validates **the quality of the test suite**, not just the application code.

### 11.2. Testing Races, Revocation, and Caches

Test concurrent flows:

1. Alice starts updating P1; admin revokes Alice's permission before the write commits.
2. Bob is removed from the ACL yet keeps calling GET via cached responses.
3. Two requests try transferring owner/status when `version` has already advanced.
4. Export job created while user was authorized, yet permission is revoked before file download.

Contracts must specify where authorization is checked: at request start, at commit time, at job execution, or at download time. For sensitive writes, enforcing permissions atomically inside the update/commit predicate reduces TOCTOU; for long jobs, re-check at execution or download depending on business rules.

If the app caches permission metadata, test invalidation latency after revocation. When memberships are embedded in JWTs, old roles persist until token expiry unless server-side checks or revocation mechanisms exist. Define acceptable SLAs and test against them—never assume instant revocation when the architecture does not support it.

## 12. Common Mistakes That Produce “False-Green” Suites

| Testing Practice | Remaining Gap | How to Fix |
|---|---|---|
| Testing only unauthenticated and admin tokens | Misses object ownership, tenant A/B, lower roles | Use contrasting users/resources within and across tenants |
| Asserting `403`/`404` only | Mutation may have run before returning error | Assert DB, queues/jobs, and side effects stay unchanged |
| Mocking services to return `403` | Proves nothing about real service/repository policy | Integration tests through security filters, services, and DB |
| Assuming `jwt()` proves JWT validation | MockJwt skips signature/issuer/audience/expiration | Test real JWTs with decoder/test issuer |
| Testing GET detail only | Lists, counts, exports, search, caches, nested routes missed | Test every data-reading surface |
| Checking response fields only | Mass assignment via POST/PUT/PATCH untested | Send forbidden fields and assert persisted DB state |
| Testing only frontend-visible URLs | Admin routes can be called directly | Call endpoints/HTTP methods directly from tests |
| Fixtures share same tenant and ACL for all users | Fails to catch BOLA | Seed same-tenant foreign objects |
| Testing on H2 while production uses PostgreSQL RLS | Different isolation/locking/RLS semantics | Use Testcontainers or production-like DB for SQL/policy tests |
| Wrapping whole test in `@Transactional` and reading inside it | Masks commit, event, worker, and cross-TX behavior | Inspect post-commit state from an independent transaction |

Beyond automated tests, proxy tools can tamper with IDs, tenants, methods, JSON fields, and scopes in authorized test environments. Regardless of tooling, retain clear trace logs and fixtures for reproducibility.

## 13. Practical Project Testing Workflow

A pragmatic workflow:

1. **Read the API/OpenAPI contract**: list endpoints, methods, roles/scopes, resource hierarchies, request/response schemas, sensitive fields, and `401/403/404` behaviors.
2. **Draw the permission matrix**: create at least two tenants, two same-tenant objects with distinct owners/ACLs, another tenant's admin, and an unaffiliated user.
3. **Attach an independent oracle**: derive expected allow/deny and visible/writable fields from business rules, never copying implementation code.
4. **Run happy paths**: Alice, Bob, and Admin A succeed on permitted actions so overly strict rules are caught too.
5. **Run negative cases**: IDOR, URL tenant swapping, mixed batches, lower roles, missing scopes, extra fields, nested ID mismatches, method variations.
6. **Verify postconditions**: safe response bodies/headers, zero unintended DB or side-effect changes.
7. **Run real security integration**: test JWT signatures/claims, DB policies, transactions, and caches/RLS if present; test revocation and concurrency.
8. **Wire into CI**: run deterministic matrix tests on every change, heavier concurrency/cache suites in appropriate pipelines, reporting failing fixtures and endpoints clearly.

### 13.1. Example PR Test-Tracking Table

| ID | Goal | Key Input | Expected |
|---|---|---|---|
| AUTHZ-01 | Block unauthenticated | No token → GET P1 | `401` |
| AUTHZ-02 | Owner can read | Alice/A/P1 | `200`, public fields only |
| AUTHZ-03 | Same-tenant IDOR | Chloe/A/P1 | `404` |
| AUTHZ-04 | Cross-tenant via URL A | Dave/A/P1 | `404` |
| AUTHZ-05 | Path tenant mismatches resource | Dave/B/P1 | `404` |
| AUTHZ-06 | Read-only ACL cannot write | Bob/PATCH P1 | `403`, DB unchanged |
| AUTHZ-07 | Prevent mass assignment | Alice/PATCH P1 with `ownerId` | `400` strict, DB unchanged |
| AUTHZ-08 | Sensitive fields hidden | Bob/GET P1 | No `billingAccountNumber`/`internalNotes` |
| AUTHZ-09 | Billing restricted to tenant admin | Bob/GET P1/billing | `403` per contract, zero leaks |
| AUTHZ-10 | Export scoped to tenant | Dave with scope/export A | Blocked, zero jobs created |
| AUTHZ-11 | Missing scope | Admin A lacking export scope | `403` |
| AUTHZ-12 | Mixed bulk | Alice exports `[P1,P3]` | Never exports P3 data |
| AUTHZ-13 | ACL revocation | Bob loses ACL on P1 | New requests blocked within SLA |
| AUTHZ-14 | Caching | After Alice reads P1, Dave requests URL | Never receives Alice's cached body |

If the API adds state-based permissions (e.g., editable only in `DRAFT`, read-only in `CLOSED`), add state to the matrix. **Authorization is a function of live data and context**, not a static role table.

## 14. Practice Exercises

### Exercise 1 — Spot BOLA and Tenant Leaks

Given service:

```java
@GetMapping("/tenants/{tenantId}/invoices/{invoiceId}")
public InvoiceDto getInvoice(@PathVariable UUID tenantId,
                             @PathVariable UUID invoiceId) {
    return invoiceMapper.toDto(
        invoiceRepository.findById(invoiceId).orElseThrow());
}
```

Write at least six tests across three users: an invoice owner, a same-tenant user lacking access to the invoice, and another tenant's admin. What must be verified beyond HTTP status? Sketch a service version checking membership, `tenantId`, and object ACLs; explain whether `findByIdAndTenantId` alone suffices.

*Reference check:* tenant-scoped SQL is necessary yet insufficient for membership and object ACLs; responses must filter fields; negative tests must confirm totals, customer details, and foreign-tenant metadata never leak.

### Exercise 2 — Field Protection and Mass Assignment

`PATCH /users/{id}` binds directly to `UserEntity` containing `displayName`, `email`, `role`, `tenantId`, and `isVerified`. Users may only change their own `displayName`. Tasks:

1. Design `UpdateProfileRequest` containing only permitted fields.
2. Choose an extra-field policy (reject vs ignore) and justify it.
3. Write a test sending `role: "ADMIN"`, a new `tenantId`, and `isVerified: true`, asserting persistent state stays unchanged.
4. Write a test confirming valid updates still succeed.

### Exercise 3 — Preventing BFLA in Reports

Tenant A has a viewer and an admin; tenant B has an admin. `POST /tenants/{id}/reports/export` starts an async export job and `GET /exports/{jobId}/download` returns the generated file. Design test cases proving viewer A cannot start jobs, admin B cannot start jobs for A, and admin B cannot download reports created by admin A even when knowing `jobId`.

*Hint:* check permissions at **both points**—job creation and file download—and verify no tenant A metadata/files leak in error responses.

### Exercise 4 — Property-Based Authorization Test

Build 2 tenants × 3 roles × 3 objects × 5 actions. Write an independent policy oracle, generate 500 random cases, log the seed for reproducibility, and assert zero cross-tenant successes. Intentionally remove the repository tenant filter and confirm at least one test turns red.

## 15. Checklist Before Declaring an API Properly Protected

- [ ] Fixtures cover multiple tenants, subjects, same-tenant objects, and distinct ACLs.
- [ ] Every endpoint/action has positive and negative tests matching the permission matrix.
- [ ] Detail/list/nested/bulk/search/aggregate/export/download paths are all scoped by tenant and object.
- [ ] Admin privileges are constrained to the proper tenant; scopes/JWTs are never treated as the entire authorization decision.
- [ ] Readable and writable fields are independently allowlisted; mass assignment, PATCH/PUT/JSON Patch are tested.
- [ ] `401/403/404` statuses, bodies/headers, and error messages follow contract without leaking unauthorized data.
- [ ] Denied operations leave business state untouched, create no export jobs, and trigger no external calls.
- [ ] Caching, DB queries/RLS, membership revocation, race conditions, and async jobs are tested where applicable.
- [ ] Tests traverse real security filters, controllers, services, and databases; JWT verification is tested independently of `jwt()` mocks.
- [ ] Regression scenarios run in CI with clear fixtures and policies.

**Principle to remember:** Testing “a logged-in user can call the API” proves nothing about authorization. A valuable REST API test suite proves **who**, **in which tenant**, **on which object**, **performing which action**, **reading/writing which fields**, and above all that **denials leave zero unauthorized data or business effects behind**.
