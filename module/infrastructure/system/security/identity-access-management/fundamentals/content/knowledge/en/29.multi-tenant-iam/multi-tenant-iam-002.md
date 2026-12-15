# Tenant identifier

## 1. What scope does a tenant identifier identify?

In a multi-tenant system, a tenant typically represents an organization, customer, or workspace with its own administrative and data scope. A **tenant identifier**, commonly called `tenant_id`, is the identifier used by the system to consistently reference that scope.

For example, a project management platform serves two companies:

| Attribute | Sao Mai Company | Dai Duong Company |
| --- | --- | --- |
| Display name | Sao Mai | Dai Duong |
| Tenant identifier | `tnt_7c91a2` | `tnt_b03f84` |
| User-friendly URL | `/workspaces/sao-mai` | `/workspaces/dai-duong` |
| Shared member | User Lan | User Lan |
| Lan's role | Administrator | Viewer |

The IDs in this lesson are for illustration only, not recommendations on length or generation algorithms.

Lan is still one user, yet has two memberships and two different permission sets. When Lan submits a request to delete a project, the system must simultaneously know:

- Who is making the request?
- Which tenant does the request apply to?
- Does that person have permission to delete projects in that tenant?
- Does the target project belong to that exact tenant?

The tenant identifier answers the second question and supports checking the fourth. By itself, a tenant ID proves neither identity nor authority.

A principle to uphold throughout:

> Knowing a tenant ID does not mean having access to that tenant. A tenant identifier is identification metadata, not a credential or proof of authorization.

## 2. Distinguishing tenants from users, applications, and resources

The following entities may relate to one another, but they are not interchangeable:

| Identifier | Represents | Does not prove on its own |
| --- | --- | --- |
| `tenant_id` | Customer or organization scope within the application | That the caller is a member of the tenant |
| `user_id` or internal principal ID | A user identity | That user's permissions in every tenant |
| `client_id` | A client application in an OAuth/OIDC system | The target tenant of every request |
| `project_id`, `document_id` | A business resource | That the caller may access the tenant containing the resource |
| Email domain | An attribute of an email address | Tenant membership or administrative authority |
| Organization ID from IdP | An organization or scope defined by the IdP | A one-to-one relationship with an internal business tenant |

One tenant may use multiple IdP connections. Conversely, the same identity provider may authenticate users belonging to multiple tenants in the application.

Do not assume that a provider's `tenant_id`, a realm name, a subscription ID, and the application's business tenant share the same meaning. When linking is needed, store an explicit mapping between the external identifier and the internal tenant identifier.

For example:

```text
Internal tenant: tnt_7c91a2
  ├─ Workforce SSO connection: connection_workforce_01
  ├─ Partner SSO connection:   connection_partner_02
  └─ Managed fallback local accounts
```

In OIDC identity federation, the `issuer + subject` pair distinguishes identities across issuing sources. The relationship between that identity and a tenant must still be established by the application rather than inferred solely from a matching email.

## 3. Designing a stable tenant identifier

### 3.1. Decouple internal keys from display names and slugs

Company names can change. URL slugs can change for branding, naming collisions, or product requirements. The tenant identifier should remain stable so that access permissions, data, and audit history continue referencing the same entity.

```text
id:           tnt_7c91a2
display_name: Sao Mai Company
slug:         sao-mai
status:       ACTIVE
```

If the company renames itself to Sao Mai Group, only the display name and slug need updating through the application workflow. There is no need to update every foreign key or rewrite all tenant permissions.

Paths may use slugs for readability, but the server must resolve the slug to the canonical tenant identifier before checking permissions or accessing data.

### 3.2. Recommended properties

A tenant identifier contract should clearly specify:

- **Unique within its usage scope:** no two distinct tenants share the same key in the registry used by services.
- **Immutable/stable:** renaming, changing domains, or switching IdPs does not automatically alter the key.
- **Deterministic format:** data type, length, allowed characters, and case-sensitivity rules must be consistent.
- **Opaque/non-sensitive:** avoid embedding personal names, emails, or business details into the key.
- **Controlled allocation:** tenant creation must enforce uniqueness and persist successfully before granting usage rights.
- **Explicit lifecycle:** distinguish active, suspended, deleting, and deleted tenants.

A UUID or an ID-generation scheme suited to the architecture may be used. Even when an algorithm has a very low collision probability, a uniqueness constraint in the registry store remains a necessary safeguard.

Hard-to-guess IDs reduce direct enumeration, but they do not replace permission checks. A valid UUID leaked in a URL or log must never turn into an access pass.

