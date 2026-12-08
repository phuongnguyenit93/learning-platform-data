# Tenant Boundary and Ownership

In the **Object authorization** chapter of the `SECURITY_API_SECURITY` module, tenant boundary and ownership are the two core relationships used to decide whether an identity can access a specific object. Authentication tells us who is calling the API; function-level permissions tell us what kinds of actions they may perform; checking tenant and ownership determines whether that action is permitted on the exact data being requested.

A logged-in user with `project:read` permission is still not implicitly permitted to read every project. A project may belong to another tenant, reside in a workspace the user has not joined, or be shared only with a specific group. Therefore, the API must verify the relationship between principal, tenant, object, and action on the server across every access path: reading a record, listing collections, updating, deleting, downloading files, searching, batch processing, or running background jobs.

## 1. Distinguishing Tenant Boundary from Ownership

**Tenant** is the organizational or customer scope within which data and operations are managed independently. In a SaaS system, each tenant typically has its own users, resources, configurations, and business data. The tenant boundary prevents one tenant from reading, modifying, deleting, or impacting another tenant's data.

**Ownership** is the relationship of owning or controlling a specific object. The owner may be a user, a team, a workspace, or the tenant itself. An object may belong to tenant A while only certain members of tenant A may access it. Conversely, one person may belong to multiple tenants without holding the same permissions in each tenant.

These two concepts do not replace each other:

| Check | Question | Example |
|---|---|---|
| Tenant boundary | Is the object within the tenant the request is operating in? | Does the project belong to tenant `acme` or `globex`? |
| Membership | Is the principal an active member of that tenant? | Is the user still a member of tenant `acme` with an unrevoked membership? |
| Ownership / relationship | Does the principal have an authorized relationship with the object? | Is the user the owner, a workspace member, or a project collaborator? |
| Action permission | Is the principal allowed to perform this action? | Can the user view but not delete the project? |

An access decision typically requires combining all four questions. Comparing `tenantId` alone is insufficient if a tenant has multiple groups and object-level permissions. Checking `ownerId` alone is also insufficient if the owner has left the tenant or ownership has been transferred.

For example, a project might look like this:

```text
Tenant: acme
  Workspace: finance
    Project: annual-budget
      owner: user-17
      collaborators: user-21, user-34

Tenant: globex
  Workspace: finance
    Project: annual-budget
      owner: user-17
```

Two projects can have the same name and even the same owner ID if IDs are issued in separate namespaces. Never infer the tenant from a resource name or solely from an ID. Every query must be bound to a verified tenant and access relationship.

## 2. Determining Tenant Context from Verified Identity

The server must construct a **security context** for each request. This context holds the authenticated principal, active tenant, memberships or required claims, and information used for authorization checks. The source of this context must be trusted data such as a verified token, server-side session, or membership looked up from the identity management system.

Never treat the following values as proof of access merely because they appear in the request:

- `tenantId`, `ownerId`, `userId`, or `role` in the JSON body.
- Arbitrary headers like `X-Tenant-Id` unless matched by the server against the principal.
- Query parameter `?tenant=...` or a tenant embedded in the path.
- Cookies or metadata that the client can tamper with without verification.

A client may need to select a tenant when a user belongs to multiple organizations. Selecting a tenant is only a context request; the server must verify that the principal has an active membership in the chosen tenant before using that tenant for data queries.

A sound processing flow:

```mermaid
flowchart TD
    A[Request + access token] --> B[Verify token and principal]
    B --> C[Read requested tenant]
    C --> D{Does principal have valid membership?}
    D -->|No| X[Reject request]
    D -->|Yes| E[Build tenant security context]
    E --> F[Query object within tenant]
    F --> G{Authorized relationship with object?}
    G -->|No| Y[Deny per policy]
    G -->|Yes| H{Permitted to perform action?}
    H -->|No| Z[Deny action]
    H -->|Yes| I[Execute business logic]
```

If the token contains `tenant_id`, clearly define whether that claim represents the token's sole tenant, default tenant, or tenant selected at issuance. Do not use a stale claim or ambiguous semantics to access another tenant. If membership can be revoked while a token remains valid, the system must have a mechanism to reflect that change according to security requirements: membership lookup, permission versioning, short-lived tokens, or appropriate revocation mechanisms.

Example request:

```http
GET /v1/tenants/acme/projects/prj_123
Authorization: Bearer <access_token>
```

