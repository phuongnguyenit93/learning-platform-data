# Tenant administrator

## 1. Who is a tenant administrator?

In a multi-tenant application, a **tenant** is a scope representing an organization, customer, or unit isolated in terms of data and access policies. A **tenant administrator** is someone granted authority to administer part or all of the IAM configuration within that tenant's scope, such as inviting members, managing memberships, assigning roles, or configuring the organization's login settings.

Tenant administration is a bounded form of privilege. Administering tenant A grants no rights over tenant B, nor does it implicitly authorize operating the service provider's infrastructure.

For example, the project management app WorkBoard serves two customers:

- An Phu Company has tenant `tenant-an-phu`.
- Binh Minh Company has tenant `tenant-binh-minh`.

Lan is an administrator of An Phu. Lan can invite employees into An Phu and assign permitted roles. Lan cannot view Binh Minh's member list simply by swapping `tenantId` in an API request.

One person may also participate in multiple tenants with different roles:

```text
Identity: user-lan
  Membership at tenant-an-phu   → tenant_admin
  Membership at tenant-binh-minh → viewer
```

The system must keep each membership's roles separate. They must never be merged into a global permission set applied across every tenant Lan participates in.

After this lesson, you should be able to distinguish tenant administration from platform administration, design bounded delegation scopes, and identify the required checkpoints in sensitive administrative actions.

## 2. Distinguishing administrative scopes

Role names like `owner`, `admin`, or `super_admin` do not fully describe permissions on their own. Each system must explicitly define the actions, resources, and scope a role is permitted to act upon.

| Principal or role | Typical scope | Responsibilities | What must NOT be inferred from the role name alone |
|---|---|---|---|
| Platform administrator | Provider's platform | Operating the service, platform configuration, authorized incident handling | Unrestricted right to read all customer data without purpose and controls |
| Tenant owner | One specific tenant | Represents ownership or highest accountability per product model | Automatic authority to operate the provider's database or infrastructure |
| Tenant administrator | One specific tenant | Managing members, roles, and delegated IAM settings | Accessing other tenants or weakening mandatory platform security boundaries |
| Delegated administrator | A subset of functions or units within a tenant | Managing only assigned users, groups, or settings | Having all permissions of a tenant administrator |
| Regular member | Granted resources within a tenant | Using business functionality | Having administrative privileges simply from logging in successfully |

A product may combine tenant owner and tenant administrator or separate them into distinct roles. The core principle is that **permissions have an explicit scope and are enforced server-side**.

IAM administration and business data access are also two distinct kinds of permission. An administrator allowed to lock an employee's account does not necessarily have permission to read that employee's private documents. If a product allows administrators to access business data, that permission must be explicitly modeled rather than becoming an implicit side effect of the admin role.

## 3. Identity, membership, and role binding model

An IAM model typically separates three concepts:

1. **Identity** determines who the principal is in the authentication system.
2. **Membership** determines which tenants the principal is affiliated with and in what state.
3. **Role binding** determines which role is assigned to the principal within a specific scope.

Illustrative data example:

```yaml
identity:
  id: user-lan
  state: ACTIVE

memberships:
  - tenantId: tenant-an-phu
    subjectId: user-lan
    state: ACTIVE
  - tenantId: tenant-binh-minh
    subjectId: user-lan
    state: ACTIVE

roleBindings:
  - tenantId: tenant-an-phu
    subjectId: user-lan
    roleId: tenant_admin
  - tenantId: tenant-binh-minh
    subjectId: user-lan
    roleId: viewer
```

This is an illustrative structure, not a mandatory schema for every product. One system might use separate identities per tenant; another uses a shared identity with multiple memberships. Whichever approach is chosen, the relationship among principal, permissions, and tenant must be unambiguous.

In a shared-identity model, "removing a user from a tenant" usually means terminating membership and revoking permissions within that tenant. It does not mean deleting the global identity, blocking login in other tenants, or deleting other tenants' data.

For example, when An Phu ends its collaboration with Lan, An Phu's administrator may only revoke Lan's membership at An Phu. Lan remaining a viewer at Binh Minh lies outside that authority.

## 4. Execution authority vs. delegation authority

A tenant administrator needs enough authority for the organization to self-manage, yet should not receive an unbounded `*` permission. Permissions can be separated into categories:

| Permission group | Example actions | Boundaries to verify |
|---|---|---|
| Membership management | Invite, disable, remove members | Only memberships within the current tenant |
| Group management | Add members, assign department admin groups | Both group and membership belong to the same tenant |
| Role binding management | Assign or revoke roles | Only roles within the assignable catalog |
| Authentication config management | Configure SSO, require MFA | Never lower mandatory platform baseline policies |
| Audit viewing | Read tenant administrative events | Never expose events or sensitive identities of other tenants |
| Application identity management | Grant permissions to tenant service accounts | Never grant platform privileges or cross-tenant scopes |