Avoid reusing a deleted tenant's ID for a new tenant. Stale tokens, old events, or archived data referencing that ID could be misinterpreted as belonging to the new tenant.

### 3.3. Defining uniqueness scope across environments

If a tenant identifier is only unique within a single environment, aggregation systems must also carry the environment context.

```text
(production, tnt_7c91a2)
(staging,    tnt_7c91a2)
```

Never treat a locally unique key as globally unique when merging logs, analytics, or events across multiple deployments. Also never let an unrecognized tenant automatically fall back to a default tenant in an operational environment.

## 4. Requested tenant vs. verified tenant

Applications often receive tenant information from multiple places:

| Source | Example | Initial interpretation |
| --- | --- | --- |
| Hostname | `sao-mai.example.com` | Hint of the tenant the user wishes to open |
| Path | `/tenants/tnt_7c91a2/projects` | Target tenant requested by the client |
| Header | `X-Tenant-ID: tnt_7c91a2` | Data provided by the header sender |
| Body or query | `tenantId=tnt_7c91a2` | Input parameter requiring validation |
| Server-side session | Currently selected tenant in session | Stored context that may need re-validation |
| Accepted access token | Tenant claim per application contract | Authenticated issuer assertion, still requiring interpretation and authorization |

The critical distinction is **provenance and trust**, not field name. A header named `X-Verified-Tenant` sent by a client is still unverified.

Two concepts can be separated in design:

```text
RequestedTenant
  The tenant the caller wants to operate in.

AuthorizedTenantContext
  The tenant the server has confirmed is valid
  for the principal, tenant state, and access policy.
```

Only the second context may be passed into business operations requiring tenant authorization.

### 4.1. Processing sequence for a request

A typical flow includes these steps:

1. Authenticate the credential or session to obtain a trusted principal.
2. Read and normalize the target tenant from the API-designated location.
3. Look up the registry to confirm the tenant exists and its state permits operations.
4. Verify the principal has a valid access relationship with that tenant.
5. Build a tenant context for that exact request.
6. Authorize the action and resource within the tenant.
7. Access data restricted by the tenant context.

The relationships in step 4 may be user membership, a workload grant, or a governed special support mechanism. Do not force every principal into being a user with standard membership.

For unauthenticated endpoints, such as a login page or public workspace landing page, a tenant from the URL may be used for routing or UI branding. Resolving the tenant at that stage must not grant access to private tenant data.

### 4.2. Never silently reconcile conflicting sources

Suppose:

```text
Path: /tenants/tnt_7c91a2/projects
Token bound to tenant: tnt_b03f84
```

If a token is valid only for a single tenant, the server must reject this conflicting request. Do not take the token's tenant to write data while taking the URL's tenant to form cache keys or write audit logs.

If the product uses a general identity token and looks up membership per request, the path tenant may select the operational scope. That is a different contract and must be designed explicitly.

Choose one consistent rule instead of letting each controller decide precedence among path, token, or header.

## 5. Tenant identifiers in tokens and login sessions

### 5.1. A tenant claim does not automatically grant access

Example payload of an application-defined access token:

```json
{
  "iss": "https://identity.example.com/",
  "sub": "user_82a6",
  "aud": "project-api",
  "exp": 2000000000,
  "tenant_id": "tnt_7c91a2",
  "scope": "projects:read"
}
```

`tenant_id` in this example follows an application contract; not every access token contains this claim or uses the same name and semantics.

APIs must accept only the proper access token type and perform validation per the agreed mechanism, such as verifying the signature and allowed algorithms for JWTs, issuer, audience, expiration, and related constraints. Decoding the payload alone is insufficient. Do not use an ID token as an API access token.

After the token passes validation, the server must still verify:

- Is the issuer trusted to assert this tenant?
- Does the tenant in the token match the request's target tenant?
- Is the tenant currently permitted to operate?
- Do scopes, roles, or policies permit the specific action?
- Does the resource actually belong to that tenant?
- Are the permissions in the token still valid with respect to revocation mechanisms and acceptable staleness?

A validly signed token intended for a different API must never become a valid source of tenant context for the current API.

### 5.2. Two common tenant-selection models

| Model | How it works | Considerations |
| --- | --- | --- |
| Session or token bound to one tenant | User selects a tenant; server creates context or issues a token for that tenant | Switching tenants requires re-verification; old tokens do not change meaning |
| Shared identity, per-request tenant selection | API receives target tenant and checks tenant access on each request | Every entry point must use the same tenant-context establishment mechanism |