`acme` in the path helps route and clarify which resource the client wants to access. It does not grant permission to the caller on its own. The server must verify that the caller can operate in tenant `acme`, then verify that project `prj_123` belongs to that tenant and the caller has an authorized relationship with the project.

## 3. Ownership Models and Access Relationships

Not every system has a single `owner_id` column. Before implementing authorization, describe the actual relationship model.

### 3.1. Common Models

| Model | Relationship | Example Rule |
|---|---|---|
| Tenant-owned | Object belongs to the tenant | Members with `document:read` in the tenant can read documents per policy |
| User-owned | Object belongs to a user | Only the owner and shared recipients can view personal profiles |
| Team / workspace-owned | Object belongs to a team or workspace | Workspace members with corresponding permissions can operate on it |
| Shared / delegated | Object is shared with another principal | Collaborators only have permissions within the granted scope and duration |
| System-owned | Object is managed by the platform | Only authorized services or operational roles can access it |

An object can combine multiple relationships. For example, a report belongs to a tenant, resides in a workspace, was created by one user, and is shared with a group. Access rules must specify which relationships apply and which take precedence when conflicts arise.

### 3.2. Owner Is Not the Same as Creator

`created_by` records who created the object; `owner_id` indicates who currently owns or is responsible for it; `tenant_id` defines the organizational boundary. These three values can differ.

For example, a support agent creates a ticket on behalf of a customer. The agent is the creator, while the customer or tenant is the business owner. If the implementation uses `created_by` to decide all access rights, the ticket could remain exposed to the creator even after they lose support permissions or leave the tenant.

Keep field names and semantics distinct. When transferring ownership, update the ownership relationship through a controlled business workflow and write an audit log; never modify `created_by` to simulate an ownership transfer.

### 3.3. Roles Do Not Describe All Object Relationships

RBAC (Role-Based Access Control) assigns permissions by role, such as `TENANT_ADMIN`, `EDITOR`, or `VIEWER`. Roles are useful for describing functional permissions within a scope. However, two users with the same role may be permitted to access different objects based on ownership, workspace membership, or sharing.

You can combine RBAC with relationship-based authorization or attribute-based policies:

- Role determines the types of actions a principal can perform.
- Relationship determines how the principal relates to the object.
- Attributes such as state, data classification, tenant, and share expiration add conditions.

Example policy for reading a project:

```text
ALLOW project:read WHEN
  principal is an active member of project.tenant
  AND principal has project:read in that tenant
  AND (
    principal is project.owner
    OR principal is an active workspace member
    OR principal has an explicit project share
  )
  AND project.classification is allowed for principal
```

Policies should be expressed through one consistent mechanism across the application. Avoid scattering different permission conditions across controllers, repositories, and UIs so that every endpoint interprets rules differently.

## 4. Enforcing Tenant Scope Directly in Data Queries

A common mistake is looking up a record by ID first, then checking tenant or owner afterward. If a code branch skips the check, IDOR/BOLA can occur. A safer approach is to embed the tenant and required relationship conditions directly into the query that retrieves the object.

Unsafe SQL example:

```sql
-- Not restricted by tenant or ownership.
SELECT id, tenant_id, owner_id, name
FROM projects
WHERE id = :project_id;
```

Tenant-scoped query:

```sql
SELECT p.id, p.tenant_id, p.owner_id, p.name
FROM projects p
WHERE p.id = :project_id
  AND p.tenant_id = :tenant_id;
```

If policy requires owner or collaborator access, relationship conditions can be added to the query:

```sql
SELECT p.id, p.tenant_id, p.owner_id, p.name
FROM projects p
WHERE p.id = :project_id
  AND p.tenant_id = :tenant_id
  AND (
      p.owner_id = :principal_id
      OR EXISTS (
          SELECT 1
          FROM project_members pm
          WHERE pm.project_id = p.id
            AND pm.principal_id = :principal_id
            AND pm.status = 'ACTIVE'
            AND pm.can_read = TRUE
      )
  );
```

`tenant_id` and `principal_id` must come from the verified security context, never directly from the body. Add tenant membership and role conditions if policy requires them.

### 4.1. Scope Write, Update, and Delete Operations Too

Not only `SELECT` needs tenant scoping. `UPDATE` and `DELETE` must also include tenant and object permission conditions:

```sql
UPDATE projects
SET name = :new_name,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :project_id
  AND tenant_id = :tenant_id
  AND owner_id = :principal_id;
```

