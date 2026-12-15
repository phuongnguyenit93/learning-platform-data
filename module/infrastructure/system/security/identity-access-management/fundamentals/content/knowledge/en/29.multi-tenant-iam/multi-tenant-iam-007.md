# Tenant-scoped policy

## 1. Policies must also answer "in which tenant?"

In a multi-tenant system, knowing who the caller is and what role they hold is still insufficient to make an access decision. The system must also know in which tenant that permission applies, on which resources, and under what conditions.

Suppose a project management application serves two customers:

- Tenant `alpha` owns project `project-101`.
- Tenant `beta` owns project `project-202`.
- An is an administrator in `alpha`, but only a viewer in `beta`.

If the application checks only `role == "admin"`, An's administrative authority in `alpha` can be mistaken for system-wide administrative power. Even after authenticating An properly, the authorization decision remains wrong because tenant scope was ignored.

A **tenant-scoped policy** is a policy in which granting and evaluating permissions are bound to an explicit tenant. The complete authorization question is:

> May this principal perform this action on this resource, within this tenant, under the current context?

Tenant-scoped policies protect boundaries between customers on the same platform. They must be enforced wherever access actually occurs, not merely expressed via UI filters.

## 2. Anatomy of an authorization decision

A decision can be represented by the tuple:

```text
authorize(subject, action, resource, tenant, context)
```

| Component | Meaning | Example |
| --- | --- | --- |
| `subject` | Authenticated user or workload | An or a report-export service |
| `action` | Requested operation | `project.read`, `project.update` |
| `resource` | Target resource and its trusted attributes | Project `project-101` belonging to `alpha` |
| `tenant` | Scope being evaluated | `alpha` |
| `context` | Decision-relevant conditions | Session, time, grant state |

For an API serving only tenant-internal resources, the allow condition can be summarized as:

```text
ALLOW when all hold:
    principal is validly authenticated
    target tenant is resolved and valid
    principal has an active access relationship in target tenant
    resource belongs to target tenant
    tenant policy permits the action
    no applicable deny condition applies

Otherwise: DENY
```

An "access relationship" may be a user membership, a workload binding, or an explicitly defined delegation. Do not assume every principal is an employee inside one tenant.

This model applies to intra-tenant access. Cross-tenant resource sharing or platform administration requires dedicated policy flows rather than silently dropping a condition from this model.

## 3. Where is the tenant determined from?

The tenant typically appears in paths, subdomains, headers, sessions, or tokens. What matters is distinguishing the **requested tenant** from the **tenant the principal is authorized to access**.

Example:

```http
GET /tenants/alpha/projects/project-101
Authorization: Bearer <access-token>
```

The path indicates the caller wants to work inside `alpha`. It does not prove the caller is a member of `alpha`.

| Source | What it can tell you | What must NOT be assumed |
| --- | --- | --- |
| Path, query, header sent by client | Tenant chosen by the caller | That the caller has permissions in that tenant |
| Subdomain routed and mapped by the system | Tenant corresponding to the application address | That everyone visiting the address is a member |
| Attribute inside a validated token | Information confirmed by a trusted issuer | That the attribute means the same across every issuer or app |
| Membership/binding from trusted permission store | Current relationship between principal and tenant | That the relationship permits every action in the tenant |
| `tenant_id` of resource in data store | Which tenant owns the resource | That knowing the resource ID grants access |

If the tenant appears in multiple places, the application needs a consistent rule. For instance, an endpoint requiring a token bound to a specific tenant must verify that the path tenant matches the token's tenant. Never arbitrarily pick one source when sources conflict.

Another system might allow one session to select among multiple tenants where the user holds memberships. In that case, switching tenants must establish a valid context for the new tenant and re-evaluate permissions rather than carrying over the old tenant's roles verbatim.

For APIs, use token types designed for API access and validate them according to the system's authentication model. Do not treat a login ID token as default proof of API authorization.

## 4. Binding identities and roles to tenants

### 4.1. Global identity and local permissions are separate concerns

A person may hold one platform-wide identity yet have multiple memberships with different roles:

