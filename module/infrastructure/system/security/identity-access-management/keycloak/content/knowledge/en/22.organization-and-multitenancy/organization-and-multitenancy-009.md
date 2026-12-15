# Delegated Administration and Preventing Cross-Tenant Access

## 1. Tenant Administration Is Not Equivalent to Realm Administration

A B2B platform often wants customers to invite members, remove permissions, or manage roles within their own organization. If you grant that person realm-wide user administration permissions, they may acquire capabilities far beyond the needs of a single tenant.

In Keycloak, distinguish:

| Administrative Role | Expected Scope |
| --- | --- |
| Infrastructure or platform administration | Operate the Keycloak system and assigned configurations |
| Realm administration | Manage resources within the realm per granted permissions |
| Tenant administration | Perform a set of administrative operations within a specific organization |
| Administrative service account | Machine identity executing permitted administrative calls |

An application-created role named `tenant-admin` does not automatically cause Keycloak's Admin REST API to filter data by tenant. Conversely, being a member of an organization does not automatically grant someone permission to administer that organization.

The goal of delegation is for an Acme administrator to perform the right tasks in Acme without viewing, modifying, or indirectly taking over Northwind or the shared platform.

## 2. Start with a Contract of Actions and Blast Radius

Do not describe permissions with a vague phrase like "manage users". Define each operation and the affected objects.

| Operation | Can Be Delegated to a Tenant Admin? | Critical Constraint |
| --- | --- | --- |
| View members within their own organization | Typically yes | Do not list users outside scope |
| Invite users into the organization | Per policy | Restrict invitation target, initial roles, and acceptance flow |
| Remove membership from the organization | Per policy | Must understand account lifecycle impact |
| Assign tenant business roles | Per allowlist | Do not assign platform roles or another tenant's roles |
| Edit profile attributes | Only permitted fields and targets | Profiles may be shared data at the realm level |
| Reset credentials | Sensitive; do not grant by default | Can affect every organization sharing the account |
| Disable or delete realm user | Not treated as a routine tenant operation | Impact can extend beyond the current organization |
| Edit clients, mappers, keys, or realm flows | Not a default tenant permission | Can alter tokens and authentication for multiple parties |
| Change organization domain or IdP | Requires dedicated policy | Alters a login trust source |

The contract should also state prohibited operations. Constraints like "Acme only" must be verified via API behavior, not merely via menu names or admin screen labels.

## 3. Realm-Level Resources Can Be Used by Multiple Tenants

In a multi-organization-per-realm model, users and many configuration types remain realm-scoped. A single account may be associated with multiple organizations depending on the deployed membership model.

Example:

```text
User: consultant-01
Memberships:
  Acme
  Northwind
```

Removing permission to work at Acme does not necessarily mean locking that account in Keycloak. Setting `enabled=false` on the realm user or modifying the shared account's credentials can disrupt that person at Northwind.

Distinguish:

```text
Removing or restricting permissions in Acme
        differs from
Disabling, deleting, or altering credentials of the realm user
```

Do not merely check "is this user an Acme member?" and then permit all operations on the user. That condition does not prove the operation affects only Acme.

Keycloak may distinguish organization-managed users from other memberships; behavior on member removal or organization deletion can depend on user type and version. Verify the exact lifecycle behavior. Never promise that every remove-member operation only drops a link, nor assume it must always delete the account.

If a tenant-scoped behavior is needed that the platform does not express directly, design permission state at the application layer or choose an appropriate account model. Do not use realm-wide operations to simulate a tenant operation without evaluating the consequences.

## 4. Delegated Administration Models to Choose From

### One Realm per Tenant

A tenant with its own realm has a different configuration and identity boundary than multiple organizations sharing a realm. Delegating administration of a realm should be restricted to that exact realm, avoiding cross-realm administrative identities unless required.

This model carries the operational cost of managing multiple realms, clients, configurations, and integrations. It also does not automatically separate shared infrastructure resources or external services. Evaluate operational requirements alongside isolation requirements.

### Using Fine-Grained Admin Permissions in a Shared Realm