The application must inspect the affected row count. If it is 0, the object may not exist in the tenant, the caller is not the owner, or update conditions are no longer met. Return an error according to a policy that avoids disclosing resource existence.

For delete operations, avoid reading an unscoped record and calling `deleteById(id)`. Use a conditional delete statement or a tenant-scoped repository method. For multi-step operations, keep permission checks and updates inside an appropriate transaction to reduce the risk of state changing between steps.

### 4.2. Database Integrity Constraints

Application-level authorization is essential, and the database should also help prevent invalid data relationships. If a `project` belongs to tenant A, an associated `project_member` or `task` must not reference tenant B.

One design approach uses a composite unique key of tenant and ID, then creates foreign keys sharing the same tenant:

```sql
CREATE TABLE projects (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    owner_id UUID NOT NULL,
    name VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tasks (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    project_id UUID NOT NULL,
    title VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, project_id)
        REFERENCES projects (tenant_id, id)
);
```

This is a relational model example; syntax and key choices should be tailored to your database. A composite foreign key prevents a task from referencing a project in another tenant via this relationship. It does not replace caller permission checks.

Other constraints to consider:

- Unique constraints should usually include `tenant_id` if values only need to be unique within a tenant, such as project slugs.
- Indexes often need `tenant_id` as a leading column when most queries filter by tenant; final design depends on workload and query plans.
- Foreign keys should maintain tenant consistency between parent and child tables.
- With PostgreSQL, Row-Level Security (RLS) can provide an additional defense layer if session context is set securely and every connection is reset properly.

When using connection pools with RLS, never let a previous request's tenant context leak into the next request. Set context within a transaction, use transaction-local settings where appropriate, and test connection reuse. Misconfigured RLS or an application role with policy-bypass privileges can create a false sense of security.

## 5. Checking Relationships Across All Endpoint Types

Authorization must be consistent between an endpoint reading a single object and endpoints accessing the same object via another path.

### 5.1. Collections and Pagination

The `GET /projects` endpoint must filter by tenant and access relationships before pagination. Do not load all projects and filter in memory, as that wastes resources and can leak counts, ordering, or metadata.

```sql
SELECT p.id, p.name, p.updated_at
FROM projects p
WHERE p.tenant_id = :tenant_id
  AND EXISTS (
      SELECT 1
      FROM project_members pm
      WHERE pm.project_id = p.id
        AND pm.principal_id = :principal_id
        AND pm.status = 'ACTIVE'
        AND pm.can_read = TRUE
  )
ORDER BY p.updated_at DESC, p.id DESC
LIMIT :page_size;
```

Cursor pagination must bind the cursor to the query, tenant, and permission filters. If a client uses a cursor created in tenant A for a tenant B request, the server must reject it or generate results scoped strictly to context B; never let a cursor bypass the tenant predicate.

### 5.2. Nested Resources

With a route like `GET /projects/{projectId}/tasks/{taskId}`, never check only the task ID. Verify that the task belongs to the specified project, the project belongs to the current tenant, and the caller has permission on the project/task per policy.

Queries should fully express the parent-child relationship:

```sql
SELECT t.id, t.title, t.status
FROM tasks t
JOIN projects p
  ON p.tenant_id = t.tenant_id
 AND p.id = t.project_id
WHERE t.id = :task_id
  AND p.id = :project_id
  AND p.tenant_id = :tenant_id;
```

If an endpoint accepts both `projectId` and `taskId`, verify that a real relationship exists between them. Do not trust that the client sent a syntactically valid pair of IDs.

### 5.3. Bulk Operations and Exports

For requests containing a list of IDs, verify permissions on each object. One approach is querying the set of objects scoped by tenant and policy, then comparing the permitted ID set against the requested ID set. If any element is unauthorized, the contract must clearly state whether the operation is all-or-nothing or allows partial results.

Do not silently skip unauthorized IDs if the client might mistakenly assume every operation succeeded. For sensitive operations like bulk delete or ownership transfer, all-or-nothing within a transaction is usually easier to control. If business rules allow partial success, the response must list per-item outcomes without exposing cross-tenant data.

Export is also a data-read endpoint. Apply the same policy as list screens, including tenant, membership, ownership, exportable fields, and record limits. Never create an internal export path that skips authorization merely because it runs asynchronously.

### 5.4. Search and Filters

