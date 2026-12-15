# Tenant-scoped role

## 1. Roles must carry a tenant scope

A **tenant-scoped role** is a way of organizing roles and role assignments so that permissions take effect only within a specific tenant. In SaaS applications, a tenant usually represents a customer, organization, or workspace with its own data and administrative boundaries.

For example, Lan participates in two organizations on the same project management platform:

| User | Tenant | Role | Effective permissions |
|---|---|---|---|
| Lan | Minh An | Project Administrator | Administer projects within Minh An per granted scope |
| Lan | Bac Hai | Project Reader | Read projects within Bac Hai per granted scope |

Lan logs in once, yet does not carry Minh An administrative privileges into Bac Hai. When Lan switches workspaces in the UI, the system must re-determine permissions in the target workspace.

A check like `user.hasRole("ADMIN")` omits crucial details: admin of which tenant, over which resource types, and under what conditions? If the answer relies solely on a role name, one customer's privileges can be used to affect another customer's data.

Tenant-scoped roles allow RBAC models to express this boundary accurately. They do not replace identity verification, object-level authorization, or data isolation; those mechanisms must work together.

## 2. Distinguishing role definitions from role assignments

A **role definition** describes a set of permissions. A **role assignment** binds that definition to a principal at a specific scope.

For example:

```text
Role definition:
  Project Reader -> project:read, document:read

Role assignment:
  principal=lan
  tenant=minh-an
  role=Project Reader
  scope=project/audit-2027
```

The name `Project Reader` does not grant Lan permissions on its own. The assignment is what proves Lan holds that role in the Minh An tenant and on project `audit-2027`.

The model can be expressed as a tuple:

```text
assignment = (
  principal,
  tenant,
  roleDefinition,
  resourceScope,
  validity,
  conditions
)
```

