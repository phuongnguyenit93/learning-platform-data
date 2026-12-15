# Add Multi-Tenant Authorization

## 1. Project Objectives

Build part of an API for a SaaS platform where multiple organizations (tenants) share one application. Users can be members of one or more tenants, but each request may operate only on data belonging to the tenant they are currently operating in and authorized to access.

The core challenge is **tenant isolation**. A user with a valid access token must still be unable to read, modify, or delete another tenant's data simply by altering `tenantId`, `projectId`, query parameters, or HTTP headers. The system must combine token validation, membership verification, role/scope checks, and tenant-scoped data queries.

Within **Security Token Security Fundamentals**, this project applies trust models and lifecycles of JWTs, opaque tokens, access tokens, refresh tokens, OAuth 2.0/OIDC, issuers, audiences, scopes, storage, and revocation. The outcome is a runnable vertical slice in a development environment: log in with an access token, select an active tenant, manage projects within that tenant, and prove via integration tests that cross-tenant access is rejected.

Upon completion, learners can:

- Distinguish authentication from tenant-level authorization.
- Design a tenant context sourced from a token issued by a trusted issuer.
- Validate membership and roles on a per-tenant basis.
- Constrain queries, updates, and data relationships using `tenant_id`.
- Prevent IDOR/BOLA and tenant spoofing via request parameters/headers.
- Test read, write, administrative permissions, membership revocation, and internal call paths.
- Evaluate when database row-level security (RLS) is needed as an additional defense layer.

## 2. Problem and Scope

### 2.1. Business Scenario

A document and project management SaaS has two organizations:

- **Tenant A — Acme:** user Alice is a tenant admin and Bob is a project member.
- **Tenant B — Globex:** user Carol is a tenant admin.

Alice may belong to both Acme and Globex, but in a given session she has selected Acme. That session's access token carries the Acme tenant context. Alice may only read projects belonging to Acme according to her membership and permissions. She cannot change the path to tenant B or send `X-Tenant-Id: Globex` to access Globex's data.

### 2.2. Implementation Scope

| Component | Project Scope |
| --- | --- |
| Identity provider / authorization server | Issues access tokens with verified issuer, audience, subject, scopes, and tenant context. Can use a test AS or development environment. |
| Resource server | Spring Boot API that verifies access tokens and enforces authorization. |
| Tenant membership | Stores user–tenant relationships, membership status, and roles within each tenant. |
| Project API | Creates, reads, updates, and lists projects within the active tenant. |
| Persistence | All project data operations are scoped by `tenant_id`; constraints prevent cross-tenant relationships. |
| Audit | Records critical access decisions without storing raw tokens. |
| Tests | Policy unit tests and integration tests across HTTP/filter chain/database. |

There is no need to build a full identity provider in this project if an OAuth/OIDC environment already exists. A test authorization server can issue token fixtures. What matters is that the resource server receives real tokens matching the defined profile and verifies them before trusting claims.

### 2.3. Out of Scope

- Building a complete tenant administration UI.
- Billing, invoicing, and SaaS provisioning.
- Building a distributed policy engine.
- Implementing JWT signing algorithms or cryptography from scratch.
- Issuing production tokens from an unprotected application endpoint.

## 3. Security Design Principles

1. **Tenant context must come from a trusted source.** `tenant_id` in an access token is trusted only after signature/introspection, issuer, audience, lifetime, and token profile are verified.
2. **Requests never grant permissions themselves.** Path, query parameters, body, and headers can select a resource or target tenant, but never prove the caller is a member of that tenant.
3. **Check membership server-side.** A token carrying tenant context does not replace live membership status, especially if a user is suspended or removed after the token was issued.
4. **Every data query is tenant-scoped.** Never fetch global objects and rely solely on UI or gateway filtering to restrict results.
5. **Roles are always bound to a tenant.** `ADMIN` of Tenant A is not automatically an admin of Tenant B.
6. **Services own resource decisions.** Gateways may filter tokens and scopes at the edge, but services must check tenant, membership, and project-level permissions.
7. **Default deny.** Missing tenant context, unclear membership, invalid token, or verification dependency failure must deny access.
8. **Never log bearer tokens.** Logs and audits store only references along with necessary reason codes.