Search indexes, analytics stores, and reporting databases also hold data that must be scoped by tenant. Apply tenant filters on the server side before returning results. Never let clients pass an arbitrary tenant filter and assume the search engine enforced it properly.

When search returns snippets, counts, facets, or autocomplete suggestions, this metadata can also reveal document titles or the existence of out-of-scope objects. All result types must respect the same access boundaries.

## 6. Updating Permissions Safely Under Concurrency

A permission check that was valid at the start of a request can become stale before the write operation completes. For example, a user is removed from a workspace after the service checks membership but before updating the project.

To reduce this risk:

- Put relationship checks and write operations in the same transaction when permission data and business data share the same database.
- Use optimistic locking or versioning to detect concurrent object modifications.
- When permissions are managed in another service, define clear consistency semantics: permissions locked at start time, at commit time, or via time-limited leases.
- When revoking high-impact permissions, consider versioning policies or memberships so stale requests/jobs cannot keep using outdated decisions.
- Do not perform external side effects before the transaction and permission checks are confirmed; use an outbox or suitable coordination mechanism if emitting post-commit events.

For example, updating a project can include a version condition:

```sql
UPDATE projects p
SET name = :new_name,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE p.id = :project_id
  AND p.tenant_id = :tenant_id
  AND p.version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM project_members pm
      WHERE pm.project_id = p.id
        AND pm.principal_id = :principal_id
        AND pm.status = 'ACTIVE'
        AND pm.can_edit = TRUE
  );
```

If zero rows are updated, the application must classify the outcome according to contract: not found/unauthorized versus version conflict. Never re-query by global ID and return details distinguishing the cases if doing so leaks resources.

## 7. Preserving Tenant Boundaries Across Caches, Files, and Background Jobs

Tenant isolation does not stop at the primary database. Data flows through caches, object storage, queues, search indexes, reporting systems, and logs. Any of these can become an authorization bypass path.

### 7.1. Caches

Cache keys must include every factor affecting the result and access rights. For example, a key of just `project:prj_123` can cause a response built for tenant A to be served to a tenant B request if IDs are not globally unique or the cache does not check context.

A structure such as the following can be used:

```text
tenant:{tenantId}:project:{projectId}:principal:{principalId}:policy:{policyVersion}
```

Not every cache must contain `principalId`; that depends on whether the cached entry is a shared record within a tenant or a permission-filtered response. However, keys and invalidation logic must accurately reflect data scope. When membership or sharing is revoked, cached entries holding stale permission results must expire or be invalidated.

### 7.2. Object Storage and Signed URLs

File paths should have a tenant namespace or server-managed opaque identifiers. Never let clients dictate the target bucket/key. Before issuing a signed URL, the server must verify the caller can read or write that exact object within the current tenant.

Signed URLs are bearer capabilities: anyone holding a valid URL can use it with the permissions the URL grants. Therefore, set an appropriately short lifetime, restrict HTTP method and object, avoid logging URLs in public logs, and revoke or rotate them when required. A signed URL must never permit listing a bucket or accessing neighboring objects.

### 7.3. Queues and Background Jobs

Messages or jobs should carry the tenant ID, actor/service identity, resource ID, and processing purpose as needed. Consumers must verify that the message came from a trusted producer and re-query resources within the tenant scope. Never trust `tenantId` in a message merely because the message arrived via an internal queue.

For jobs triggered by user requests, permission decisions need clear semantics: is the job allowed to complete under the permissions frozen at enqueue time, or must permissions be re-checked at execution time? For sensitive operations and long-running jobs, re-verifying membership, ownership, and object state is usually necessary. If business rules require preserving permissions granted at enqueue time, store a scoped, time-limited authorization grant rather than just a role string.

### 7.4. Search, Analytics, and Logs

Indexed documents must carry a tenant key assigned from server data and protected against client tampering. Search queries must enforce tenant filters and policy filters. Analytics and export pipelines must preserve tenant context across every transformation step.

Logs should avoid full payloads or sensitive tenant data. When correlation is needed for investigation, log tenant ID, actor ID, resource ID, and policy decision at a minimal level; restrict log access so users of one tenant cannot view events from another tenant.

## 8. Privileged Access and Cross-Tenant Flows

Some legitimate business operations require accessing multiple tenants: support agents handling tickets, platform-wide metric aggregation, data migrations, or partner reconciliation. These are privileged capabilities and must be designed as explicit policies.