**Having permission to use a feature does not mean having permission to grant it to someone else.** Execution rights and delegation rights must be modeled separately.

For instance, Lan may have permission to read audit logs to perform administrative duties, yet policy may allow only the tenant owner to grant audit-reading roles to others. Conversely, a dedicated delegated administrator might assign certain business roles without directly using those business features themselves, if policy explicitly allows it.

A role assignment decision can be described by these conditions:

```text
Permit role assignment when all hold:
  - Actor has an ACTIVE membership in the target tenant.
  - Actor has `role.assign` permission in that scope.
  - Recipient has a valid membership in the same tenant.
  - Target role belongs to the set the actor is permitted to delegate.
  - Target role's permissions fall within the tenant boundary.
  - Additional operational conditions are satisfied.
```

The delegable role set can be far narrower than the set of roles existing in the system. For instance, a department administrator may assign `project_member`, but may not assign `tenant_owner` or any platform role.

If custom roles are supported, the system must govern both creating/editing roles and assigning them. A user must not be able to add `billing.manage` to a role they already hold and thereby exceed their limits. Editing a role already assigned to many people changes the permissions of all those people, not merely a label.

Permission boundaries must also cover indirect paths: inherited roles, group-assigned roles, attributes used in ABAC, and IdP group mappings. If an administrator can modify a `department` attribute to satisfy a higher-privilege policy, editing that attribute is itself a privilege-granting path requiring protection.

## 5. Resolving the exact tenant context on every request

Successful login only proves authentication. The server must still verify the tenant context and the principal's administrative authority for every operation.

The tenant may be specified via URL, subdomain, session, or verified claim. Client-supplied data is solely input to validate; a tenant header or parameter itself confers no authority.

Example request:

```http
POST /tenants/tenant-an-phu/members/user-minh/role-bindings
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "roleId": "project_manager"
}
```

The server must tie these components together into a unified decision:

```text
Authenticated principal
        ↓
Resolved and validated target tenant
        ↓
Actor's membership + permissions in that tenant
        ↓
Target membership + target role in the same scope
        ↓
Delegation policy + operational security conditions
        ↓
Apply change and write audit log
```

If a token or session is restricted to one tenant, the requested tenant must match that restriction. If a shared identity can switch tenants, the server must verify membership and recompute permissions for the new tenant. Never carry administrative roles from the previous tenant to the next solely because the user toggled a UI selector.

Pseudocode example for a role assignment operation:

```text
function assignRole(request):
    actor = authenticate(request)
    tenant = resolveAndValidateTenant(request, actor)
    require tenant.state == ACTIVE

    actorMembership = findMembership(tenant.id, actor.id)
    require actorMembership.state == ACTIVE
    require can(actor, "role.assign", tenant.id)

    target = findMembership(tenant.id, request.targetSubjectId)
    require target exists and target.state == ACTIVE

    role = resolveRoleAllowedForTenant(tenant.id, request.roleId)
    require role exists
    require mayDelegate(actor, role, tenant.id)
    require role.permissions within tenant.permissionBoundary

    requireSensitiveActionConditions(actor, tenant, role)

    transaction:
        recheckRelevantAuthorizationState()
        createScopedRoleBinding(tenant.id, target.subjectId, role.id)
        persistAuditEventOrDurableOutbox()

    invalidateAffectedAuthorizationCaches()
```

This pseudocode illustrates decision points, not a complete library or implementation. In real systems, relevant state checks must be bound to transactions or appropriate versioning controls to reduce the risk of state changing between check time and write time.

Resource queries must carry tenant scope. Looking up a membership by `(tenantId, subjectId)` makes the evaluated relationship explicit. Querying solely by `subjectId` and then updating the returned object without verifying the tenant can modify a membership in the wrong organization.

This boundary must also hold across batch operations, exports, search, caches, and background jobs. A secure API cannot compensate for a background job using `subjectId` while dropping tenant context.

## 6. Lifecycle of a tenant administrator

### 6.1. Bootstrapping the first administrator

A new tenant requires an initial principal with authority. The bootstrap process must bind the legitimate registrant, the created tenant, and the action of claiming administrative authority.

A workflow may include:

1. Verify the registrant according to the product's process.
2. Create the tenant in an appropriate state.
3. Create a membership for the verified principal.
4. Assign the bootstrap role through a controlled internal flow.
5. Record the actor, bootstrap method, and timestamp.

