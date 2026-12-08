# Tenant administrator boundary — Permission boundaries of a tenant administrator

## 1. Administering a tenant does not equal administering the entire system

In multi-tenant applications, tenant administrators are typically granted strong permissions: inviting members, assigning roles, configuring integrations, and managing their organization's data. Those permissions are necessary for operations, yet must not implicitly extend to other tenants or the platform control plane.

**Tenant administrator boundary** is the set of limits defining which principals, resources, actions, and configurations a tenant administrator may manage, even when they can grant permissions to others.

A core invariant is:

```text
Administering tenant T does not create permissions on tenant U,
does not create platform permissions, and must not disable mandatory protections.
```

This boundary does not reside only in SQL statements containing `tenant_id`. It also resides in permissions to edit roles, identity sources, SSO configuration, support tools, background jobs, and options that can alter business workflows.

For example, an administrator with access only to tenant A's data who is allowed to edit a system-wide shared role template can still affect tenant B. An administrator lacking expense approval permission who can swap the approver's identity can also achieve that permission indirectly.

This lesson explains how to define the authority ceiling, enforce object-level permissions, and protect administrative paths that could break tenant isolation.

## 2. Distinguishing authority domains

Do not lump every account named “admin” into a single check-bypass branch.

| Principal or role | Typical scope | Not implicitly permitted to do |
| --- | --- | --- |
| Tenant administrator | Members, roles, and allowed configs within the tenant | Edit other tenants, grant platform permissions, or disable mandatory audits |
| Business approver | Records and approval steps in assigned scope | Manage all identities or alter protective policies |
| Tenant auditor | Permitted audit evidence and findings | Edit transactions to erase findings |
| Platform support staff | Operations granted per specific support request | Automatically read and modify all customer data |
| Platform security admin | Assigned security policies and admin functions | Implicitly override all business approvals |
| Service account | Restricted command or integration classes | Use technical privileges to execute arbitrary tenant-sent requests |

Role names do not determine scope. Tenant A's `ADMIN` role must be interpreted in its corresponding namespace and scope, not treated as a platform admin permission due to name collision.

### 2.1. There need not be a single highest role covering everything

Identity administration, role management, expense approval, auditing, and infrastructure operations are responsibilities that may need separation. A single hierarchy like `USER < TENANT_ADMIN < PLATFORM_ADMIN` inadequately expresses these boundaries.

If emergency access is needed, it must be a separate mechanism with its own scope, time limit, and controls. Do not make it the default semantics for any endpoint with parameter `admin=true`.

## 3. Defining the tenant's authority ceiling

A tenant administrator may be permitted to manage part of local policy, yet local policy must not expand platform permissions on its own.

You can envision three layers:

```text
Mandatory platform protection layer
  → administrative permission envelope delegated to the tenant
    → valid local configuration, roles, and assignments
```

Examples of the authority ceiling:

| Area | What the tenant may configure | Mandatory limit |
| --- | --- | --- |
| Member roles | Assign permitted local roles | Cannot create or assign platform permissions |
| Business limits | Choose limits within a delegated range | Cannot exceed ceiling or drop amount invariants |
| Approval workflow | Pick approver groups per supported model | Cannot disable mandatory independence checks |
| Integrations | Manage tenant's integrations | Cannot obtain shared credentials or access out-of-scope infrastructure |
| Data configuration | Permitted fields within the tenant | Cannot transfer ownership to another tenant via a data patch |
| Audit | Read permitted data, optionally add local requirements | Cannot delete mandatory audits or turn off platform logging |

This ceiling must be server-enforced. Do not let a tenant-editable JSON configuration set `skipApproval`, `disableMandatoryAudit`, or `allowCrossTenantAccess` and be used directly by code as valid authority.

### 3.1. Check effective permissions, not just role names

A local role can inherit permissions from another role. If you only forbid assigning roles with platform names, a tenant admin can create a new role that inherits from the forbidden role.

When creating, editing, or assigning a role, verify whether effective permissions after the change remain inside the delegated administrative envelope. Protected system permissions or roles must have clear boundaries, not merely a naming convention.

## 4. Threat model: treat the tenant administrator as a bounded principal