Azure RBAC also separates three core elements of a role assignment: security principal, role definition, and scope. This illustrates scoped permission thinking; Azure's scope tree is not a mandatory default for every SaaS application's tenant design. [Microsoft Learn: Azure RBAC overview](https://learn.microsoft.com/en-us/azure/role-based-access-control/overview).

In practice, the phrase "tenant-scoped role" is used in two ways:

- **Tenant-owned role definition:** a tenant defines its own role definition, such as `custom-auditor` in Minh An.
- **Tenant-scoped role assignment:** a shared role template is assigned independently across multiple tenants.

A system may use both. What is mandatory is that every access decision resolves the tenant scope of the permission, even when the role definition originates from a shared catalog.

## 3. Sharing role templates without sharing granted permissions

A platform may offer standard templates like `Reader`, `Editor`, and `Tenant Administrator` to every customer. Sharing templates keeps definitions consistent, but does not turn assignments into platform-wide grants.

```text
Shared catalog: Project Reader
          |
          +-- Lan's assignment at Minh An
          |
          +-- Huy's assignment at Bac Hai
```

Another design instantiates separate role definitions inside each tenant from a shared template. In that model, `role_id` differs between Minh An and Bac Hai even when display names match.

| Component | Shareable? | Invariant to preserve |
|---|---|---|
| Permission codes such as `document:read` | Yes, if semantics are uniformly platform-defined | Permissions do not carry tenant scope on their own |
| Standard role templates | Yes | Editing templates needs versioning policies and clear impact analysis |
| Custom role definitions | Typically per-tenant | Tenant A must not edit B's role definitions |
| User or workload assignments | Must be bound to a specific tenant | Never infer from assignments in another tenant |
| Platform administration roles | Separate scope | Never conflate with tenant administrator |

Do not use display names as security keys. Two customers can both create a role named `Auditor`, yet hold different permissions and scopes. Look up by `tenant_id` alongside a stable role ID; if definitions are global, clearly distinguish the global namespace and govern who may assign them.

For custom roles, tenants may select only permissions the platform allows them to manage. Creating a new role must never become a way to grant internal permissions such as platform-wide operations, reading platform secrets, or crossing customer boundaries.

## 4. Membership, role, and resource scope are three distinct pieces of information

Membership answers "does the principal have a valid relationship with the tenant?" Role answers "which actions may the principal perform?" Resource scope answers "which set of resources do those actions apply to?"

In models requiring membership, merely belonging to a tenant does not automatically allow reading all data. Conversely, an old assignment must not remain effective once membership is suspended or terminated.

```text
Minh An Tenant
  Lan's membership: ACTIVE
  Assignment 1: Project Reader, scope=project-10
  Assignment 2: Project Editor, scope=project-20

Bac Hai Tenant
  Lan's membership: ACTIVE
  Assignment 3: Project Reader, scope=project-30
```

Lan may edit project 20 at Minh An, but that does not grant editing rights on project 10 or project 30.

If an application supports permission inheritance from tenant down to project and document, that inheritance must be defined in the resource model. Never apply string prefix rules like "scopes starting with the same prefix are permitted." Similarly formatted IDs or paths do not prove two resources sit in the same authorization tree.

Do not inherit across sibling tenants. Permissions in Minh An do not cover Bac Hai simply because both appear under the same corporate group in the UI. If a parent organization has authority to manage multiple tenants, that must be explicitly modeled and approved as a separate administrative relationship.

In external-sharing models, applications may use external principals or grants instead of regular memberships. Whichever model is chosen, role assignments must still be bound to the resource tenant and never automatically inherit administrative rights from the source organization.

## 5. Authorization decisions must evaluate the matching single assignment

For a request to read document `doc-41` in Minh An's project `project-10`, the system must verify:

1. Caller identity has been verified and mapped to a stable principal.
2. Target tenant is active and the principal's relationship with the tenant meets policy.
3. The document truly belongs to Minh An and the project in question.
4. At least one active assignment exists for the principal at Minh An whose role includes `document:read` and whose scope covers that document.
5. Additional conditions and mandatory deny rules are satisfied.

The assignment check can be expressed as:

```text
exists assignment a:
    a.principal == verifiedPrincipal
    AND a.tenant == resource.tenant
    AND a.isActive(now)
    AND a.role.allows(requestedAction)
    AND a.scope.covers(resource)
    AND a.conditions.areSatisfied(context)
```

Checks must bind to the exact same relevant assignment. A common mistake is taking the union of permissions across all assignments, the union of all scopes, and cross-producting those two sets.

For example, Lan has `document:read` on project 10 and `document:write` on project 20. Never combine `document:write` from the project 20 assignment with the project 10 scope to allow editing documents in project 10.

Aggregating permissions across multiple roles can be valid when defined by policy, provided each effective permission retains its tenant, scope, and conditional basis. Where explicit denies, license limits, or ABAC policies exist, combination rules must be clearly defined; one allowing role must not accidentally bypass all other constraints.

## 6. Data model preserving tenant across relationships

A simple relational model can be organized as follows. This is an illustrative design, not a mandatory schema of a particular IAM product:

| Table | Key meaningful fields | Required constraints |
|---|---|---|
| `tenant_membership` | `tenant_id`, `principal_id`, `status` | Unique pair of tenant and principal |
| `role_definition` | `tenant_id`, `role_id`, `role_key`, `status` | Custom roles belong to the exact tenant |
| `role_permission` | `tenant_id`, `role_id`, `permission` | Reference role by tenant and role ID |
| `role_assignment` | `assignment_id`, `tenant_id`, `principal_id`, `role_id`, `scope_type`, `scope_id`, status and expiration | Membership, role, and scope must belong to the exact tenant |
| `project` | `tenant_id`, `project_id` | Unique pair of tenant and project |
| `document` | `tenant_id`, `document_id`, `project_id` | Reference project by tenant and project ID |

Using only `role_id` as a foreign key could allow an assignment in A to accidentally link to a role definition in B. Keys and foreign keys including `tenant_id` block such mismatched links at the data layer.

With polymorphic `scope_type` and `scope_id`, a standard foreign key cannot automatically verify every scope type. Options include a normalized scope table with a tenant owner, separate assignment tables per resource type, or transactional business validation. Do not assume adding a `tenant_id` column automatically guarantees full consistency.

`ACTIVE` status, assignment expiration, role status, and membership status must still be checked during authorization evaluation. Foreign keys enforce referential integrity; they do not prove the link is currently authorized for use.

The authorization query example below assumes role definitions are instantiated per tenant, supports only TENANT and PROJECT scopes, and involves no groups or additional inheritance:

```sql
SELECT EXISTS (
    SELECT 1
    FROM role_assignment a
    JOIN tenant_membership m
      ON m.tenant_id = a.tenant_id
     AND m.principal_id = a.principal_id
    JOIN role_definition r
      ON r.tenant_id = a.tenant_id
     AND r.role_id = a.role_id
    JOIN role_permission p
      ON p.tenant_id = r.tenant_id
     AND p.role_id = r.role_id
    JOIN document d
      ON d.tenant_id = a.tenant_id
    WHERE a.tenant_id = :verified_target_tenant
      AND a.principal_id = :verified_principal
      AND d.document_id = :document_id
      AND p.permission = :required_permission
      AND m.status = 'ACTIVE'
      AND r.status = 'ACTIVE'
      AND a.status = 'ACTIVE'
      AND (a.not_before IS NULL OR a.not_before <= :now)
      AND (a.expires_at IS NULL OR :now < a.expires_at)
      AND (
          (a.scope_type = 'TENANT' AND a.scope_id = a.tenant_id)
          OR
          (a.scope_type = 'PROJECT' AND a.scope_id = d.project_id)
      )
);
```

Parameters must be bound, never concatenated into SQL strings. `required_permission` is determined by the server endpoint or business logic; clients must never pick an easier permission to bypass checks.

This query only illustrates the RBAC portion under the stated assumptions. In implementation, combine it with tenant status, access conditions, deny policies, and relevant business rules. Write operations must also bind the tenant directly inside the write statement and handle concurrent modifications appropriately.

## 7. Backend must propagate tenant context end-to-end

An execution path can be illustrated in Java-style pseudocode:

```java
DocumentView readDocument(
        VerifiedPrincipal principal,
        TenantId requestedTenant,
        DocumentId documentId) {

    // principal is only constructed after valid identity/token verification.
    Tenant tenant = tenants.requireActive(requestedTenant);
    Membership membership = memberships.requireActive(
            tenant.id(), principal.id());

    Document document = documents.findByTenantAndId(tenant.id(), documentId)
            .orElseThrow(NotFound::new);

    authorization.requireAllowed(
            principal,
            membership,
            tenant.id(),
            "document:read",
            document.resourceDescriptor());

    return document.toView();
}
```

The types and methods above are illustrative components. What matters is that `authorization` evaluates assignments in the exact tenant, on the exact resolved resource, rather than checking a role name on the principal alone.

A tenant from a URL, header, or UI selector merely indicates the tenant the client wishes to access. The backend must verify permissions within that tenant. If the application uses a tenant context provided by a bound token or session, the request must be consistent with that context per system contract; never silently switch tenants via a header.

Downstream layers must also receive the same tenant context: repositories, internal services, search indexes, object storage, exports, and audits. Never look up a document globally by ID and forget to verify its owning tenant.

AWS documentation on tenant isolation emphasizes that authentication and feature-level permissions alone do not guarantee tenant isolation; tenant context must be applied to constrain accessible resources. This explains why holding the right role still requires querying data within the right tenant. [AWS: Tenant isolation](https://docs.aws.amazon.com/whitepapers/latest/saas-architecture-fundamentals/tenant-isolation.html).

If row-level security or database-session tenant context is used, manage setting and clearing context across connection pools. If separate schemas or databases are used, data routing must also rely on the tenant verified for access.

## 8. Tokens and caches must not drop scope

A claim like the following is too ambiguous if the application serves multiple tenants:

```json
{
  "sub": "principal-93",
  "roles": ["ADMIN"]
}
```

A claim may carry meaning under a specific token contract, yet the application must never assume `ADMIN` applies to every tenant. You must know the accepted issuer, audience, the tenant or context to which the role applies, and how roles map to internal permissions.

An illustrative tenant-bound payload might look like:

```json
{
  "sub": "principal-93",
  "aud": "project-api",
  "app_tenant": "minh-an",
  "role_refs": ["role-reader-17"],
  "authorization_version": 12
}
```

`app_tenant`, `role_refs`, and `authorization_version` are custom example claims, not universal standards. Decoding the payload does not prove claims are trustworthy; the token must be verified per API configuration before use. Versions only help detect stale permissions if the backend actually compares them against current state or a reliable invalidation mechanism.

It is not mandatory to embed all roles for every tenant inside one token. Tokens can be issued for the active tenant or carry only a principal identifier for backend permission lookup. The choice should fit token size, performance, revocation latency, and trust boundaries.

An authorization decision cache key consisting only of `principalId + action` could reuse Minh An's result when calling Bac Hai. Keys must reflect the target tenant, principal, action, resource or scope, and policy versions affecting the result. Time-based, state-based, or contextual conditions must also be accounted for; long TTLs must not extend access past assignment expiration.

When switching tenants, the frontend must refresh permission state and displayed data. The backend must still validate independently. Hiding a Delete button in the frontend does not stop direct calls to the Delete API.

## 9. Role-assignment authority must also be scoped

Permission to read documents and permission to assign roles are two distinct privileges. A `Tenant Administrator` should only administer objects and assignments within their own tenant under platform policy.

A role-assignment path must verify at minimum:

1. Whether the actor has authority to manage assignments in the target tenant.
2. Whether the requested role belongs to that tenant or an approved catalog for that tenant.
3. Whether the recipient principal is eligible to participate in the tenant under the chosen model.
4. Whether the scope exists, belongs to the right tenant, and falls within the scope managed by the actor.
5. Whether the role is within the delegable set or requires additional approval.

Do not assume anyone holding `roles:assign` can assign every role. Control the **assignable role set**, especially roles governing security administration, credential management, data export, or further delegation.

A common rule prevents administrators from granting privileges exceeding the scope or delegation tier they are allowed to distribute. However, the concrete rule may be a role allowlist, explicit delegation relationships, or an approval workflow rather than merely comparing role names or arbitrary hierarchy numbers.

Permission to edit role definitions is just as sensitive as permission to assign roles. If someone can add `tenant:admin` to a role they already hold, they can escalate their own privileges without creating a new assignment. Therefore, protect role editing, permission mapping, and membership management of privileged groups alike.

Distinguish customer administration accounts from platform administration. System-wide support operations, when needed, should use a dedicated privileged path with an explicit target tenant, reason, time limit, and audit trail; never introduce a blanket `if admin then skip tenant checks` across all admin types.

## 10. Groups, workload identities, and permission lifecycles

**Group-based assignment.** Assigning roles to groups reduces direct assignment overhead, yet authority to alter group membership becomes a privilege-granting path. Groups must carry tenant context or explicit trusted mappings. Never treat an `Admins` group name from every SSO provider as the same privileged group.

**SSO mappings.** External group or role claims may only be mapped through configurations managed by authorized parties. If tenants are allowed to configure mappings, impact must stay confined to that tenant; never let tenant A edit a mapping that grants permissions in B.

**Workload identities.** Service accounts, service principals, or workload identities also require tenant-scoped assignments. A background app serving multiple customers must not gain access to every tenant simply because it is an internal service. Specific tenant grants or an explicitly designed platform privilege model is required.

**Revocation.** When a membership is suspended, a user leaves an organization, an assignment expires, or a role is disabled, effective permissions must update according to defined policy. Account for caches, sessions, old tokens, queued jobs, and group-derived roles; deleting a direct assignment may not revoke access if an equivalent assignment remains from another source.

**Role changes.** Modifying a role used by thousands of members can grant permissions in bulk. Preview impacts, distinguish privilege additions from reductions, version changes, log the modifier, and support controlled rollback. When a shared role catalog is updated, define whether tenants receive changes immediately or via version upgrades.

**Background tasks.** Jobs must carry the target tenant and authorization basis established from a valid request. If business rules require permissions to remain valid at execution time, workers must re-check membership and assignments when running rather than relying solely on enqueue-time checks.

## 11. Auditing and scenarios to verify

Role administration events should capture target tenant, actor, recipient principal, role ID, scope, before/after state, timestamp, reason, and request ID. Authorization decision events should record action, resource, outcome, and the supporting assignment or policy.

Never log raw tokens, passwords, or secret keys. Log access permissions also require appropriate scope, as membership lists and role assignments can be sensitive customer data.

| Scenario | Expected outcome |
|---|---|
| Lan is admin at Minh An, reader at Bac Hai, and attempts to delete Bac Hai data | Denied if reader lacks delete permission |
| Lan holds the right role, but Minh An membership is suspended | Denied per membership policy |
| Minh An assignment references a Bac Hai custom role | Blocked as invalid data or denied at evaluation |
| Both tenants have a role named `Auditor` | Resolved by ID and tenant, never confused by name |
| Read permission on project 10 and write permission on project 20 | Never combined into write permission on project 10 |
| Client alters tenant ID in URL or header | Evaluate target tenant and deny if unauthorized |
| Documents share colliding IDs across two tenants | Retrieve only the document belonging to the verified tenant |
| Cache holds an allow decision from the previous tenant | Never reused for the new tenant |
| Admin of A assigns a role to a principal in B | Denied without separate authority in B |
| Role holder edits that role to add special privileges | Blocked or subjected to appropriate approval workflow |
| Direct assignment revoked while role remains via a group | Remaining permission accurately recognized; do not falsely report full revocation |
| Assignment expires while a job is queued | Apply defined execution-time re-check policy |

Beyond list endpoints, verify detail retrieval, updates, search, exports, file downloads, and role-management APIs. A single execution path missing tenant scope can break role boundaries.

## 12. Key takeaways

A role name alone cannot determine permissions in a multi-tenant system. You need the principal, tenant, role definition, resource scope, status, and conditions of the assignment.

Role templates can be shared, yet effective permissions must stay bound to their corresponding tenant and resources. Enforcing that binding in data models, backend checks, tokens, caches, groups, and background jobs lets a single identity work across multiple organizations without one organization's privileges spilling into another.