## 4. Target Architecture

```mermaid
flowchart TD
    U[Browser / Mobile] -->|Bearer access token| G[API Gateway]
    G -->|Token + request| RS[Project Resource Server]
    RS --> V[JWT Validator / Opaque Introspector]
    V --> AS[Authorization Server / JWKS / Introspection]
    RS --> TC[Tenant Context Resolver]
    TC --> M[(Tenant Membership)]
    RS --> P[Project Authorization Service]
    P --> R[(Tenant-scoped Project Repository)]
    R --> DB[(Database with tenant constraints)]
    RS --> AU[Security Audit]
```

Request flow:

1. Client sends an access token to the API.
2. The resource server validates the token for issuer, audience, algorithm, lifetime, and token type. For opaque tokens, it calls introspection per trusted configuration.
3. The resource server constructs `TenantActor` from the verified subject and tenant claim.
4. The service checks active membership and appropriate permissions.
5. The repository queries only records belonging to `TenantActor`'s tenant.
6. The service records appropriate audit events and returns the result.

The gateway may validate tokens and scopes at the edge to fail fast. The service still performs core checks because it owns the data and may have other internal callers.

## 5. Designing Access Tokens and Tenant Context

### 5.1. Suggested Claims

Illustrative JWT access token payload:

```json
{
  "iss": "https://identity.example.test",
  "sub": "user-7f32",
  "aud": ["projects-api"],
  "iat": 1795430400,
  "exp": 1795431300,
  "jti": "token-ref-8b21",
  "scope": "projects:read projects:write",
  "tenant_id": "tenant-acme",
  "token_use": "access"
}
```

The values above are dummy data for illustration. In real deployments:

- `iss` must match the configured issuer.
- `sub` is a stable subject identifier within the issuer's namespace.
- `aud` must contain the audience intended for this API (`projects-api`).
- `exp`, `iat`, and `nbf` (if present) must be checked within bounded clock skew.
- `scope` contains only granted API permissions.
- `tenant_id` is a custom claim representing the active tenant confirmed by the issuer.
- `token_use` or token profile must distinguish access tokens from ID tokens if the system relies on this claim.

`tenant_id` is not a mandatory standard OAuth 2.0 claim. It is an application convention between the authorization server and resource server that must be defined, issued, and validated consistently. Never derive tenant from `sub` or infer it from an email domain.

### 5.2. Why Not Put Every Membership in the Token?

A user may belong to many tenants and roles can change. Putting the full list of tenants and permissions inside a token makes it bloated, stale, and hard to revoke per membership. This project uses a single active tenant in `tenant_id`; the service checks current membership in the database or a cache with appropriate TTL/invalidation.

When a user switches tenants:

1. Client requests to select a tenant.
2. Backend/authorization server verifies the user has active membership in that tenant.
3. Authorization server issues a new access token with the corresponding `tenant_id`, or the system uses a defined session/delegation mechanism.
4. The resource server accepts only the tenant context in the new token.

Never allow clients to alter JWT payloads or send a new tenant ID in a header to switch tenants. If using opaque tokens, the introspection response must supply equivalent tenant context per the AS contract.

### 5.3. Access Tokens, ID Tokens, and Refresh Tokens

- **Access token:** sent to the Projects API and validated against audience `projects-api`.
- **ID token:** meant for the OIDC client to verify login; never sent in place of an access token to the Projects API.
- **Refresh token:** sent only to the token endpoint to obtain new access tokens; never sent to the Project API or stored in audits.

## 6. Multi-Tenant Data Model

Every table holding tenant-owned data needs an explicit `tenant_id`. Relationships must enforce that both ends belong to the same tenant.

### 6.1. Data Diagram