Never create a generic flag such as `isAdmin=true` to bypass all tenant checks. Instead, define:

- Which principals/services are permitted cross-tenant access and for what purpose.
- Which object types, actions, and tenants are in scope.
- Whether a support ticket, approval, expiration, or access reason is required.
- Whether step-up authentication is required for sensitive data.
- Which events must be audited and who may view those audit logs.
- How privileged access is revoked and how anomalous access is detected.

For example, a support agent may be granted `support:read-ticket` in an assigned tenant for a specific ticket, with an expiration time and a recorded reason. This grant does not automatically permit reading every project, profile, or file in that tenant.

For service-to-service calls, service identities must be authenticated independently and permissions scoped by workload, tenant, and operation. Do not unconditionally forward user access tokens to other services. When delegation is needed, use token exchange or explicit grants with clear audience, scope, and subject; receiving services must verify those attributes.

## 9. Implementation Example in Java/Spring

The example below illustrates passing a verified tenant context into a service and scoping queries at the repository. Types such as `CurrentPrincipal`, `TenantMembershipService`, and `ProjectRepository` are illustrative; real applications must integrate with existing authentication and policy mechanisms.

```java
public record TenantContext(
        UUID tenantId,
        UUID principalId,
        long membershipVersion
) {}
```

The tenant context is created only after verifying membership:

```java
@Service
public class TenantContextResolver {
    private final TenantMembershipService memberships;

    public TenantContextResolver(TenantMembershipService memberships) {
        this.memberships = memberships;
    }

    public TenantContext resolve(CurrentPrincipal principal, UUID requestedTenantId) {
        TenantMembership membership = memberships
                .findActiveMembership(principal.id(), requestedTenantId)
                .orElseThrow(() -> new AccessDeniedException("Tenant access denied"));

        return new TenantContext(
                requestedTenantId,
                principal.id(),
                membership.version()
        );
    }
}
```

The repository requires tenant and principal as mandatory parameters:

```java
public interface ProjectRepository extends JpaRepository<Project, UUID> {

    @Query("""
        select p
        from Project p
        where p.id = :projectId
          and p.tenantId = :tenantId
          and (
              p.ownerId = :principalId
              or exists (
                  select pm.id
                  from ProjectMember pm
                  where pm.project = p
                    and pm.principalId = :principalId
                    and pm.active = true
                    and pm.canRead = true
              )
          )
        """)
    Optional<Project> findReadableProject(
            UUID projectId,
            UUID tenantId,
            UUID principalId
    );
}
```

The service enforces permissions and business logic inside a transaction:

```java
@Service
public class ProjectService {
    private final ProjectRepository projects;

    public ProjectService(ProjectRepository projects) {
        this.projects = projects;
    }

    @Transactional(readOnly = true)
    public ProjectResponse getProject(UUID projectId, TenantContext context) {
        Project project = projects.findReadableProject(
                        projectId,
                        context.tenantId(),
                        context.principalId())
                .orElseThrow(() -> new ResourceNotFoundException("Project not found"));

        return ProjectResponse.from(project);
    }
}
```

The key point is that the repository method explicitly expresses tenant and read relationship; the service does not call `findById(projectId)` and hope every caller remembers to check permissions. In production applications, add function permissions, property permissions, membership status, data classification, and response filtering per policy. `@PreAuthorize` can serve as an additional check for function permissions, but does not replace tenant-scoped queries.

If a controller receives a tenant ID from a path or header, it passes that value through `TenantContextResolver`; never pass it directly as a trusted parameter to the repository. Internal APIs must follow the same rule.

## 10. Testing Tenant Isolation and Ownership

Testing object authorization requires creating at least two independent tenants and multiple principals with distinct relationships. Testing only that a user can access their own resources will not catch cross-tenant flaws.

A sample test dataset:

| Principal | Tenant Membership | Relationship to Project A | Relationship to Project B |
|---|---|---|---|
| Alice | Tenant A: active | Owner | None |
| Bob | Tenant A: active | Read-only collaborator | None |
| Carol | Tenant A: revoked | Former owner | None |
| Dan | Tenant B: active | None | Owner |
| Eve | Tenants A and B: active | Viewer | Editor |

With this dataset, verify the following cases:

1. Alice reads and updates project A with owner permissions.
2. Bob reads project A but cannot update or delete if he only has read permission.
3. Carol is denied after membership revocation, even if she retains the ID or an old token according to revocation policy.
4. Dan cannot read project A by tampering with the ID or tenant in the URL, header, or query.
5. Eve accesses projects A and B according to her separate permissions in each tenant; membership in tenant B does not expand permissions in tenant A.
6. A user in tenant A cannot use a task ID from tenant B via a nested endpoint.
7. Collections, pagination, search, counts, autocomplete, and exports contain no out-of-scope data.
8. Bulk updates/deletes reject unauthorized IDs according to the documented all-or-nothing or partial-success semantics.
9. Caches do not return responses belonging to another tenant or principal; revoking a share invalidates caches per policy.
10. Signed URLs access only the intended object, method, and within the granted lifetime.
11. Background jobs do not continue out-of-scope operations when membership or permissions are revoked according to chosen semantics.
12. Cross-tenant support access requires a special grant, is properly scoped, and is audited correctly.

### 10.1. Negative Testing Must Verify Side Effects

For denied requests, verify that no out-of-scope data is read or written, no events are emitted, no files are created, no emails are sent, and no external services are called. A `403` or `404` response alone does not prove all side effects were prevented.

Test ID variations as well:

- Valid ID from another tenant.
- Non-existent ID.
- ID of a deleted or tenant-migrated object.
- Child object ID with a mismatched parent ID.
- Mixed list of IDs from allowed and disallowed tenants.
- Identical ID values across two tenants if the system uses tenant-scoped keys.

Test both direct paths and indirect paths such as nested endpoints, exports, downloads, WebSockets, GraphQL resolvers, webhook callbacks, and job status endpoints. Authorization is only effective if every access path obeys the policy.

## 11. Common Design Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Trusting client-sent `tenantId` | Callers switch themselves to another tenant | Verify membership and build tenant context server-side |
| Checking roles only | Users with the same role read each other's data | Combine tenant, ownership, and relationships |
| Checking owner ID only | Bypasses tenant boundaries or revoked memberships | Check tenant and relationship status in policy |
| Looking up by global ID and checking in controller | Another endpoint may forget the check | Enforce tenant scoping directly in repositories/queries |
| Filtering only the detail endpoint | Lists, search, or exports still leak data | Use the same policy across all access forms |
| Filtering only the primary database | Caches, files, queues, or search indexes leak data | Propagate tenant context through every data store and pipeline |
| Using `created_by` instead of `owner_id` | Permissions persist wrongly after transfer | Separate creator, owner, and tenant |
| Admin permission bypasses all checks | Creates unrestricted cross-tenant access paths | Use special grants with scope, expiration, and audit |
| Ignoring membership revocation | Stale tokens or caches keep granting access | Use versioning, short expiry, revalidation, and invalidation |
| Testing only the happy path | Fails to catch IDOR/BOLA | Test multi-tenant, multi-relationship matrices |

## 12. Pre-Release Review Checklist

- [ ] Every object has a clearly defined tenant or ownership scope.
- [ ] Creator, owner, tenant owner, and collaborator have distinct semantics.
- [ ] A tenant selected from a request is verified against active membership.
- [ ] Tenant context is constructed server-side from the authenticated principal.
- [ ] All detail, list, update, and delete queries are tenant-scoped.
- [ ] Object permissions are verified by ownership, membership, or share relationship.
- [ ] Nested routes verify the relationship between child object and parent object.
- [ ] Bulk operations, search, pagination, counts, and exports adhere to the same policy.
- [ ] Database constraints prevent cross-tenant parent-child relationships where appropriate.
- [ ] Cache keys and invalidation reflect tenant and permission scope.
- [ ] File storage, signed URLs, queues, background jobs, and search indexes preserve tenant boundaries.
- [ ] Membership/share revocation takes effect according to documented semantics.
- [ ] Cross-tenant access uses special grants with scope, expiration, and auditing.
- [ ] Tests include at least two tenants and principals with different relationships.
- [ ] Denied requests cause no side effects and disclose no out-of-scope metadata.
- [ ] Logs and metrics support investigation without exposing sensitive data.

## Conclusion

The tenant boundary defines the data scope an organization may access; ownership and sharing relationships determine which principal may act on each object within that scope. A secure API must verify membership, tenant, relationships, and action permissions on the server, while applying the same policy across every read/write path and every place where data is stored or processed. When tenant context is trusted, queries are always scoped, data relationships are protected, and tests cover cross-tenant access, the risk of BOLA/IDOR drops substantially.