```text
subject = (trusted-issuer, subject-id)

membership:
    (subject, alpha) -> project-admin
    (subject, beta)  -> project-viewer
```

In federated identity systems, subject identifiers must be interpreted alongside their trusted issuing source. Never merge users from different sources merely because their `subject-id` strings or emails match.

Email can serve as a contact attribute or support an invitation flow, but it should not automatically become a unique key for inferring cross-tenant privileges. Identity linking requires a controlled process.

### 4.2. Role assignments must carry scope

A role assignment lacking a tenant easily leads to unintended global privileges:

```text
Insufficiently scoped:
    subject = an
    role = project-admin

Properly scoped:
    subject = an
    tenant = alpha
    role = project-admin
    status = active
```

Identical role names across two tenants do not necessarily hold identical permission sets. If tenants may customize roles, role identifiers must include a tenant namespace or use unique identifiers explicitly bound to the tenant.

In RBAC, the system evaluates roles assigned to the principal **in the tenant under evaluation**. In ABAC, conditions must rely on trusted tenant attributes and relationships. Both approaches require verifying that the resource belongs to the right scope.

### 4.3. Tenant administrators are not platform administrators

Authority to add members, edit roles, or change configurations in `alpha` does not implicitly permit doing the same in `beta` or altering platform-wide policies.

If tenant administrators can create custom roles, restrict which permissions they may include in those roles. Prevent them from assigning platform admin rights, transferring resource ownership across tenants, or altering boundary-enforcement metadata through routine business updates.

## 5. Tenant-scoped policy example

The example below illustrates the policy concept. This is an illustrative structure, not the syntax of a specific policy engine.

```yaml
policyId: alpha-project-update
policyTenant: alpha
defaultDecision: DENY
allowWhenAll:
  - subject.authenticated == true
  - request.tenant == policyTenant
  - binding.subject == subject.id
  - binding.tenant == policyTenant
  - binding.status == active
  - binding.role == project-admin
  - resource.tenant == policyTenant
  - request.action == project.update
  - resource.state != archived
```

To enforce this concept safely, input data must have trustworthy provenance:

- `subject.authenticated` is supplied by the authentication layer after verifying login proof.
- `binding` is retrieved from a verified permission store or authority source, never from client-asserted roles.
- `resource.tenant` and `resource.state` come from server-side data.
- `request.tenant` is the tenant after context establishment and access-relationship checks.
- `request.action` is determined by the endpoint and business operation, preventing clients from turning an update into a read.

Missing required attributes, unresolved tenants, or absent valid bindings must result in denial. For example, a resource missing `tenant_id` must never be treated as a "shared-by-everyone" resource.

Platform-wide policies may provide mandatory baseline constraints. Tenant policies may customize behavior only within granted bounds. Clearly define how policies combine—especially when both allow and deny conditions exist—rather than relying on arbitrary record ordering.

## 6. Enforcement flow in an API

For a project update request, the processing flow can be:

```text
Request
   |
   v
Validate credentials -> trusted subject
   |
   v
Establish target tenant + verify membership/binding
   |
   v
Load resource by tenant + resource ID
   |
   v
Evaluate action + roles + attributes + conditions
   |
   v
Execute mutation within the same verified scope
   |
   v
Record decision and outcome in audit log
```

Pseudocode:

```text
updateProject(request):
    subject = authentication.requireValidApiPrincipal(request)
    tenant = tenantResolver.resolveCanonicalTenant(request.path.tenant)

    binding = bindings.requireActive(subject.id, tenant.id)

    project = projects.findByTenantAndId(
        tenant.id,
        request.path.projectId
    )
    require project exists

    decision = policy.evaluate(
        subject = subject,
        binding = binding,
        tenant = tenant,
        action = "project.update",
        resource = project,
        context = trustedRequestContext(request)
    )
    require decision == ALLOW

    changes = parseAllowedProjectChanges(request.body)
    projects.updateWithinTenant(tenant.id, project.id, changes)
    audit.recordDecisionAndOutcome(subject, tenant, project, decision)
```