Avoid a rule like "whoever logs in first with an email from this domain becomes admin" without proper verification of organizational authority and dispute handling. Owning an email address does not prove authority to administer an entire organization.

### 6.2. Inviting additional administrators

Invitations must be bound to the tenant, recipient, and intended permissions. A design typically includes expiration, consumption state, and checks on the accepting user.

Merely sending an email does not equate to granting an active membership. When the recipient accepts the invitation, the system must also verify that the invitation has not been revoked, has not expired, has not been used, and that granting the permissions still complies with current policy.

For high administrative privileges, the system may require the inviter to re-authenticate, the recipient to enroll MFA, and a second person to approve. Control strength depends on permission sensitivity and operational model, not role names alone.

### 6.3. Temporary elevation and permission revocation

An implementation support specialist may need administrative rights for two hours rather than holding them for months. Temporary privileges should carry a start time, expiration time, reason, and approver when required.

Upon expiration or revocation, the system must handle role bindings, group-derived permissions, permission decision caches, and related sessions or credentials. Deleting a role-binding row while continuing to accept tokens carrying old permissions for a long time creates a revocation lag.

Lag can be reduced via server-side permission checks for sensitive actions, authorization versioning, session revocation mechanisms, and appropriate token lifetimes. Do not claim "immediate" revocation if the architecture still accepts old credentials until expiration.

### 6.4. Handover and the last administrator

Tenants may need protection against ending up with zero valid administrators. However, checking "admin count > 1" in the UI or prior to a transaction is insufficient: two admins can concurrently remove their own privileges and both operations see the other still present.

The last-administrator invariant must be enforced inside the update operation using an appropriate consistency mechanism, such as locking relevant rows or version checking with controlled retries. The system must also define what counts as a usable administrator, because a role binding pointing to a disabled account does not guarantee the tenant has anyone able to log in.

This safeguard must not force the system to preserve the permissions of a compromised account. When the last administrator is compromised or unreachable, a separate recovery process with verification, approval, and auditing is needed to lock the risky principal and restore valid administrative access.

## 7. Sensitive operations in tenant administration

### 7.1. SSO configuration and role mapping

Administrators authorized to configure SSO influence who can log in and who receives privileges. Consequently, changing IdPs, certificates, group-mapping rules, or login policies must be treated as sensitive operations.

Administrative flows must preserve the binding between federation configuration and the specific tenant. After verifying the authentication response according to the protocol in use, the application must still map the principal into the right tenant and apply only the permitted permission catalog.

For example, the `Administrators` group from An Phu's IdP is meaningful only within the mapping configured for An Phu. It must never automatically become a platform admin role or a Binh Minh admin role. In a shared-identity model, external identifiers also need sufficient context to avoid colliding users across distinct authentication sources.

Provide a way to test configurations and perform controlled recovery before enforcing a new login configuration across the entire tenant. Emergency accounts or fallback mechanisms, if any, must be separately protected and monitored rather than becoming an everyday authentication bypass.

### 7.2. MFA, sessions, and account recovery

A tenant administrator may be allowed to require members to enroll MFA, revoke sessions, or initiate recovery workflows. That authority does not imply reading user passwords, extracting MFA secrets, or copying recovery codes.

If MFA reset is supported, the system must distinguish "initiating a recovery workflow" from "bypassing all verification evidence." A compromised admin should not be able to silently reset everyone's MFA and take over their accounts without leaving a trace or passing additional controls.

With identities shared across multiple tenants, altering a global authentication method can affect multiple organizations. In that case, tenant membership management authority alone is insufficient to arbitrarily alter the principal's global authentication methods.

### 7.3. Support impersonation

Some products provide a feature for acting on behalf of a user or opening a support session. This is a distinct permission that should not automatically accompany every tenant administrator role.

When such a feature exists, it must clearly capture who the real actor is, whose context they are operating under, which tenant, for what reason, and for what duration. Audit logs must preserve the real actor's identity; never log every action as though the target user performed it themselves.

Depending on the product model, support sessions may require approval, be restricted to read-only access, and block actions like changing ownership or exporting credentials. Not having to enter the target user's password does not make an impersonation session low-privilege.

## 8. Auditing and accountability

Administrative operations that alter who has access must be logged in sufficient detail for investigation. A useful event typically includes:

- The operation's tenant.
- The actual acting principal and impersonated principal, if any.
- The action, target object, and modified scope.
- Before and after states at an appropriate level of detail.
- Outcome, timestamp, request ID, and reason or approval reference.

Illustrative event example:

```json
{
  "eventType": "TENANT_ROLE_ASSIGNED",
  "tenantId": "tenant-an-phu",
  "actorId": "user-lan",
  "targetSubjectId": "user-minh",
  "roleId": "project_manager",
  "result": "SUCCESS",
  "requestId": "req-1042",
  "approvalRef": "approval-27"
}
```