```mermaid
erDiagram
    TENANT ||--o{ TENANT_MEMBERSHIP : has
    USER ||--o{ TENANT_MEMBERSHIP : joins
    TENANT ||--o{ PROJECT : owns
    TENANT_MEMBERSHIP ||--o{ PROJECT : may_own
    PROJECT ||--o{ PROJECT_MEMBER : grants
    TENANT_MEMBERSHIP ||--o{ PROJECT_MEMBER : participates

    TENANT {
        uuid id PK
        string name
        string status
    }
    USER {
        uuid id PK
        string identity_subject UK
    }
    TENANT_MEMBERSHIP {
        uuid tenant_id PK
        uuid user_id PK
        string role
        string status
    }
    PROJECT {
        uuid tenant_id FK
        uuid id PK
        uuid owner_user_id
        string name
        string status
    }
    PROJECT_MEMBER {
        uuid tenant_id PK
        uuid project_id PK
        uuid user_id PK
        string permission
    }
```

### 6.2. Illustrative SQL Schema

The example below uses PostgreSQL and UUIDs. ID types can be adjusted to match your project's database.

```sql
CREATE TABLE tenant (
    id UUID PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE app_user (
    id UUID PRIMARY KEY,
    identity_issuer VARCHAR(300) NOT NULL,
    identity_subject VARCHAR(300) NOT NULL,
    CONSTRAINT uq_user_identity UNIQUE (identity_issuer, identity_subject)
);

CREATE TABLE tenant_membership (
    tenant_id UUID NOT NULL REFERENCES tenant(id),
    user_id UUID NOT NULL REFERENCES app_user(id),
    role VARCHAR(30) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE project (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL REFERENCES tenant(id),
    owner_user_id UUID NOT NULL,
    name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_project_tenant_id UNIQUE (tenant_id, id),
    CONSTRAINT fk_project_owner_membership
        FOREIGN KEY (tenant_id, owner_user_id)
        REFERENCES tenant_membership (tenant_id, user_id)
);

CREATE TABLE project_member (
    tenant_id UUID NOT NULL,
    project_id UUID NOT NULL,
    user_id UUID NOT NULL,
    permission VARCHAR(30) NOT NULL,
    PRIMARY KEY (tenant_id, project_id, user_id),
    CONSTRAINT fk_project_member_project
        FOREIGN KEY (tenant_id, project_id)
        REFERENCES project (tenant_id, id),
    CONSTRAINT fk_project_member_tenant_user
        FOREIGN KEY (tenant_id, user_id)
        REFERENCES tenant_membership (tenant_id, user_id)
);
```

Composite primary keys and foreign keys constrain project/member relationships within the same tenant. When removing a membership, business policy must decide whether to transfer ownership, remove project members, or deny deletion; never disable constraints to bypass tenant boundaries.

### 6.3. Data Rules

- Every tenant-owned table has `tenant_id NOT NULL`.
- Every unique constraint on tenant-owned data should include `tenant_id` in the key, e.g., `UNIQUE (tenant_id, slug)`.
- Foreign keys between two tenant-owned tables must include `tenant_id` on both sides.
- Never take `tenant_id` directly from a request body for writes; the service derives it from `TenantActor`.
- Never query `findById(id)` and rely on a controller check for tenant isolation; queries must be scoped right in the repository.
- On updates/deletes, the `WHERE` clause must include both ID and tenant ID.

## 7. Designing Authorization Policy

### 7.1. Tenant-Scoped Roles

Example tenant-scoped roles:

| Role | Permissions Within Current Tenant |
| --- | --- |
| `TENANT_ADMIN` | Manages memberships and projects within the tenant, per application policy. |
| `PROJECT_MANAGER` | Creates projects, updates assigned projects, and manages project members if authorized. |
| `PROJECT_MEMBER` | Reads joined projects and performs granted actions. |
| `READ_ONLY` | Read-only access to permitted resources within the tenant. |

Never use a global `role=ADMIN` claim to represent a tenant admin. Roles must be scoped to a tenant or resolved from the corresponding membership record. Platform administrators (if any) are a distinct out-of-tenant role requiring separate permissions, break-glass procedures, and strict auditing.

