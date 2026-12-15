# Limitations of Groups When Used as Tenant Boundaries

## Objective and Context

A simple way to start with multi-tenant SaaS is to create a group tree in Keycloak:

```text
/tenants/acme/admins
/tenants/acme/viewers
/tenants/globex/admins
/tenants/globex/viewers
```

This structure helps manage members and assign roles. However, group names do not automatically create data boundaries, issuers, sessions, clients, or independent configurations per tenant. If the application checks only a generic role or looks at whether a user belongs to some group, data can still be accessed cross-tenant.

After this lesson, learners will be able to:

- Distinguish the purpose of groups from tenant isolation requirements.
- Identify role-inheritance bugs, loss of tenant context, and overly simplistic group-path parsing.
- Use groups as authorization inputs under an explicit contract.
- Protect APIs, queries, caches, and background tasks per tenant.
- Decide when a group model suffices and when Organizations or separate realms are needed.

Examples apply to security and applications generally, independent of language or framework.

## 1. Groups Manage Sets of Users and Assigned Roles

In Keycloak, realm groups collect users with shared attributes and role mappings. Groups can have subgroups; users can belong to multiple groups and receive roles/attributes via inheritance. See [Groups in the Keycloak Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/#_groups).

That is useful for responsibilities such as accounting teams, operations teams, or report viewers. However, a business tenant has many other dimensions:

| Dimension to Manage | Does a Group Solve It Completely by Itself? |
|---|---|
| Member lists | Can represent membership by design |
| Assigning some roles/attributes | Supported, with inheritance that requires governance |
| Permissions on individual invoices or files | Not automatically enforced in the application database |
| Separate issuer and key sources | No, realm groups remain within the same realm |
| Per-tenant client/flow/session policies | Not automatically created by groups alone |
| Cache, queue, and object storage isolation | No |
| Administration scoped strictly to the tenant | Requires separate administrative permissions and verification |
| Tenant lifecycle, member invitations, IdP links | Requires additional models/workflows or appropriate features |

It is possible to build a secure system using groups to represent tenant membership. However, security comes from the controls designed around group data, not from having a tree named `/tenants`.

## 2. Tenant Boundaries Must Exist on the Data Access Path

A tenant is typically an organizational scope within which data and permissions must be isolated. For any request, the system must determine:

```text
Which principal is calling?
In which tenant does it want to act?
Does the principal have permission in that tenant?
Which tenant does the resource actually belong to?
Is the action being performed granted in that tenant?
```

Example:

```http
GET /tenants/globex/invoices/INV-204
Authorization: Bearer <access-token>
```

`globex` in the route is the tenant the caller requests to access. It is not yet an authorized tenant. `INV-204` must also be matched against the record's actual tenant.

Even when a token carries a validly issued Acme group, the API must still block requests to Globex data if the user lacks corresponding permissions.

Protection path:

```mermaid
flowchart LR
    T[Access token] --> V[Verify issuer, audience, expiration, and profile]
    R[Route or tenant selector] --> Q[Requested tenant]
    V --> A[Check membership and permissions in tenant]
    Q --> A
    A --> D[Query scoped to authorized tenant]
    D --> O[Verify resource and action]
    O --> C[Return data or apply change]
```

Groups can participate in the membership and permission verification step. They do not automatically inject tenant conditions into every downstream query.

## 3. A Dangerous Bug: Flattening Roles and Forgetting the Role's Tenant

Suppose Minh belongs to:

```text
/tenants/acme/admins
/tenants/globex/viewers
```

Two groups are assigned roles:

```text
acme/admins    → tenant-admin
globex/viewers → tenant-viewer
```

An illustrative payload might contain:

```json
{
  "sub": "user-minh",
  "groups": [
    "/tenants/acme/admins",
    "/tenants/globex/viewers"
  ],
  "realm_access": {
    "roles": ["tenant-admin", "tenant-viewer"]
  }
}
```

This is an example of an expected mapper/role configuration, not a mandatory claim set for every Keycloak token.

Flawed logic:

```text
isMemberOfRequestedTenant(principal, "globex")
AND hasRole(principal, "tenant-admin")
→ Allow administering Globex
```

Minh has Globex membership, but only as a viewer. The admin role came from Acme. Both conditions are true yet combined out of context, leaking Acme administrative privileges into Globex.

What needs to be expressed is:

```text
hasPermissionInTenant(principal, "globex", "tenant:admin")
```

A conceptual permission model must preserve the tenant–permission pair:

```text
acme   → admin
globex → viewer
```

This can be a relationship in an application authorization store or context-preserving token data designed intentionally. Never infer that pair from two independent sets of "tenants" and "roles".

Splitting roles by tenant name can solve some small cases, but as tenants and permissions grow, role count and configuration grow alongside them. Evaluate governance cost instead of concatenating tenant names onto roles indefinitely.

## 4. Group Tree Inheritance Can Expand Scope Unexpectedly

A group tree is not merely UI organization. Assigning a role to a parent group can cause that role to be inherited down multiple branches.

Example:

```text
/tenants                  role: tenant-admin
  /acme
    /viewers
  /globex
    /viewers
```

With roles assigned as above, someone in a viewer group can inherit broad privileges from the parent group. A trailing path label of `viewers` does not strip inherited roles.

Another mistake is a policy protecting Acme resources that selects the `/tenants` group and extends to children. Then the entire Globex branch can satisfy the membership condition.

Authorization Services' group-based policy has an `Extend to Children` option and a `Groups Claim` source; the selected scope must be understood accurately. See [Group-based policy](https://www.keycloak.org/docs/latest/authorization_services/index.html#_policy_group).

Changes that must be treated as permission changes:

- Adding a role to a parent group.
- Moving a group under a different parent.
- Adding a subgroup under a policy with extended scope.
- Changing group or role mappers.
- Changing default groups for new accounts.
- Changing mappings from external groups via identity broker/federation.

Do not treat these operations as purely organizational restructuring with no security impact.

## 5. Group Paths Are Governed Data, Not Naturally Stable Tenant IDs

An application might extract the tenant by reading the second segment of `/tenants/acme/admins`. That creates tight coupling between display names/tree paths and the API's permission contract.

Error-inducing scenarios:

| Change or Data | Potential Consequence |
|---|---|
| Renaming acme | Application fails to find membership or maps the wrong tenant |
| Moving a group | Path changes even though members remain the same people |
| Identical group names in multiple branches | Reading only short names loses scope |
| Overly broad prefix check | `/tenants/acme2` may be misinterpreted as Acme |
| Name containing delimiter characters | Naive path splitting misparses structure |
| Mapper not emitting full path | API receives less context than designed |

If using groups to represent tenants, maintain a governed mapping catalog between specific groups and tenant IDs. When group IDs are needed, design how to obtain those IDs from a trusted source; do not assume group IDs are emitted in tokens by default.

Full group paths help disambiguate identically named groups, yet remain a representation requiring governance when changing the tree. Do not edit strings on the frontend to fabricate a new tenant membership.

In particular, having a signature protect the integrity of a path string does not fix an API misinterpreting the semantics of that path.

## 6. Membership in Tokens Has Scope and Freshness Limits

A token is not a live, instantaneous mirror of all group configurations. Mappers, client scopes, role scopes, and token types dictate what data is present.

Do not infer:

```text
No groups visible → user definitely belongs to no tenant.
Has Acme group → has all permissions in Acme.
Has tenant-admin → is admin of every joined tenant.
Just removed group → all old tokens are immediately invalid.
```

An explicit contract is needed:

- Does the API read memberships from the access token or query a live source?
- Which claim, data type, and mapper produces it?
- What is the maximum acceptable staleness after membership changes?
- How are missing claims or membership-source errors handled?
- Which API is the token for, and does it represent a user or a service account?

Do not use self-declared headers like `X-Groups` or `X-Tenant-Id` as proof of granted authorization. Those fields can express an access request, but must be validated against authenticated context.

When removing membership, account for still-valid tokens, BFF sessions, permission caches, groups re-synced from IdPs, and queued jobs. If a sync source automatically re-adds the person, clicking Leave Group in the UI may not accomplish offboarding.

## 7. Group Administration Must Be Restricted Like a Privileged Admin Role

If groups determine tenant permissions, someone able to add members or edit a group's roles can grant permissions to themselves or others.

An Acme administrator should not automatically be able to:

- Add themselves to a Globex group.
- Assign broad realm roles to groups they manage.
- Move the Acme group under a privileged parent group.
- View or edit accounts outside their assigned scope.
- Modify mappers/IdP mappings to escalate privileges realm-wide.

Keycloak provides administrative permission mechanisms, though scope and semantics vary by version. Creating a group named Acme does not automatically create an admin account scoped solely to Acme.

Test through both the real UI and the Admin API with the delegated account. A realm-wide privileged account is not the right account to prove customer administrative boundaries.

For multi-tenant users, being allowed to manage Acme memberships does not mean the Acme administrator should view that person's entire profile or Globex memberships. Administrative data scope must also be defined separately.

## 8. Isolation Must Continue Across Databases, Caches, Files, and Queues

### 8.1. Data Queries Require the Authorized Tenant

Pseudocode:

```text
principal = verifyExpectedAccessToken(request.authorization)
requestedTenant = resolveRequestedTenant(request.route)

access = authorizeInTenant(principal, requestedTenant, "invoice:read")
require(access.permitted)

invoice = repository.findInvoice(
    tenantId = access.authorizedTenantId,
    invoiceId = validateInvoiceId(request.route.invoiceId)
)

return mapAllowedFields(invoice)
```

`authorizeInTenant` is conceptual application logic. It can use groups as one source of facts, but must return an outcome bound to the exact tenant and action.

Parameterized query example:

```sql
SELECT id, number, total_amount
FROM invoices
WHERE tenant_id = :authorized_tenant_id
  AND id = :invoice_id;
```

`authorized_tenant_id` comes from the authorization check result, not verbatim from the request body. SQL parameterization handles values safely; by itself it does not prove the tenant was authorized.

If using row-level security or separate schemas/databases, configure and test accordingly, including connection reuse. Never let a previous request's tenant context linger on a connection serving a subsequent request.

### 8.2. Caches Must Preserve Tenant and Permission Context

A cache key such as:

```text
invoice:INV-204
```

may be insufficient if IDs are unique only per tenant or values depend on the tenant. A clearer conceptual pattern is:

```text
tenant:{authorizedTenantId}:invoice:{invoiceId}:view:{permissionVersion}
```

If data varies per user, include the appropriate subject/permission scope. Even when keys separate tenants, verify permissions before returning cached data.

OWASP emphasizes that tenant context must be enforced across data, caches, and shared components. See [Multi-Tenant Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Multi_Tenant_Security_Cheat_Sheet.html).

### 8.3. Files and Background Tasks Also Need Tenant Constraints

Object paths with tenant prefixes help organize data, but are not authorization by themselves. File download APIs, signed URLs, object store permissions, and export workflows must be restricted accordingly.

Workers do not naturally possess a browser's group tree. Jobs need a server-created or server-verified tenant and processing scope tied to an authorized request. Do not let callers push an arbitrary tenant ID onto a queue for a privileged worker to trust blindly.

Similarly, search and list-export APIs are not protected just because the detail API checks groups. Every data-returning path requires the same tenant discipline.

## 9. Organization Groups Add Structure, Yet Still Require Data Controls

Organizations provides clearer organization and membership modeling for certain B2B scenarios. Since Keycloak 26.6, organization groups have their own per-organization group tree; two organizations can share the same group path without being the same group. See [Keycloak 26.6 release](https://www.keycloak.org/2026/04/keycloak-2660-released).

This reduces reliance on a single shared realm group tree for all customers. However, organization groups do not automatically add tenant filters to APIs or create separate issuers.

From milestone 26.7, assigning realm/client roles to organization groups was expanded; mappers can emit role info within organization context. Check the actual token structure before interpreting permissions, per [Keycloak 26.7 release](https://www.keycloak.org/2026/07/keycloak-2670-released).

Do not flatten all roles across organizations and fall back into the "admin in one place is admin everywhere" bug. Context must be preserved all the way to the enforcement point.

Organization groups also have their own integration limitations; current version documentation does not treat them as a direct drop-in replacement for realm groups in Authorization Services group policies. Therefore, choosing Organizations must be verified against the features the application actually uses.

## 10. Choose a Model Based on Required Isolation Level

| Model | May Fit When | Remaining Responsibilities |
|---|---|---|
| One realm, groups as membership facts | Simple model, shared identity policies, full tenant enforcement in application | Per-tenant permissions, group governance, mapping, data, and caches |
| One realm, using Organizations | Need organization model, B2B onboarding, and IdP/membership per version capabilities | Business authorization and data isolation still remain in the application |
| Dedicated realm per tenant | Need stronger separation of issuers, users, clients, and identity configurations | Operating multiple realms and configuring APIs to accept exact issuers |
| Dedicated deployment/infrastructure per tenant | Require stronger resource isolation or blast-radius containment | Operational cost, policy sync, and application integration |

Separate realms also do not automatically isolate the SaaS database if APIs still query the wrong scope. Conversely, multiple tenants sharing a realm can be protected if all appropriate application controls are in place and isolation requirements allow that model.

If accepting tokens from multiple realms, the API needs an allowlist of permitted issuers and issuer–tenant mapping rules. Do not trust an arbitrary issuer just because it appears in a token and dynamically fetch keys from its URL.

The goal is selecting a boundary that meets specific requirements, rather than adding more groups to simulate properties groups do not provide.

## 11. Signs It Is Time to Revisit a Group Model

Common signs:

- Group/role counts grow with every combination of tenant, project, and action.
- APIs must parse multiple custom group-naming conventions.
- Multi-tenant users start having permissions merged erroneously.
- Changing the group tree breaks client permissions or opens unintended access.
- Tenant administrators need increasingly broad operations within the realm.
- Login policies, IdPs, or account lifecycles diverge markedly between customers.
- Isolation bugs are caught only in exports, caches, or workers after the UI already had group checks.

When transitioning models, maintain mappings between identities, tenants, and permissions; do not create new groups and overlap assignments indefinitely without defining which branch is authoritative.

A transition plan can start by inventorying current groups, inherited roles, mappers, claim-consuming APIs, and membership sync sources. Then define the new tenant contract and run allow/deny verification cases before retiring the legacy mechanism.

## 12. Tenant Boundary Verification Matrix

This table defines verification criteria, not test execution results from a specific deployment.

| Scenario | Expected Outcome |
|---|---|
| Acme admin, Globex viewer requests Globex admin action | Denied; Acme admin role cannot escalate privileges |
| Acme member tampers with tenant ID in route | Cannot access other tenant's data |
| Role added to parent group | Inheritance scope is detected and reviewed |
| Policy enables Extend to Children on a broad group | Does not grant access to unintended tenant branches |
| Group renamed or moved | Mapping updated under control, no misparsed tenant |
| Token lacks group claim per current mapper | Does not fall back to accessing all tenants |
| Stale token after leaving group | Access revoked within defined time bound |
| Acme admin calls Admin API to edit Globex | Denied per configured administrative mechanism |
| Cache already holds data with same ID from another tenant | Does not return wrong data |
| Reused connection/job | Does not retain previous job's tenant context |
| Multi-record export or search | Returns only data within authorized scope |
| Upgrading Organization groups/role mappers | Per-tenant permission structure and semantics remain accurate |

A tenant boundary is effective when a principal can exercise only granted permissions within the exact data scope, even when altering IDs, switching clients, reusing old tokens, or going through background tasks. Groups help manage users and carry permission facts; the application must preserve tenant context and enforce that boundary on every access path.