If the Keycloak version and configuration support appropriate scoping, fine-grained administration mechanisms can be used to grant permissions on supported resources and operations.

Before selecting this, verify:

- Are organizations, memberships, and related operations controlled at the needed granularity?
- Do permissions apply to users, service accounts, or both as designed?
- Do list endpoints filter data properly?
- Do by-ID endpoints block out-of-scope objects?
- Are role mappings, groups, credentials, and protected attributes controlled?

Do not assume every version or every generation of fine-grained admin permissions has identical support coverage.

### Admin Portal and Intermediary Service

Another option is building a tenant admin portal with a narrow business API. The intermediary service validates the actor, tenant, action, and data before calling the Admin REST API using a managed service account.

```mermaid
flowchart LR
    A[Tenant admin] --> P[Tenant admin portal and API]
    P --> CHECK[Verify delegation, tenant, target, and data]
    CHECK --> S[Administrative service account]
    S --> KC[Keycloak Admin REST API]
    P --> AUDIT[Audit actor and action]
```

The intermediary service becomes a privileged component. If it uses a broad token while performing weak request checks, it can be abused to exercise privileges on behalf of the caller.

Models can be combined: both restricting the service account's permissions in Keycloak and enforcing business checks at the portal. Both layers must serve a single explicit contract.

## 5. Broad Admin Roles Do Not Automatically Carry a Tenant Dimension

Administrative client roles such as `manage-users`, `manage-clients`, or the composite `realm-admin` serve realm administrative capabilities in Keycloak's model. Do not treat them as organization-scoped admin roles merely because they are assigned to someone carrying an organization claim.

A broad role can enable multiple indirect capabilities:

- Modifying another account's details or credentials.
- Changing memberships, groups, or role mappings subject to active checks.
- Modifying client configurations or token contents.
- Impacting login sources or shared resources.

Verify effective permissions, including roles acquired via composites or inheritance. "Does not have `realm-admin`" does not prove an identity cannot exert broad impact.

If using fine-grained admin policies, do not grant a broad admin role in parallel and expect the narrow policy to strip all capabilities granted by that broad role. Evaluation paths and blast radius must be verified on the live system.

A dedicated client for Acme also does not automatically scope the Admin REST API to Acme. Separating clients helps manage identity and secrets; tenant constraints must still be enforced through appropriate permissions and logic.

## 6. Application-Layer Delegation Model

Tenant administrative permissions can be modeled as business permissions such as:

```text
tenant.member.list
tenant.member.invite
tenant.member.remove
tenant.role.assign
```

These are illustrative application-designed names, not built-in Keycloak admin roles.

A delegation record must hold sufficient context:

```text
Actor: authenticated user or workload
Tenant: mapped organization ID or tenant ID
Actions: permitted business operations
Constraints: allowed roles, targets, data fields, and expiration
Status: active or revoked
```

Do not automatically pair every role with every membership. If someone is an Acme admin and a Northwind reader, holding memberships in both does not make them an admin in both.

Granting privileges onward must also have bounds. An admin allowed to assign business roles must not implicitly have rights to create platform admins, change permission sources, or modify their own delegation.

If the model includes a tenant owner or last admin, define behavior when they remove their own permissions or remove the last admin. Do not allow an ordinary endpoint to accidentally leave an organization with no accountable administrator.

## 7. Validating Admin Requests Against Server-Side Data

Business API example:

```http
POST /tenants/tenant-acme/members/<user-id>/roles HTTP/1.1
Host: admin.platform.example
Authorization: Bearer <actor-access-token>
Content-Type: application/json

{
  "roles": ["invoice-reader"]
}
```

The caller can tamper with tenant, user ID, and roles in the request. Every value must be verified.

Handling pattern:

```text
function assignTenantRoles(request):
    actor = verifyAccessToken(request)
    tenant = resolveKnownActiveTenant(request.tenantId)

    require actor has delegation for tenant.role.assign in tenant

    membership = resolveMembership(tenant, request.targetUserId)
    require membership is within the allowed target set
    require target is not a protected identity for this operation

    allowedRoles = loadAssignableRolesFor(actor, tenant)
    require every requested role is in allowedRoles
    require roles and their effective composites stay within policy

    command = buildFixedAllowedKeycloakOperation(
        tenant, membership, validatedRoles
    )

    execute with managed service identity
    verify relevant result and record audit
```