For tenant isolation, do not assume administrators always use the intended UI or call APIs only in the designed sequence.

They can:

- Alter tenant IDs, member IDs, or role IDs in requests.
- Submit extra fields that the UI does not display.
- Use import, batch, webhook, or background job APIs.
- Create composite roles, change group mappings, or configure identity sources.
- Replay old administrative requests after permissions were revoked.
- Attempt to use a broad-scope service account as an intermediary.

In the baseline model, tenant admins lack full access to the platform database, signing keys, and deployment systems. If they do hold those privileges, application boundaries must be re-evaluated under the corresponding privilege model.

### 4.1. Indirect permissions are real permissions

If someone lacks document-read permission yet can grant themselves the read role, reading is an indirect permission they possess. If they can modify identity configuration to log in as an approver, approval permission can be reached through the identity administration path.

Therefore, do not claim “a tenant admin cannot do X” merely because their current role does not list action X. Evaluate the entire chain reachable to achieve that action.

If a special approver group or sensitive dataset must be protected even from tenant admins, identity management, account recovery, role assignment, and authentication-source configuration for that group must also have appropriate independent governance.

## 5. Resolving the active tenant from a verified context

An account can belong to multiple tenants. Selecting a tenant via URL or header is not inherently wrong; the flaw is trusting that selection without checking relationships and permissions.

Proper flow:

1. Authenticate the caller's identity.
2. Read the requested tenant from the designed ingress path.
3. Verify the identity's current membership, scope, and admin permissions on that tenant.
4. Construct a verified tenant context for the action.
5. Use that same context for all queries, updates, audits, and spawned commands.

```text
TenantAdministrationContext = {
    authenticated_subject,
    active_tenant,
    membership_reference,
    authorization_revision,
    delegated_administration_scope,
    original_actor_if_any
}
```

Do not let the body overwrite the tenant after context has been established. If URL, command, and referenced objects conflict, reject or handle per clear contract rather than silently picking a convenient value.

A missing tenant must not fall back to “system-wide.” A tenant administration endpoint must not become a global endpoint when a parameter is empty or a header is omitted.

### 5.1. Roles must be checked within the exact membership

Someone holding an admin role in A and regular membership in B must not carry A's role when switching the active tenant to B.

Caches and permission evaluators must preserve the relationship between principal, tenant, membership, and revision. Caching solely by user ID or the string `ADMIN` easily causes scope confusion.

## 6. Checking same-tenant consistency across the entire object graph

A role assignment operation has at least three objects to constrain:

```text
actor membership  → tenant being administered
target membership → same tenant
target role       → tenant's permitted catalog
```

Checking that the caller is admin of A and then looking up target member or role by a global ID without a tenant condition is insufficient.

For example, object queries should follow the contract:

```java
memberships.findByTenantAndId(activeTenantId, membershipId);
roles.findLocalRoleByTenantAndId(activeTenantId, roleId);
```

Method names alone do not guarantee safety; SQL and all call paths must actually enforce the corresponding conditions.

### 6.1. Composite referential constraints

The illustrative schema below focuses solely on preventing assignments from linking memberships and roles across different tenants:

```sql
CREATE TABLE tenant_membership (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    subject_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL,
    PRIMARY KEY (tenant_id, id),
    UNIQUE (tenant_id, subject_id)
);

CREATE TABLE tenant_role (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    role_code VARCHAR(128) NOT NULL,
    PRIMARY KEY (tenant_id, id)
);

CREATE TABLE tenant_role_assignment (
    tenant_id UUID NOT NULL,
    id UUID NOT NULL,
    membership_id UUID NOT NULL,
    role_id UUID NOT NULL,
    PRIMARY KEY (tenant_id, id),
    FOREIGN KEY (tenant_id, membership_id)
        REFERENCES tenant_membership (tenant_id, id),
    FOREIGN KEY (tenant_id, role_id)
        REFERENCES tenant_role (tenant_id, id)
);
```

Status, expiration, duplicate-assignment prevention, and history constraints must be added per specific model. This schema snippet is not the entire permission management design.