### 7.2. Authorization Matrix

| Action | Tenant Admin | Project Manager | Project Member | User Without Membership |
| --- | --- | --- | --- | --- |
| List projects in tenant | Allow | Allow per policy | Only joined projects or permitted list | Deny |
| Create project | Allow | Allow | Deny | Deny |
| Read project | Allow within tenant | Allow if assigned | Allow if member | Deny |
| Update project | Allow within tenant | Allow if assigned | Deny or per specific permission | Deny |
| Manage tenant membership | Allow | Deny | Deny | Deny |
| Read another tenant's project | Deny | Deny | Deny | Deny |

This is a sample policy for the lab. The implementation team must define exact semantics for each action and encode them in tests. Never infer permissions just because a user knows a project's UUID.

### 7.3. Three Layers of Checks

1. **API scope:** does the token carry `projects:read` or `projects:write`?
2. **Tenant membership/role:** does the subject hold active membership in the token's tenant, and does the role permit the action?
3. **Resource permission:** does the user have permission on the specific project, does the project belong to that tenant, and does the project's state allow the action?

Business logic executes only when all three required checks pass.

## 8. API Design

The sample API relies on tenant context in the access token. Paths do not need to repeat the tenant ID for standard operations; this reduces the risk of clients selecting an out-of-context tenant.

| Method | Endpoint | Scope | Description |
| --- | --- | --- | --- |
| `GET` | `/api/projects` | `projects:read` | Lists projects in the active tenant visible to the actor. |
| `POST` | `/api/projects` | `projects:write` | Creates a project in the active tenant. |
| `GET` | `/api/projects/{projectId}` | `projects:read` | Reads a project by ID, always scoped to the tenant. |
| `PATCH` | `/api/projects/{projectId}` | `projects:write` | Updates a project if role/resource policy permits. |
| `DELETE` | `/api/projects/{projectId}` | `projects:write` | Deletes or archives a project per policy. |
| `GET` | `/api/me/tenant-context` | valid token | Returns tenant context and minimal UI permissions. |

If an API must use `/api/tenants/{tenantId}/projects`, the service must compare `tenantId` in the path against the verified tenant context and still verify membership. The path is a selector; it does not grant permissions.

Example create-project request:

```http
POST /api/projects HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "name": "Migration planning"
}
```

The client does not send `tenant_id` in the body. The server reads the tenant from the verified principal. If an API must accept a tenant ID to choose context, the server must verify membership and bind the token/context before executing.

## 9. Implementation in Spring Security

The examples below illustrate code organization. Package names and configuration must be adapted to your project's Spring Boot/Spring Security version.

### 9.1. Resource Server Configuration

```java
@Configuration
@EnableMethodSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/actuator/health").permitAll()
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
                .build();
    }

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
                .withJwkSetUri("https://identity.example.test/oauth2/jwks")
                .build();

        OAuth2TokenValidator<Jwt> issuerAndTime =
                JwtValidators.createDefaultWithIssuer("https://identity.example.test");

        OAuth2TokenValidator<Jwt> audience = jwt ->
                jwt.getAudience().contains("projects-api")
                        ? OAuth2TokenValidatorResult.success()
                        : OAuth2TokenValidatorResult.failure(
                                new OAuth2Error("invalid_token", "Invalid audience", null));

        OAuth2TokenValidator<Jwt> accessTokenProfile = jwt ->
                "access".equals(jwt.getClaimAsString("token_use"))
                        ? OAuth2TokenValidatorResult.success()
                        : OAuth2TokenValidatorResult.failure(
                                new OAuth2Error("invalid_token", "Not an access token", null));

        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                issuerAndTime, audience, accessTokenProfile));
        return decoder;
    }
}
```

The example assumes the issuer emits `token_use=access`. If your provider uses a different JWT access token profile, validate according to the actual profile rather than inventing claims and hoping the provider emits them. Production configs must restrict algorithms/key types and configure clock skew per policy. If using opaque tokens, replace the JWT decoder with an opaque token introspector and require appropriate tenant metadata in the introspection response.