For multi-tenant users, avoid dumping all permissions across all tenants into an unscoped role set. For instance, `ADMIN` in tenant A must never be interpreted as `ADMIN` in tenant B.

If the active tenant is stored in a server-side session, pay special attention to multiple browser tabs. Tab A may have tenant A open while Tab B switches the session to tenant B. State-changing endpoints should verify the explicit target tenant and consistency with session context so actions from the older tab do not silently write to another tenant.

When membership is revoked or a tenant is suspended, the design must define when permissions cease to apply. Unexpired tokens or stale membership caches can allow permissions to linger unless corresponding validation or invalidation mechanisms exist.

## 6. Binding the tenant into permission and data-access models

### 6.1. Membership is a tenant-scoped relationship

A minimal model might look like:

```text
Tenant(id, status, ...)
User(id, ...)
Membership(tenant_id, user_id, status, ...)
RoleAssignment(tenant_id, user_id, role_id, ...)
Project(tenant_id, id, name, ...)
```

Depending on the system, role definitions may be shared or tenant-created. Even so, a role assignment granted to a user must have an explicit tenant scope.

Example with Lan:

```text
(tnt_7c91a2, user_lan, ADMIN)
(tnt_b03f84, user_lan, VIEWER)
```

Do not flatten this into:

```text
user_lan -> [ADMIN, VIEWER]
```

The second form strips away tenant context and can spread administrative privileges into other scopes.

### 6.2. Resource queries must bind the tenant

Example parameterized query:

```sql
SELECT id, name
FROM projects
WHERE tenant_id = :authorized_tenant_id
  AND id = :project_id;
```

`:authorized_tenant_id` must come from the server-established tenant context, never raw from an arbitrary body field.

The query above prevents retrieving a project from another tenant in this query scope, but it does not by itself prove permission to read the project. Role, ownership, or policy checks must still run.

`UPDATE`, `DELETE`, count queries, exports, and searches must preserve the same constraint. Protecting only a list view while omitting a file download or update endpoint is insufficient.

When creating a resource:

```text
project.tenant_id = authorizedTenantContext.tenantId
```

If an API allows the client to pass `tenant_id` in the body, explicitly define how it is validated against the target tenant. Never use mass-assignment/auto-binding of all body fields to overwrite the server-established tenant.

### 6.3. Protecting relationships between resources

Suppose a task references a project. Checking that the task has the right tenant is insufficient if `project_id` points to a project in another tenant.

A relational design can use:

```text
Project:
  UNIQUE (tenant_id, id)

Task:
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES Project (tenant_id, id)
```

Exact implementation syntax depends on the database and key structure. The invariant to preserve is that the task and project are constrained to the same tenant rather than relying solely on every code path remembering to check.

Additional mechanisms such as storage partitioning, separate schemas, or row-level security can strengthen isolation. They must be configured and tested for the actual architecture; having a `tenant_id` column does not create tenant isolation on its own.

## 7. Application-layer processing example

Java-style pseudocode:

```java
record AuthorizedTenantContext(
    String tenantId,
    Principal principal
) {}

ProjectView readProject(
    HttpRequest request,
    String requestedTenantId,
    String projectId
) {
    Principal principal = authentication.requirePrincipal(request);

    Tenant tenant = tenantRegistry.requireActive(
        tenantIds.parseCanonical(requestedTenantId)
    );

    AuthorizedTenantContext context =
        tenantAccess.requireContext(principal, tenant);

    Project project = projectRepository
        .findByTenantAndId(context.tenantId(), projectId)
        .orElseThrow(this::notFound);

    authorization.require(context, "project:read", project);

    return projectViews.forAuthorizedReader(context, project);
}
```

This is an architectural illustration, not runnable production code. `requireContext` and `authorization.require` represent mandatory system checks.

Key points to observe:

1. The input tenant is parsed according to the defined format.
2. The principal comes from the authentication layer.
3. Tenant access is verified before querying business data.
4. The repository receives the established tenant alongside the project ID.
5. Read permission is verified before returning data.

APIs need a consistent policy for when a resource does not exist or the caller is not permitted to know it exists. Some systems return `404` to limit existence disclosure, while others return `403` per product contract. Whichever is chosen, never return another tenant's content or leak sensitive details in error messages.

Tenant context should be passed explicitly or via a lifecycle-managed request context. If thread-locals are used, they must be cleared after the request and properly handled across thread switches, executors, or reactive contexts; never assume asynchronous tasks inherit context safely on their own.