Composite foreign keys protect same-tenant data relationships. They do not prove the caller may assign the role, that the role stays below the authority ceiling, or that the change does not violate separation of duties.

### 6.2. Joins must also preserve tenant

```sql
SELECT a.id, m.subject_id, r.role_code
FROM tenant_role_assignment a
JOIN tenant_membership m
  ON m.tenant_id = a.tenant_id
 AND m.id = a.membership_id
JOIN tenant_role r
  ON r.tenant_id = a.tenant_id
 AND r.id = a.role_id
WHERE a.tenant_id = :activeTenantId;
```

This is an example of ownership-scoped joining, not the entire authorization decision. Colons `:` denote bound parameters of the data access layer.

## 7. Admin APIs must restrict both actions and modifiable fields

An endpoint can receive:

```http
POST /tenants/tenant-a/members/member-123/role-assignments
Authorization: Bearer <access-token>
Idempotency-Key: 6a7277d4-e0ac-40cb-a5f4-322bc19d306f
Content-Type: application/json

{
  "roleId": "role-456",
  "expectedAuthorizationRevision": 28,
  "reason": "Assigning unit record processing"
}
```

The server determines the tenant from verified context, the grantor from identity, and permitted scope from policy. A syntactically valid `roleId` must still be checked against the valid catalog and authority envelope.

Do not map body fields directly onto entities containing fields such as:

```text
tenant_id
is_platform_admin
global_permissions
identity_provider_owner
mandatory_audit_enabled
```

DTOs contain only fields belonging to the action contract. Rejecting unsupported sensitive fields can help detect malformed requests, yet ignoring unknown fields alone does not replace permission checks on valid cases.

### 7.1. Separate content edits from ownership changes

Permission to edit a record does not include moving the record to another tenant, changing security ownership, or editing ACLs. Transferring tenants is a special workflow because it can affect related data, history, assets, and business obligations.

Similarly, permission to rename a role does not implicitly include editing that role's hierarchy or permissions.

## 8. Java example: assigning a role under the tenant admin ceiling

### 8.1. Assumptions

The example uses Spring transactions and a shared database for local admin state, memberships, roles, assignments, audits, and outbox.

- Tenant context is built after authentication and tenant-selection verification, never fabricated by the body.
- All local permission changes lock the tenant security state head record under the same protocol.
- The role resolver computes full effective permissions, including hierarchy and necessary sources.
- Special changes may require independent approval bound to a specific plan.
- The example does not create an atomic transaction with external IAM or third-party services.

### 8.2. Illustrative service

Repositories, policies, and data types must be implemented. Constructor injection is omitted; the code demonstrates design rather than a standalone application.