This pseudocode illustrates check ordering; it omits full transaction handling, error handling, or denial logging mechanisms.

Several details determine the quality of the design:

- Resource loading is already bound to the tenant. Never arbitrarily load another tenant's resource and return data before checking.
- Update payloads contain only permitted fields. Clients must not alter `tenant_id`, owner, or sensitive permission fields via mass assignment.
- The write command continues carrying tenant and ID conditions; never evaluate with scope and then run an unscoped write solely on unvalidated input.
- If state or permissions can change concurrently, transaction design and version checks must protect business invariants at write time.
- Error responses must align with resource-existence non-disclosure policy. Never return sensitive details about another tenant's resource just to explain a denial.

The policy-enforcement component at an API or service is commonly termed the policy enforcement point. The decision-making component may reside inside the same application or a dedicated policy service. Regardless of placement, responsibility for protecting resources must never stop at hiding an action button in the UI.

## 7. Pushing the tenant boundary down to data

Application-layer policies and data-isolation mechanisms must reinforce each other. A single query that forgets the tenant can cause a leak even when most other endpoints check properly.

Example scoped query:

```sql
SELECT id, name, state
FROM projects
WHERE tenant_id = :authorized_tenant
  AND id = :project_id;
```

Here `authorized_tenant` comes from the server-verified context, not simply copied from a client header.

For write operations:

```sql
UPDATE projects
SET name = :new_name
WHERE tenant_id = :authorized_tenant
  AND id = :project_id
  AND version = :expected_version;
```

The application must inspect the update result and handle the case where no matching row exists. The `expected_version` parameter illustrates one concurrency-detection mechanism; exact details depend on the system.

When creating new resources, the server assigns the tenant from the authorized context. Referenced entities—parent projects, groups, members, or folders—must also be verified to belong to the same scope or hold an authorized sharing relationship.

Unique keys and data relationships may need to include the tenant. For instance, if project codes are unique only within each tenant, the business key is `(tenant_id, project_code)`. Relationships between two tables must also prevent a record in tenant A from unauthorized references to records in tenant B.

If database-level controls are used, set context properly per connection use and avoid leaving stale tenant context behind when connections are pooled. Exact mechanisms must fit the chosen technology; they do not replace IAM action authorization.

The same boundary applies to search, files, reports, data exports, and downloads. An endpoint that reads projects properly scoped yet generates a download link to another tenant's file still violates the tenant boundary.

## 8. Caches, batches, and background jobs

### 8.1. Decision caches must include the tenant

A cache key of `(subject, action, resourceId)` may be insufficient if roles, resource IDs, or policies have per-tenant meaning.

An illustrative key may include:

```text
subject-identity
+ tenant-id
+ action
+ resource-identity
+ relevant-policy-version
+ relevant-authorization-version
+ contextual conditions affecting the decision
```

Not every system uses all of these exact fields, yet every factor capable of changing a decision must be handled via keys, TTLs, or appropriate invalidation. Never reuse an `ALLOW` result from `alpha` for `beta`.

Data caches also need tenant scope. Isolating authorization decisions serves no purpose if a response later pulls the wrong customer's data from a shared cache.

### 8.2. Batches must verify every item

For a request updating multiple projects, do not check only the first project's tenant. Query all IDs within the authenticated tenant and confirm all target items are accounted for before writing.

If an API permits only one tenant per request, inputs containing items from another tenant must follow the defined error contract. Never switch tenants mid-batch.

### 8.3. Background tasks must carry controlled context

A report export job needs to know which tenant, which resources, who requested it, and which workload identity executes it. Never pull the tenant from a global variable or from the most recent request a worker happened to process.

Messages placed onto queues may carry tenant and principal identifiers, yet consumers must still verify the message source and evaluate permissions per design. A `tenant_id` field inside a message does not prove authorization on its own.

Specify whether tasks are authorized at submission time, execution time, or both. For tasks running after membership revocation, the system must have defined handling; never assume stale permissions last indefinitely.

When a workload is capable of accessing multiple tenants, every operation still requires explicit scope. Broad workload privileges are no excuse to trust arbitrary tenant or resource IDs sent by clients.