Do not accept an arbitrary Admin REST URL or arbitrary admin JSON from the caller and forward it verbatim using a service account token. The intermediary API must translate a narrow business command into an authorized operation.

Checking that the target is a tenant member is still insufficient for global operations like resetting credentials or disabling a user. Check the blast radius of the action type itself.

## 8. Roles, Groups, and Indirect Privilege Escalation Paths

An allowed-role list must check effective privileges, not merely display names.

For example, `acme-basic` could be edited into a composite containing a privileged role. If the portal only allowlists the name `acme-basic`, effective permissions may have changed without the filter noticing.

Manage:

| Object | What Must Be Controlled |
| --- | --- |
| Business roles | Assignable list and tenant scope |
| Composite roles | All effective roles contained inside |
| Groups | Organization or data domain the group belongs to per model |
| Parent or child groups | Membership and role inheritance effects |
| Role mappings | Which actor can assign which roles to which targets |
| Attributes used in mappers/policies | Who can edit them and whether self-escalation is possible |

A group name starting with `Acme-` is not a security boundary. If using a registry mapping groups or roles to tenants, look up by ID and protect that registry.

Do not let a tenant admin modify a user attribute and allow a mapper to turn that attribute into an admin role or a new tenant. A token signature cannot fix an improperly exposed authorization data source.

Test adding members to groups with privileged roles, altering composites, and acting on the admin's own account. These are escalation paths that may not appear on the primary "assign role" screen.

## 9. Protecting Special Identities and Configurations

Identify targets outside ordinary tenant administration scope:

- Platform or operations administrator accounts.
- Service accounts and credentials for privileged integrations.
- Shared accounts or accounts with cross-tenant impact.
- Clients, mappers, flows, keys, and realm configurations.
- IdPs or domains shared across multiple organizations.

Do not rely solely on special usernames to protect them. Use identifiers, classifications, and properly governed policies.

Changing an organization's domain or IdP is also altering a trust source, not merely changing a display label. If delegating that capability to customers, require a verification workflow and clear boundaries; never allow them to alter an IdP actively used by another tenant.

Resetting credentials, removing MFA, or sending account-modification actions can affect the entire identity. Expose these only when the account model, protections, and permission scope have been verified.

## 10. Lists and Search Must Not Become Cross-Tenant Enumeration Tools

A portal meant to show only Acme members should not query the realm-wide list and return raw data to the browser for filtering.

Check:

- Is the list API properly scoped to the organization?
- Does searching by email or username disclose users outside the tenant?
- Do counts, pagination, and error messages leak data?
- Do by-ID endpoints enforce the same restrictions as list endpoints?

When inviting an account that may already exist, the application needs a workflow that avoids arbitrarily disclosing realm-wide account data. Searching an exact email can also serve as an enumeration channel if responses differ in overly detailed ways.

If the platform does not provide an appropriately scoped query, the intermediary service must design retrieval and response shaping properly. Never treat client-side filtering after sending data to the frontend as access control.

## 11. Bulk Operations, Imports, and Background Jobs Must Also Preserve Tenant Scope

A member import endpoint may contain hundreds of rows. Checking only the first row or only the tenant in the URL is insufficient if each row also specifies its own roles, groups, or user IDs.

For every item, verify:

```text
Actor has permission to act in the tenant
Target belongs to the permitted scope
Roles or groups are in the allowlist
Modified fields conform to the contract
No out-of-policy global impact
```

Define all-or-nothing versus partial handling explicitly when one row is invalid. Never let a half-applied state be reported as complete success.

Background jobs must carry actor context, tenant, and requested action. When the job executes or results are downloaded, verify permissions according to the agreed evaluation-time policy.

A worker holding a broad service account must not execute any tenant ID found in a queue. Job origin and job payload must sit inside the trust chain, and the worker still needs appropriate business bounds.