```java
@Service
public class TenantRoleAdministrationService {
    private final TenantSecurityStateRepository securityStates;
    private final TenantMembershipRepository memberships;
    private final TenantRoleRepository roles;
    private final TenantAuthorizationSnapshotLoader snapshots;
    private final TenantRoleGrantPlanner grantPlanner;
    private final TenantAdministrationPolicy administration;
    private final TenantAuthorityCeiling ceiling;
    private final SeparationOfDutiesPolicy separation;
    private final AdministrationChangeApproval approvals;
    private final IdempotencyRepository idempotency;
    private final SecurityAuditRepository audits;
    private final OutboxRepository outbox;
    private final CommandFingerprint fingerprints;

    @Transactional(rollbackFor = Exception.class)
    public TenantRoleGrantReceipt assignRole(
            VerifiedActor actor,
            VerifiedTenantContext tenantContext,
            AssignTenantRoleCommand command) {

        actor.requireAuthenticated();
        tenantContext.requireBoundTo(actor);
        command.validateSyntaxAndLimits();

        TenantId tenantId = tenantContext.tenantId();
        TenantSecurityHead head = securityStates.lockForUpdate(tenantId);

        TenantMembership operator = memberships.requireActive(
                tenantId, actor.canonicalSubjectId());
        administration.requireRoleAssignmentAuthority(
                actor, operator, head);

        TenantMembership target = memberships.findByTenantAndId(
                tenantId, command.targetMembershipId())
            .orElseThrow(TenantMemberNotFoundException::new);

        CommandScope keyScope = new CommandScope(
                tenantId, target.id(), actor.canonicalSubjectId(),
                "ASSIGN_TENANT_ROLE", command.idempotencyKey());
        String fingerprint = fingerprints.forTenantRoleGrant(command);

        var previous = idempotency.find(keyScope);
        if (previous.isPresent()) {
            if (!previous.get().fingerprint().equals(fingerprint)) {
                throw new IdempotencyConflictException();
            }
            return previous.get().receipt();
        }

        if (head.revision() != command.expectedAuthorizationRevision()) {
            throw new StaleTenantAuthorizationException();
        }

        TenantRole role = roles.findLocalRoleByTenantAndId(
                tenantId, command.roleId())
            .orElseThrow(TenantRoleNotFoundException::new);

        TenantAuthorizationSnapshot before = snapshots.loadComplete(
                tenantId, head.revision());
        before.requireValidAndComplete();

        TenantRoleGrantPlan plan = grantPlanner.propose(
                actor, target, role, command, before);
        plan.requireNewAssignment();
        plan.requireOnlyTenantScopedChanges(tenantId);

        ceiling.requireEffectiveCapabilitiesWithinTenantEnvelope(
                actor, operator, target, plan);
        separation.requireAllowed(actor, target, plan);
        approvals.requireSatisfiedWhenNeeded(
                actor, command.approvalReference(),
                plan.digest(), head.revision());

        grantPlanner.apply(plan);

        long newRevision = Math.addExact(head.revision(), 1);
        int changed = securityStates.advanceRevision(
                tenantId, head.revision(), newRevision);
        if (changed != 1) {
            throw new ConcurrentTenantSecurityChangeException();
        }

        audits.appendTenantRoleAssigned(
                actor, tenantContext, plan, newRevision);
        outbox.appendTenantAuthorizationChanged(
                UUID.randomUUID(), tenantId, target.id(), newRevision);

        TenantRoleGrantReceipt receipt = new TenantRoleGrantReceipt(
                tenantId, plan.assignmentId(), target.id(), newRevision);
        idempotency.insert(keyScope, fingerprint, receipt);
        return receipt;
    }
}
```

`final` dependencies must be initialized via constructor. With typical proxy-based Spring transactions, calls must go through a managed bean for annotations to take effect, and repositories must participate in the right transaction manager.

The name `VerifiedTenantContext` does not create a security guarantee on its own. Context construction and propagation across layers must be protected; never deserialize that type directly from JSON and skip checks.

`requireActive()` must use appropriate data and timing per the authorization contract, rather than merely trusting roles in an old token. If roles or memberships come from an external source with lag, that consistency bound must be defined explicitly.

`ceiling` must inspect the actual capabilities opened after the change. `separation` protects forbidden combinations or self-grant cases. If approval is needed, the requester must not satisfy the independence condition using the same identity.

### 8.3. Tenant-scoped idempotency

The example uses a scope consisting of tenant, target membership, admin principal, action, and key. The same key string in another tenant must not return the wrong receipt or reuse the previous tenant's plan.

Current permission checks happen before returning an old receipt. Keys are not authentication credentials. Replay returns the outcome of the committed change, without creating a new assignment or reinterpreting roles under a different plan.

## 9. Membership administration is not global identity administration

A user may belong to A and B. Admin A is usually allowed to change that person's membership in A, and must not thereby:

- Delete the user's global account.
- Revoke membership in B.
- Change login email or global credentials via an unauthorized path.
- Reset authentication factors to take over an identity holding permissions elsewhere.

Separate “remove from tenant A” from “delete identity from platform.” If a special identity-management function exists, it must have its own authority domain and evidence.

### 9.1. Invitations and account linking

Tenant invitations must bind the tenant, permitted role or scope, expiration, and recipient principal per system protocol.

Do not let editing the tenant ID in an invitation change where one joins. Do not use a sender-declared email address to immediately link an existing account without proving control or meeting required linking conditions.

Inviting someone to A does not move them from B to A. It is a new membership, not modifying ownership of a global identity.

## 10. SSO, group mapping, and indirect permissions