### 9.2. Mapping Scopes to Authorities

Spring Security can map scopes to authorities formatted as `SCOPE_projects:read`. Controllers can enforce scopes at the API layer:

```java
@RestController
@RequestMapping("/api/projects")
public class ProjectController {
    private final ProjectService projectService;

    @GetMapping("/{projectId}")
    @PreAuthorize("hasAuthority('SCOPE_projects:read')")
    public ProjectResponse get(@PathVariable UUID projectId,
                               Authentication authentication) {
        TenantActor actor = TenantActor.from(authentication);
        return projectService.getProject(projectId, actor);
    }
}
```

Scope annotations are only the first layer. `ProjectService` must still verify membership and resource-level authorization.

### 9.3. Constructing TenantActor from the Verified Principal

```java
public record TenantActor(
        String issuer,
        String subject,
        UUID tenantId,
        Set<String> authorities) {

    public static TenantActor from(Authentication authentication) {
        if (!(authentication instanceof JwtAuthenticationToken jwtAuth)) {
            throw new AccessDeniedException("Unsupported authentication type");
        }

        Jwt jwt = jwtAuth.getToken();
        String tenantClaim = jwt.getClaimAsString("tenant_id");
        if (tenantClaim == null || tenantClaim.isBlank()) {
            throw new AccessDeniedException("Missing tenant context");
        }

        Set<String> authorities = jwtAuth.getAuthorities().stream()
                .map(GrantedAuthority::getAuthority)
                .collect(Collectors.toUnmodifiableSet());

        return new TenantActor(
                jwt.getIssuer().toString(),
                jwt.getSubject(),
                UUID.fromString(tenantClaim),
                authorities);
    }
}
```

Never build `TenantActor` from request headers or bodies. If `tenant_id` is malformed, missing, or not issued by the issuer per contract, reject the request. For opaque tokens, construct the actor from the principal returned by the trusted introspector after validating the response.

### 9.4. Verifying Membership and Resource in the Service

```java
@Service
public class ProjectService {
    private final TenantMembershipRepository memberships;
    private final ProjectRepository projects;

    @Transactional(readOnly = true)
    public ProjectResponse getProject(UUID projectId, TenantActor actor) {
        TenantMembership membership = memberships
                .findByTenantIdAndIdentitySubjectAndStatus(
                        actor.tenantId(), actor.subject(), MembershipStatus.ACTIVE)
                .orElseThrow(() -> new AccessDeniedException("No active membership"));

        Project project = projects
                .findByIdAndTenantId(projectId, actor.tenantId())
                .orElseThrow(ProjectNotFoundException::new);

        if (!canRead(membership, project, actor)) {
            throw new AccessDeniedException("Project access denied");
        }

        return ProjectResponse.from(project);
    }

    private boolean canRead(TenantMembership membership,
                            Project project,
                            TenantActor actor) {
        if (membership.role() == TenantRole.TENANT_ADMIN) {
            return true;
        }
        return project.isVisibleTo(actor.subject());
    }
}
```

This is an illustrative skeleton; add constructors, entity mappings, and real policies. The mandatory rule is querying `findByIdAndTenantId`, never fetching a project by global ID and relying solely on the controller. When a user lacks permission to view a project, 404 may be returned to avoid disclosing the existence of objects in other tenants; standardize these semantics in the API contract.

If the issuer's `sub` is not an internal UUID, store the `(issuer, subject)` pair in an identity mapping table and look up membership via the internal user ID. Never assume `sub` shares the same namespace across issuers.

### 9.5. Always-Tenant-Scoped Repository

```java
public interface ProjectRepository extends JpaRepository<Project, UUID> {

    Optional<Project> findByIdAndTenantId(UUID id, UUID tenantId);

    Page<Project> findAllByTenantId(UUID tenantId, Pageable pageable);

    @Modifying
    @Query("""
        update Project p
           set p.name = :name, p.version = p.version + 1
         where p.id = :projectId
           and p.tenantId = :tenantId
        """)
    int updateName(UUID projectId, UUID tenantId, String name);
}
```