## 12. Revoking Delegation, Caches, and Concurrent Changes

When an Acme admin has permissions removed, tokens or caches may still reflect the prior state. Define acceptable revocation latency and enforcement mechanisms.

Design options may include token lifetimes, cache TTLs, live delegation checks, or permission versioning. Do not assume removing a role immediately invalidates every issued JWT at APIs performing local validation.

Also consider race conditions:

```text
1. Actor is verified to hold delegation
2. Actor's membership or permissions change
3. Admin request proceeds to call Keycloak
```

If business logic requires fresh state at write time, add appropriate coordination or supplemental checks. Portal evaluation and the Admin REST call do not form an atomic cross-system transaction on their own.

If Admin REST succeeds while the response is lost, do not blindly retry every operation. Reconcile state or use idempotency semantics suited to the operation type. Never run risky compensating actions without knowing the final state.

## 13. Audits Must Preserve Both the Actor and the Execution Identity

When a portal uses a service account to call Keycloak, Keycloak-side admin events may primarily identify the service identity. Maintain additional tracking of the human or workload that requested the action.

An audit record might include:

| Field | Purpose |
| --- | --- |
| Authenticated actor | Who initiated the operation |
| Execution identity | Service account or executing component |
| Tenant and organization ID | Requested and verified scope |
| Target and action | Specific target object and operation |
| Outcome and reason | Allowed, denied, or error |
| Minimal appropriate change data | Before/after investigation without exposing secrets |
| Correlation ID | Connects portal, job, and Keycloak events |

Do not take a caller-supplied `actorId` field as a trustworthy audit source. Bind the actor from the verified token and controlled context.

Do not log passwords, tokens, secrets, authentication payloads, or unnecessary full profiles. Control access to audits and manage retention periods per system requirements.

## 14. Cross-Tenant Access Prevention Test Matrix

Prepare at least an Acme admin, a Northwind admin, an ordinary user, a shared account, and a protected identity.

| Test Case | Expected Outcome |
| --- | --- |
| Acme admin views Acme members | Succeeds within scope |
| Acme admin tampers with tenant ID to Northwind | Denied |
| Acme admin passes a user ID belonging only to Northwind | Cannot view or modify unauthorizedly |
| Target belongs to both Acme and Northwind | Action restricted to scope; Acme membership does not unlock global actions |
| Ordinary user submits role `tenant-admin` in body | Does not escalate privileges |
| Assign platform role or privileged composite | Blocked outside allowlist |
| Add target to another tenant's group | Denied |
| Edit attribute that can produce a privileged claim | Cannot self-escalate |
| Call credentials, disable, or delete user endpoints | Blocked if outside tenant contract |
| Tenant admin acts on a protected identity | Denied per policy |
| Search, count, and pagination | Does not disclose out-of-scope data |
| Import contains one out-of-tenant row | Handled per contract, no unauthorized changes applied |
| Delegation revoked | Effective enforcement matches lifetime policy |
| Service account or portal called directly | Does not bypass actor and tenant checks |
| UI hides button while caller sends HTTP directly | API still denies |
| Operation errors after sending to Keycloak | Does not misreport status or create duplicate side effects against contract |

Verify data and side effects before and after, not just HTTP codes. Use dedicated test fixtures for write and account-lifecycle operations.

## 15. Completion Criteria for Delegation Design

A model has a sound operational basis when:

1. Tenant admin rights are modeled as narrow, data-bounded actions.
2. Operations affecting realm users or shared configurations are clearly identified.
3. The Keycloak mechanisms used genuinely support the required scope, or an intermediary service enforces the missing parts.
4. No broad roles or parallel granting paths undermine tenant boundaries.
5. Roles, groups, attributes, lists, and background jobs all preserve the same boundary.
6. Permission revocation, caches, and audits have verified behavior.
7. Direct HTTP tests prove an admin of one tenant cannot affect anything out of scope.

Secure administrative delegation means granting the right capability for the right scope while also controlling indirect effects. Organizations provide organizational context; administrative boundaries are established only when every operation and every call path enforces that context.