## 9. Cross-tenant sharing and platform administration

Some products need tenant A to share a resource with a partner in tenant B. This is an intentional requirement, not an annoyance in tenant-matching conditions to skip for convenience.

Sharing policies must clearly describe:

- Which tenant owns the resource.
- Which principal or tenant receives access.
- Which actions are permitted and which conditions apply.
- Whether permissions can be further delegated.
- When permissions expire or are revoked.
- How logs capture the owner, consumer, and actual action.

A resource shared for reading does not become a resource owned by the recipient tenant. Updates, downloads, or further sharing must still be evaluated separately.

Likewise, platform support staff may require tenant access per a support request. This access should have a dedicated provisioning path, explicit scope, appropriate expiration, and traceable logging. Never use a blanket condition like `isAdmin == true` to skip all tenant checks across normal APIs.

Managing platform configuration and accessing customer business data are also two distinct scopes. A role authorized to operate infrastructure must not automatically be interpreted as having permission to read all business data.

## 10. Lifecycles of policies, memberships, and sessions

Tenant-scoped policies matter beyond initial authorization grants. All of the following events can change decisions:

- A user is removed from a tenant or changes roles.
- A workload no longer needs access to a tenant.
- A custom role changes its permission set.
- A tenant is suspended.
- A resource transitions state, is shared, or has sharing revoked.
- Platform baseline policies change.

The system must synchronize changes to evaluation points, handle caches, and govern surviving sessions/tokens. If permissions are embedded into tokens, understand that those claims may persist until token expiration or until handled via system revocation/re-validation mechanisms.

Never promise that deleting a membership revokes every permission immediately if the real architecture cannot enforce it. Revocation latency requirements must be translated into concrete design and verified.

Transferring a resource's owning tenant is also not a routine field update. It can affect permissions, foreign references, derived data, caches, and logs. If the product supports tenant transfer, implement a dedicated workflow rather than letting clients update `tenant_id` directly.

## 11. Logging and boundary verification

An authorization event should answer: who, in which tenant, did what, on which resource, under which policy, and with what outcome.

Illustrative event example:

```json
{
  "subjectId": "principal-1042",
  "tenantId": "alpha",
  "action": "project.update",
  "resourceId": "project-101",
  "policyId": "alpha-project-update",
  "decision": "DENY",
  "reasonCode": "MEMBERSHIP_INACTIVE",
  "correlationId": "request-901"
}
```

In production, timestamps, policy versions, workload identities, or operation outcomes may also be needed. Never log tokens, passwords, or secrets. Log reading also needs scope; another tenant's logs may contain sensitive details.

The scenarios below help verify the design:

| Scenario | Expected outcome |
| --- | --- |
| An is admin of `alpha` and updates a project in `alpha` meeting all conditions | Allow |
| An is only viewer of `beta` and requests updating a project in `beta` | Deny |
| An keeps token but changes path from `alpha` to an unauthorized tenant | Deny |
| Path specifies `alpha` while resource ID belongs to `beta` | Do not return or modify `beta`'s data |
| Body submits another tenant's `tenant_id` when creating a project | Prevent client from shifting granted scope |
| Membership revoked while session or cache remains | Revoked per requirements and designed mechanism |
| Batch includes IDs across multiple tenants on a single-tenant API | Handled per error rules without crossing boundaries |
| Background job runs after requester's permissions changed | Evaluated per defined job-lifecycle policy |
| Cache holds allow result for `alpha`, followed by same action in `beta` | Evaluated for `beta`; never reuse `alpha`'s permission |
| Tenant admin edits role to add platform permissions | Deny privileges exceeding delegated scope |

Verification must cover APIs, services, data queries, file downloads, caches, and asynchronous tasks alike. One correct check at the start of a request does not guarantee every downstream access path preserves the boundary.

Tenant-scoped policies succeed when the same boundary is maintained end-to-end: identity is authenticated, tenant relationship is verified, permissions are evaluated in that tenant, and every actual operation stays confined to the authorized scope.