This example shows only a subset of event fields; real systems need additional fields matching operational requirements. Never log access tokens, passwords, MFA secrets, or invitation codes. Other sensitive data should also be minimized and access-controlled.

Tenant administrators may be permitted to view their own tenant's audit logs, yet must not be able to arbitrarily edit or delete their own administrative trail. When a sensitive action requires reliable auditing, the design must avoid scenarios where a permission change succeeds while the audit event is lost due to a failure between two writes. One implementation pattern is persisting both the change and the event—or a durable outbox record—in the same transaction, then forwarding the event to the audit system.

Denied administrative requests are also valuable to observe. For instance, repeated attempts to assign out-of-catalog roles or repeated cross-tenant access attempts may indicate misconfiguration, application bugs, or an abused admin account.

## 9. Running scenario: administrator of two tenants

Lan has An Phu open in one browser tab and Binh Minh in another. At An Phu, Lan holds the tenant administrator role; at Binh Minh, Lan is only a viewer.

Lan wants to grant `project_manager` to Minh in An Phu. A correct outcome requires satisfying these conditions:

1. The request is authenticated as Lan and processed inside the An Phu tenant.
2. Lan's membership at An Phu is active and holds role-assignment authority.
3. Minh has a valid membership at An Phu.
4. `project_manager` is a role Lan is permitted to assign within An Phu.
5. The change is recorded in the right scope, audited, and reflected in permission evaluation.

The following variants must be handled according to permission boundaries:

| Request variant | Expected decision | Basis |
|---|---|---|
| Lan changes URL to Binh Minh tenant | Deny role assignment | Lan is only a viewer at Binh Minh |
| Lan keeps An Phu URL but selects a membership belonging only to Binh Minh | Deny | Target object does not belong to the operation's tenant |
| Lan selects a platform admin role | Deny | Role exceeds tenant boundary and delegation scope |
| Lan's role at An Phu was revoked, yet the UI still shows the admin button | Deny based on effective permission state | UI buttons do not grant authority |
| Lan invites Minh as admin, but the invitation is revoked before Minh accepts | Deny invitation redemption | Invitation status must be checked at redemption time |
| Lan assigns a valid role, but mandatory audit event persistence fails before transaction completion | Do not finalize the change per chosen transaction design | Privilege changes must be accompanied by reliable audit evidence |

This scenario illustrates why a global `isAdmin=true` flag is inadequate for making decisions. The system needs to know **who** is acting, **in which tenant**, performing **what action**, on **which target**, under **what delegation conditions**.

## 10. Common design mistakes

**Hiding admin buttons only in the UI.** Users can still call APIs directly. Permissions must be enforced at server-side enforcement points.

**Trusting client-supplied `tenantId` without cross-checking.** Client-selected tenants must be bound to valid memberships, sessions or tokens, and target resources.

**Using a single `isAdmin` flag across all tenants.** Role bindings or permissions must be evaluated within a specific tenant scope; switching tenants must recompute permissions.

**Allowing admins to assign every role in the catalog.** The catalog may include roles delegable only by the platform or tenant owner. Delegation scope and tenant permission boundaries must be enforced.

**Protecting role assignment while leaving group or attribute editing unguarded.** Indirect privilege-granting paths require the same level of control as direct assignment.

**Deleting a membership and assuming all permissions vanished immediately.** Sessions, caches, credentials, and the actual effective lifetime of permission decisions must be addressed.

**Letting a tenant admin delete a shared identity.** Revoking membership in one tenant does not authorize destroying the account or permissions in other tenants.

**Enforcing the last-admin rule only in the UI.** Concurrent updates can strip a tenant of all administrators. The invariant must be enforced within the update operation.

**Giving admins full authority to alter audit logs.** Privileged actors must be overseen via trails they cannot easily tamper with.

## 11. Self-check questions

1. Why is Lan an admin of An Phu yet unable to use those same privileges when opening the Binh Minh tenant?
2. How does removing a membership differ from locking a shared identity?
3. If an admin cannot assign `tenant_owner`, why can letting that admin edit custom roles or group mappings still create a privilege escalation path?
4. When a token remains valid after role revocation, what must the system do so administrative actions do not keep relying on stale permissions longer than acceptable?
5. Why can checking the admin count before a transaction fail to protect the last administrator?

A solid tenant administrator design combines explicit tenant scoping, bounded delegation authority, managed privilege lifecycles, and accountable auditing. Tenants gain self-service over what falls within their authority, while every access decision continues to be verified against the principal, resource, and current state.