For bulk updates/deletes, always include a tenant predicate and check the affected row count. If the result is 0, return not found or access denied per API contract. Native queries, reports, exports, and background jobs must also enforce tenant scope.

## 10. Database Row-Level Security (Optional Reinforcement)

With PostgreSQL, RLS can be enabled so the database itself limits rows by tenant context. This is a defense-in-depth layer; it does not replace token verification and service-layer authorization.

Illustrative policy example:

```sql
ALTER TABLE project ENABLE ROW LEVEL SECURITY;
ALTER TABLE project FORCE ROW LEVEL SECURITY;

CREATE POLICY project_tenant_isolation
ON project
USING (
    tenant_id = current_setting('app.tenant_id', true)::uuid
)
WITH CHECK (
    tenant_id = current_setting('app.tenant_id', true)::uuid
);
```

Inside each transaction, the service sets the verified tenant context:

```sql
SELECT set_config('app.tenant_id', :tenantId, true);
```

The `true` argument scopes the setting to the current transaction. Never use session-level settings on a connection pool without reliable reset mechanisms; a reused connection could retain the previous request's tenant context. The application database role must not have `BYPASSRLS`; verify table owner privileges and `FORCE ROW LEVEL SECURITY` behavior in your actual setup.

If RLS is not enabled yet, repository scoping and composite constraints remain mandatory. If RLS is enabled, tests must verify transaction rollbacks, connection reuse, and zero tenant context leakage across requests.

## 11. Tenant Context in Async and Service-to-Service Flows

`ThreadLocal` or request-scoped contexts may be convenient, but easily leak tenants when using thread pools, `@Async`, reactive pipelines, or message consumers. Prefer passing `TenantActor`/tenant ID explicitly through application services and command objects. If a context holder is used, clean it up in `finally` and write thread-reuse tests.

For service-to-service calls:

- Use workload identities or access tokens intended for the receiving service.
- When calling on behalf of a user, use token exchange/delegation per policy; keep both actor and subject explicit.
- Downstream services verify issuer, audience, scope, and tenant context of the incoming token.
- Never trust tenant headers self-asserted by an upstream service if the channel and assertion source are unverified.
- Background jobs require their own service identity and list of authorized tenants; never blindly take a tenant ID from a message without verifying the job source and work scope.

## 12. Caching and Membership Revocation

If membership is cached, removing/suspending a user may not take effect immediately across all instances. The design must specify the maximum time from a membership change until access is revoked.

- Cache keys must include both issuer/subject and tenant ID, not subject alone.
- TTL must align with the revocation SLA; sensitive admin privileges may require reading the source of truth directly.
- Provide invalidation mechanisms when a membership is revoked or a role changes.
- Never cache authorization decisions keyed solely by project ID without tenant context.
- When the cache is unavailable, never assume the user is a member.
- Refresh token rotation and access token expiry still require separate policies; revoking membership may require revoking grants or checking live membership state even if the JWT has not yet expired.

## 13. Auditing and Error Handling

Audit sensitive operations: project create/update/delete, membership/role changes, tenant switches, denied access, and admin overrides. An audit event may contain:

```json
{
  "event": "project.access.denied",
  "actor_ref": "user-ref-7f32",
  "tenant_ref": "tenant-ref-acme",
  "resource_ref": "project-ref-91a2",
  "action": "read",
  "reason": "TENANT_SCOPE_MISMATCH",
  "request_ref": "req-opaque-3c1d",
  "occurred_at": "2026-11-23T10:30:00Z"
}
```

The example above uses dummy references. Never record raw access tokens, refresh tokens, ID tokens, token hashes, client secrets, or full claims in audits. Protect the audit store and restrict access since actor/tenant/resource references can still correlate user activity.

Suggested response conventions:

| Scenario | HTTP | Notes |
| --- | --- | --- |
| Missing token or invalid signature/issuer/audience/expired | `401 Unauthorized` | Authentication failed. |
| Valid token missing scope or insufficient membership | `403 Forbidden` | Action not permitted. |
| Project does not exist in active tenant or attempt to access another tenant's project | `404 Not Found` may be chosen | Avoids disclosing objects belonging to other tenants. |
| Membership suspended/revoked | `403 Forbidden` or `401` per contract | Decide consistently and revoke within SLA. |
| Introspection/JWKS dependency failure | Fail closed per policy | Never turn a dependency error into authentication success. |

Never return detailed messages telling the client whether a project exists in another tenant. Internal logs may use bounded reason codes for investigation.

## 14. Project Implementation Plan

### Phase 1 — Preparation

1. Finalize the tenant model: a user can belong to multiple tenants; an access token represents one active tenant.
2. Finalize roles and the authorization matrix.
3. Configure the test AS to issue tokens with `iss`, `sub`, `aud`, `exp`, `scope`, and `tenant_id`.
4. Create two tenants and user/membership fixtures.
5. Create migrations for tenant, membership, project, and project member.

**Deliverable:** working schemas, policy tables, and token fixtures.

### Phase 2 — Token Validation and Tenant Context

1. Configure Spring Security Resource Server.
2. Validate issuer, audience, lifetime, signature, and access token profile.
3. Map scopes to authorities.
4. Build `TenantActor` from the verified principal.
5. Reject tokens missing or carrying invalid tenant context.

**Deliverable:** protected endpoints where tenant context cannot be forged via arbitrary headers.

### Phase 3 — Membership and Repository Scoping

1. Create a membership repository checking user–tenant and status.
2. Implement the authorization service per the role matrix.
3. Add tenant predicates to every repository method.
4. Add composite foreign keys and unique constraints.
5. Add RLS if supported by database and operations.

**Deliverable:** project API reads/writes only the active tenant's data.

### Phase 4 — API and Auditing

1. Implement list/create/get/update/delete project endpoints.
2. Source tenant ID from `TenantActor` for all writes.
3. Verify resource permissions and membership status.
4. Record audits for sensitive actions and deny decisions.
5. Standardize 401/403/404 and error responses.

**Deliverable:** complete vertical slice with an explicit API contract.

### Phase 5 — Testing and Hardening

1. Write unit tests for policies.
2. Write integration tests passing through the security filter chain with real test JWTs/opaque tokens.
3. Test cross-tenant access across read/write/list/export.
4. Test membership revocation, cache invalidation, and tenant context in async flows.
5. Test database constraints/RLS and connection pool reuse.
6. Verify logs/traces/metrics contain no tokens.

**Deliverable:** test report and proof of tenant isolation.