Administering identity sources can be more powerful than directly editing a role. If a tenant admin controls the identity provider, group mappings, or recovery mechanisms, they can influence whom the system recognizes as authorized.

Important constraints include:

- Identity source configuration must bind to the right tenant and accepted issuer.
- Group or role claims must be mapped into the permitted local permission envelope.
- Do not let a claim like `platform_admin` from a tenant's source grant platform permissions.
- Do not treat string-matching email alone as sufficient to transfer control of an existing identity.
- Changes to issuers, mappings, or recovery mechanisms must be evaluated for impact on effective permissions.

### 10.1. Special boundary for protected approvers

Suppose an organization requires that tenant admins cannot turn themselves into expense approvers. Blocking only the self-role-assignment endpoint is insufficient if they can still:

```text
change the approver's authentication source
reset the approver's credentials or MFA
link their own account to the approver's identity
add themselves to an external group mapped to approvers
```

Place those paths under governance aligned with independence requirements. If you intentionally grant tenant admins full control over the approver group's identity, acknowledge the corresponding indirect permissions; do not describe a restriction existing only in the role-assignment UI as a stronger guarantee.

## 11. Tenant configuration is also an authorization surface

### 11.1. Business policies

Fields such as approval limits, approver counts, or step-bypass flags can directly alter transaction execution capability.

The server must define which fields a tenant may edit, what value ranges are valid, and which changes require independent approval. Do not merely validate JSON against a schema and apply it wholesale as authoritative policy.

For instance, a tenant picking a limit within a range does not mean setting an enormous value to effectively disable a mandatory control step. Transaction amounts and prices must also rely on server-managed data per business contract.

### 11.2. Webhooks and integrations

Permission to configure webhooks is not permission to make the server send arbitrary requests to any address or use arbitrary platform credentials.

Restrict integration types, per-tenant credentials, transmitted data, policy-allowed destinations, and network access of the executor. Do not let a valid UI config turn a privileged service into an intermediary for out-of-scope tenant access.

Callbacks must be authenticated and linked to the registered integration and object. Do not take `tenantId` from the payload as sole proof for selecting data to update.

### 11.3. Audits, quotas, and shared resources

Tenant admins must not disable mandatory logging merely because they can edit tenant configuration. Similarly, export creation or background jobs remain subject to quotas and capacity limits so one tenant cannot exhaust all shared resources.

Enforce these limits in the relevant execution paths and queues, not solely in button counts or UI options.

## 12. Background jobs, batches, exports, and storage

### 12.1. Tenant context must follow jobs to the end

A job should reference a validly accepted command or durable object, along with source tenant and needed accountability info.

Workers must not run a global query simply because they use a strong service account. They must verify that the job, target object, and tenant match according to trusted sources.

Missing tenant in a message must not be interpreted as running for all tenants. Platform-wide jobs must use a separate command type and authority.

### 12.2. Batches must check every element

A request can contain membership or resource IDs belonging to multiple tenants. Checking the first element does not authorize the rest.

Define whether batches are all-or-nothing or have per-item outcomes, yet every element must still satisfy tenant permissions and invariants. Unauthorized elements must not be silently processed using worker credentials.

### 12.3. Exports and object storage

Filenames, paths, or tenant prefixes are not proof of ownership by themselves. The server must determine which storage object belongs to which export and who may download it.

If using time-limited download URLs, issue them only after permission checks and bind them to the right object, scope, action, and expiration per the chosen mechanism. Do not let tenant A pick B's object key and use the signing service to generate a download path.

## 13. Support staff and impersonation functions

Customer support sometimes needs to view or act within a tenant. That is a dedicated path, not a reason for ordinary endpoints to skip tenant checks whenever the caller holds a platform role.

A support grant may need to specify:

```text
target tenant
permitted actions
target objects or data domain
expiration
reason and support ticket reference
approval mechanism if required
identity of the actual acting person
```

If impersonation exists, audits must preserve both the original actor and the effective identity. Do not completely overwrite the original actor with the target user and lose track of who acted.

Support actions also do not automatically satisfy dual-control or business approval independence. If support staff can create and approve on behalf of two accounts, controls aligned with independence policy are needed.