## 8. Maintaining tenant context outside HTTP requests

### 8.1. Caches

A cache key containing only the project ID can cause two tenants to share results when IDs are unique only within a tenant.

```text
Insufficient in a locally-scoped ID model:
  project:42

Tenant-scoped:
  tenant:tnt_7c91a2:project:42
```

Even when project IDs are globally unique, including the tenant in the cache key helps express and manage scope. However, a tenant-scoped cache key does not replace authorization checks before returning cached values.

For permission caches, keys typically must account for the tenant, principal, and policy-affecting attributes. When memberships or policies change, appropriate expiration or invalidation mechanisms must exist.

### 8.2. Background tasks and queues

A job must explicitly carry its target tenant:

```json
{
  "job_id": "job_319",
  "tenant_id": "tnt_7c91a2",
  "operation": "EXPORT_PROJECTS",
  "requested_by": "user_lan"
}
```

This payload only describes business data; it does not prove the job is authorized. Consumers must rely on producer identity, message-publishing permissions, and processing contracts to trust the job source.

At execution time, determine who holds authority:

- The job runs on behalf of the user using permissions valid at execution time.
- The job runs using a workload identity authorized for the tenant.
- The job runs under a bounded, time-limited delegation mechanism.

This is a business and security choice that must be documented in the design. Never treat a self-declared `requested_by` field as proof of authorization.

Consumers must set the tenant context for each job and clear it afterward, even on failure or retry. Avoid retaining the previous job's tenant in a worker processing the next job.

### 8.3. Files, search, and inter-service communication

Object storage, search indexes, export paths, and notification channels also require tenant binding. An object key like `tenants/{tenant_id}/exports/{file_id}` aids storage organization, yet download permission must still be verified before issuing links or serving data.

When passing tenant context across services, the receiving service must authenticate the caller and verify context provenance per the trust model. If a gateway attaches an internal header, it must strip client-spoofed values; downstream services must also be protected against paths bypassing the gateway.

Never let a broadly privileged service act on an arbitrary tenant simply because the caller supplied a `tenant_id`. That is the confused deputy problem where a privileged service is exploited to act outside the caller's authorized scope.

## 9. Tenant identifiers in auditing and operations

Audit logs must record both the actor and operational scope:

```text
actor_id=user_lan
tenant_id=tnt_7c91a2
action=project.delete
resource_id=project_42
decision=DENY
request_id=req_8f12
```

For customer support or platform administration, distinguish:

- The identity of the staff member performing the action.
- The affected customer tenant.
- The special grant mechanism and granted scope.
- The impersonated identity, if any.
- Reason, time limit, and operation outcome when required by that mechanism.

Do not turn support accounts into administrators of every tenant just to avoid modeling privileged access. Also do not invent a fake tenant ID like `ALL` and let every layer interpret it as global access.

Tenant identifiers routinely appear in URLs and logs and are therefore not secrets. Even so, they remain metadata linking activity to customers; log viewing permissions and cross-tenant search capabilities must be governed. Never log tokens or credentials just to trace tenants.

## 10. Scenarios to test

| Scenario | Expected outcome |
| --- | --- |
| Member of tenant A changes path to tenant B | Cannot access B without corresponding authorization |
| Admin of A who is also a viewer of B | Administrative permissions in A do not apply in B |
| Token bound to A sent to a request targeting B | Rejected per token and API contract |
| Create-project body specifies a different tenant than context | Rejected or handled per explicit rule; never writes to the other tenant |
| Project ID belonging to B appears in a request scoped to A | Does not return or modify B's project |
| Task in A references a project in B | Blocked by business validation and appropriate data constraints |
| Two tabs actively using two different tenants | Actions from the old tab do not silently switch target tenant |
| Membership revoked while token remains unexpired | Behavior matches defined revocation mechanism and staleness window |
| Job A fails and consumer picks up Job B | Job B does not inherit A's tenant context |
| Client injects an internal tenant header | Never treated as verified context |
| Tenant is suspended or deleted | Operations blocked per lifecycle; ID is never mistakenly assigned to a new tenant |
| Cache or export endpoint used across tenants | No data or permission leakage between tenants |

These scenarios highlight the responsibility boundaries of a tenant identifier: the tenant ID must work together with the principal, authorization policy, and resource constraints. Only when all three parts are wired consistently throughout the entire flow does a tenant identifier truly support permission and data isolation in a multi-tenant IAM system.