## 15. Mandatory Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| MT-01 | Alice has a valid token for Tenant A and active membership. | Reads permitted projects in A. |
| MT-02 | Alice uses Tenant A token to request a project in Tenant B. | Rejected; no B data leaked. |
| MT-03 | Client sends `X-Tenant-Id` as Tenant B while token is for A. | Header ignored or rejected; tenant context unchanged. |
| MT-04 | Client modifies `tenant_id` in JWT payload while keeping old signature. | Token rejected due to invalid signature. |
| MT-05 | Token missing `tenant_id`. | Rejected before invoking business logic. |
| MT-06 | Token has an untrusted issuer. | `401`; project is not queried. |
| MT-07 | Token has an audience other than `projects-api`. | `401`; no data accessed. |
| MT-08 | Token expired or before `nbf`. | `401`. |
| MT-09 | Valid token missing `projects:read`. | `403`. |
| MT-10 | Alice's membership in A is suspended after token issuance. | Request rejected within revocation SLA. |
| MT-11 | Alice is admin in A but member in B. | Admin privileges apply only in A. |
| MT-12 | Bob is a project member but reads another project in A. | Rejected per resource policy. |
| MT-13 | User tries creating a project with `tenant_id` B in the body. | Server uses tenant from actor or rejects disallowed field. |
| MT-14 | Update project using an ID from another tenant. | Zero rows updated; error returned per contract. |
| MT-15 | List projects missing tenant predicate in a code path. | Test catches that no projects from other tenants are returned. |
| MT-16 | Create a project member belonging to tenant B for a tenant A project. | Composite foreign key rejects it. |
| MT-17 | Two tenants share the same project slug. | Unique constraint allows it if unique per tenant. |
| MT-18 | Cached membership of a revoked user. | Invalidation/TTL meets maximum revocation time. |
| MT-19 | Two requests share a thread/connection across different tenants. | No tenant context leakage between requests. |
| MT-20 | Async job processes a message with a forged tenant. | Workload identity and job scope verified; message cannot self-grant permissions. |
| MT-21 | Service B receives a token meant for Service A. | Audience validation rejects it. |
| MT-22 | Opaque token introspection returns `active=false`. | Request rejected. |
| MT-23 | Introspection timeout or JWKS unavailable. | Fail closed per policy; business logic does not execute. |
| MT-24 | Tenant admin changes a user's role. | New permissions take effect within cache/revocation SLA and are audited. |
| MT-25 | Platform admin performs break-glass access. | Separate permission, reason, approval, and full audit required. |
| MT-26 | Inspect audits/traces/logs after requests. | No raw access/refresh/ID tokens or secrets present. |
| MT-27 | RLS enabled and application role tries querying another tenant. | Database returns 0 rows or denies per policy. |
| MT-28 | RLS connection reused after transaction rollback. | Previous tenant setting no longer active on next request. |

Cross-tenant tests must cover read, write, delete, list, search, export, bulk updates, and admin endpoints. Testing only `GET /projects/{id}` is insufficient because bugs often hide in list queries, reports, and background jobs.

## 16. Acceptance Criteria

The project passes when all conditions are met:

- Tokens are fully validated for issuer, audience, lifetime, signature/introspection, and access token profile.
- Tenant context is constructed strictly from the verified principal.
- Membership and roles are checked within the active tenant.
- Every repository method handling tenant-owned data includes a tenant predicate.
- Database constraints prevent cross-tenant project/member relationships.
- Tenant cannot be switched via path/header/body or by guessing UUIDs.
- Revoked memberships take effect within the chosen SLA.
- Integration tests cover JWT and/or opaque token paths matching the actual token type.
- Tests cover bypass attempts, async flows, caching, database connection reuse, and RLS if enabled.
- Audits are sufficient for investigation without storing bearer tokens or secrets.
- Documentation describes the tenant model, role matrix, token profile, and revocation procedures.

## 17. Project Deliverables

The implementation team should deliver:

1. Architecture diagram and token/tenant context flow.
2. SQL migrations and description of composite keys/foreign keys.
3. Authorization matrix approved by product/security owners.
4. Resource server configuration and dummy test token examples.
5. Source code for `TenantActor`, membership policy, service, and repository scoping.
6. Integration test report covering matrix MT-01 through MT-28.
7. List of endpoints, scopes, and error semantics.
8. Audit event schema and retention/redaction rules.
9. Known limitations, such as membership caching and revocation SLA.

**Key takeaway:** Multi-tenant authorization does not stop at adding `tenant_id` to a JWT or database. The access token establishes verified identity and tenant context; membership determines whether the user still belongs to the tenant; the service enforces resource-level permissions; and repositories and database constraints keep all operations within the right tenant. These four layers must work together and be verified with cross-tenant access tests.

## Reference Documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and authorization server/resource server.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sending bearer access tokens to APIs.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating JWTs, issuers, audiences, and safe algorithms.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting access tokens and refresh tokens.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): verifying every request and never implicitly trusting internal networks.
- [OWASP API Security Top 10 — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): IDOR/BOLA risks when object-level permissions are missing.
- [Spring Security — OAuth 2.0 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): configuring a JWT resource server.
- [PostgreSQL — Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html): row-level security and row policies.