Tenant admins must not issue platform support grants to themselves or convert a tenant request into a global admin request via a header.

## 14. Concurrency, revocation, and caches

### 14.1. Assigning a role then editing the role to exceed the ceiling

A role can be valid when assigned yet later gain sensitive permissions. Checking the ceiling only at assignment time could grant all members holding that role capabilities beyond the permitted envelope.

Therefore, check every change affecting effective permissions: permissions, hierarchies, memberships, group mappings, scope, or delegation mechanisms. Changing one underlying source can indirectly affect many people.

### 14.2. Two concurrent administrative changes

For example, one transaction approves a role-grant plan while another transaction changes the hierarchy or narrows the tenant's administrative envelope.

Use a protocol maintaining appropriate snapshots, versions, or locks. The service example above uses a tenant security state head record; related mutation paths must all follow it for checks to remain meaningful.

An approval reference bound to an old plan must not be used after role content or revision has changed. Re-evaluate rather than merely verifying the approval code exists.

### 14.3. Caches and tokens must not mix tenants

Cache keys must include the components determining scope such as principal, tenant, membership, action, or revision per model. Same user or same role name is insufficient.

Revoking membership in A does not automatically alter already-issued tokens, nor does it mean revoking membership in B. Clear revocation contracts matching how services use tokens and live permission sources are required.

If a command validly accepted prior to revocation has a separate continuation contract, distinguish it from a new request using stale permissions. Do not re-execute business actions automatically because login context changed.

## 15. Database and infrastructure defenses

Application tenant conditions can be reinforced with data constraints, database account permissions, or row-level filtering if supported by the platform.

These layers must be designed cleanly with connection pools, transactions, and administrative paths. A database session retaining tenant context from a prior request can cause the next request to run in the wrong scope if not set and cleared per protocol.

Do not let tenant admins set connection security context using arbitrary SQL statements. Also understand which privileged accounts or admin paths may not be subject to the same filters as application accounts.

Data-tier tenant isolation does not replace action checks and admin ceilings. An admin modifying only A's data can still break A's approval rules if permitted to edit protected fields without authority.

Conversely, accurate application policy cannot protect against handing a global database account directly to a tenant admin. Boundaries must hold across all access paths, including support and operational tools.

## 16. Audits and signs of boundary violations

Audits of an administrative change should show:

- Real actor, canonical principal, and effective actor if impersonating.
- Active tenant and owning tenants of related objects.
- Action, target membership, role, or configuration changed.
- Before and after revisions, plan, or affected effective permission set.
- Approval reference, reason, and authority ceiling check outcome if applicable.
- Command ID and idempotency reference for linking retries.

Do not log raw access tokens, invitation links containing secrets, SSO credentials, or webhook secrets verbatim. Tenant names, role names, and user-entered reasons must be handled safely when rendered in audit tools.

| Signal | What to investigate |
| --- | --- |
| Admin A repeatedly uses B's object IDs | Possible ID enumeration or bug constructing tenant context |
| Creating role inheriting protected system permissions | Possible privilege escalation attempt via hierarchy |
| Changing SSO or mappings prior to sensitive grants | Check indirect impact on identity and separation of duties |
| Request missing tenant touches broad data | Global default fallback path may exist |
| Worker processes job in different tenant from original command | Binding may be lost at queue boundary |
| Cache returns receipt or data of another tenant | Cache key may be missing scope |
| Disabling audit or raising limits outside envelope | Local config may be exceeding admin ceiling |
| Using support rights outside granted tenant or duration | Support tool boundaries may be broken |

Denied responses should not overly disclose whether another tenant's objects exist. Choose a consistent response policy; HTTP status codes alone do not substitute for preventing unauthorized data access or mutation.

## 17. Testing tenant administrator boundaries

### 17.1. Testing objects and data fields

| Scenario | Result to prove |
| --- | --- |
| Admin A calls admin URL of B | Cannot use A's role in B |
| URL tenant A with member ID belonging to B | Does not read or edit B's membership |
| Membership belongs to A while role ID belongs to B | Does not create cross-tenant assignment |
| Both tenants have role code `ADMIN` | Not confused into a global permission |
| Body adds `isPlatformAdmin`, `tenantId`, or platform permissions | Does not alter permissions outside contract |
| Request omits tenant or sends empty tenant | Does not fall back to system-wide privileges |
| User belongs to both A and B, administers only A | Switching active tenant does not carry admin rights to B |
| Remove member from A | Does not delete global identity or membership in B |

### 17.2. Testing indirect privilege escalation paths

1. Create a new role inheriting from a protected platform role or permission.
2. Assign a valid role, then edit the role to add ceiling-exceeding capabilities.
3. Grant oneself sensitive business roles or satisfy change-approval independence when policy forbids it.
4. Change group mapping to a sensitive capability outside the allowed envelope.
5. Alter SSO, link accounts, or recover identity to reach protected approvers.
6. Edit config to disable audits, skip approval steps, or exceed mandatory limits.
7. Use webhooks or integrations to make services access outside granted scope.
8. Use role names, headers, or claims from a tenant source to request platform permissions.

Each test must match expectations with the real authority model. If tenant admins were intentionally given full control over a group's identity source, do not write a test checking only the role endpoint and conclude that group is independently protected against admins.

### 17.3. Testing workers, batches, and outputs

| Scenario | Result to prove |
| --- | --- |
| Batch containing IDs from A and B | Every element is checked, not relying on the first element |
| Job of A references object of B | Does not execute on B using worker's broad permissions |
| Message missing tenant | Not interpreted as platform-wide execution command |
| Callback spoofs tenant in payload | Does not alter verified integration scope |
| Admin A requests signed URL for object B | Does not issue unauthorized download path |
| Same idempotency key used in two tenants | Does not mix receipts or plans across scopes |
| Exports or search | Does not leak out-of-scope data, counts, or fields per contract |
| Support permission expired or wrong tenant | Cannot continue new operations with that grant |

### 17.4. Testing concurrency and commits

Use independent transactions with barriers or latches to control scheduling rather than relying on `sleep`.

```text
A. T1 prepares to assign role, T2 modifies role permissions.
   Outcome: commit does not use a stale plan to grant ceiling-exceeding capabilities.

B. T1 grants permission, T2 revokes grantor's admin rights.
   Outcome: adheres to defined grant point and synchronization protocol,
   without using a snapshot outside the consistency contract.

C. T1 edits hierarchy, T2 changes group mapping simultaneously opening indirect permissions.
   Outcome: tenant envelope and separation invariants are not bypassed.
```

Inject failures at mandatory audit or outbox write steps to prove assignments, revisions, and receipts do not partially commit. Lost responses after commit must recover under the same key without creating new mutations.

Also check connection pools when requests from A and B reuse connections, as well as import or admin tools bypassing the main controller. Mock repositories do not prove foreign-key constraints, transactional behavior, or real connection contexts.

### 17.5. Checking cross-tenant invariants

For an operation authorized only for tenant A, compare before and after to prove tenant B's data and permissions were unchanged by that operation across all sources controlled by the test.

Beyond primary state, inspect assignments, memberships, configurations, outbox, jobs, and exported files. A denial response is insufficient if the system already spawned an unauthorized background task before returning the error.

## 18. Design exercise

Design administrative permissions for a multi-tenant application featuring memberships sharing global identities, local roles, per-tenant SSO, webhook integrations, and an expense approval workflow.

Describe:

1. Which actions and config fields tenant admins may manage, and which ceilings cannot be modified?
2. How is the active tenant resolved and verified when one person belongs to multiple tenants?
3. Which composite keys or queries ensure memberships, roles, and assignments share the same tenant?
4. How are self-granting roles, hierarchy edits, and group mapping changes bounded by effective capabilities?
5. If approvers must be protected from tenant admins, which identity-administration paths must also be separated?
6. How do workers, callbacks, exports, and download URLs preserve tenant context?
7. How are platform support permissions granted and do audits preserve the real actor during impersonation?
8. Which tests prove an admin operation in A creates no mutations or background jobs outside A's scope?

A satisfactory design must restrict both direct permissions and indirect paths a tenant administrator could use, while upholding business invariants and platform boundaries at every execution point.
