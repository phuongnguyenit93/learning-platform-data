# Role mapping

> **Chapter:** Authorization boundary  
> **Module:** SECURITY_AUTHENTICATION_FUNDAMENTALS  
> **Focus:** Translating identity and membership information from identity providers into clearly scoped internal roles, managing permission lifecycles, and maintaining the boundary between authentication and authorization.

## 1. What is role mapping?

**Role mapping** is the process of translating identity attributes, groups, or entitlements from a trusted source into roles that an application uses to make access decisions. The source can be an identity provider (IdP), human resources system, enterprise directory, or internal entitlement system. The target is a business-defined application role, such as Viewer, SupportAgent, BillingOperator, or TenantAdmin.

For example, the IdP authenticates employee Minh and issues a token containing a stable subject along with the group finance-approvers. The payment application has an internal role PaymentApprover. An administrator-approved mapping rule can map that group to that role in Tenant A. When Minh accesses a payment, the application still must verify that Minh holds the role in the right tenant, has permission on the specific payment, and meets any additional approval requirements.

Role mapping does not mean trusting any claim named role in a token. It is a translation policy with clear provenance, scope, versioning, ownership, and lifecycle. If a mapping is wrong, users may be granted excessive privileges even when the sign-in flow is completely valid.

### Learning outcomes

After this lesson, learners can:

- Distinguish identity claim, group membership, entitlement, role, and permission.
- Design mappings from IdP groups/claims to application roles.
- Bind roles to issuer, subject, tenant, and resource.
- Select an appropriate RBAC model and avoid role explosion.
- Prevent privilege escalation via client-supplied claims or headers.
- Manage role assignment, changes, expiration, and revocation.
- Test mappings, tenant isolation, default deny, and separation of duties.

## 2. How do identity claims, groups, roles, and permissions differ?

These concepts are related but cannot substitute for one another.

| Concept | Meaning | Example |
|---|---|---|
| **Identity claim** | Attribute asserted by an issuer about a subject | Subject ID, issuer, verified email, authentication context |
| **Group membership** | Relationship where a subject belongs to a group in a managed system | finance-approvers |
| **Entitlement** | Right or access package granted by a governance system | Access to the Finance application |
| **Role** | Collection of responsibilities/permissions defined in an application or business domain | PaymentApprover |
| **Permission** | Right to perform an action on a resource type or object | payment.approve |
| **Policy** | Rule deciding whether to permit an action in a specific context | Approver cannot self-approve a payment they created |

A claim such as department=finance does not automatically mean the user can approve payments. Department may be HR data, whereas approval authority must be granted through an approved workflow and scope.

Similarly, group membership is not itself a permission. Groups can be used as inputs to mapping, but the application must know which issuer and tenant the group came from, how it is governed, and whether it is still valid.

## 3. Why is role mapping needed?

IdPs typically manage identities and groups at the organizational level. Each application has its own business vocabulary and permission model. Role mapping allows applications to use business-meaningful roles without coupling directly to each IdP's technical group names.

Benefits:

- **Decoupling identity sources from application models:** changing IdPs or restructuring groups does not force every application to rewrite authorization.
- **Using business language:** applications use PaymentApprover instead of having to understand internal group names.
- **Centralized management:** mappings and approvals can be governed in one place.
- **Scoping permissions:** a broad group can be mapped to narrow roles per application.
- **Auditability:** explains why a principal received a given role.
- **Multi-source support:** combines IdP, HR, partner identities, and directly granted policy-governed permissions.

Mapping should not turn every profile attribute into a role. Use only attributes with clear purpose, trusted sources, appropriate freshness, and accountable owners.

## 4. Role mapping flow

A typical flow:

~~~mermaid
flowchart LR
    U["User / Workload"] --> I["Identity Provider"]
    I --> T["Verified identity token / claims"]
    T --> M["Identity and group mapping"]
    M --> R["Application roles"]
    R --> P["Authorization policy"]
    P --> D["Allow / Deny"]
    A["Admin approval / Access governance"] --> M
    H["HR / Directory lifecycle"] --> I
    M --> L["Mapping audit"]
    P --> L
~~~

Steps:

1. The IdP authenticates the subject and issues a token/assertion.
2. The application verifies issuer, signature, audience, lifetime, and profile.
3. The system extracts the stable subject identifier and required groups/entitlements.
4. The mapping engine selects rules matching the application, issuer, tenant, and context.
5. Internal roles are produced or looked up from mapping results.
6. Authorization policies evaluate role, permission, resource, tenant, and extra conditions.
7. Decisions and role provisioning sources are audited.

Role mapping and authorization are two separate steps. Mapping determines which roles a principal holds; authorization decides whether those roles qualify for the specific action.

## 5. Identifying a stable principal before mapping

Roles must be bound to the right principal. Do not use a mutable attribute as the sole identifier.

### Use issuer and subject

In federated tokens, the pair of issuer and subject is generally the basis for identifying an external principal. A subject ID may be unique only within an issuer's scope, so do not omit the issuer when storing links.

Email addresses can change, be reassigned to someone else, or be aliases. Display names are also unstable. Do not automatically merge two principals merely because their email addresses match.

### Mapping to an internal principal

Applications can store a link record:

| Field | Purpose |
|---|---|
| issuer | Identity issuing source |
| subject | Stable identifier supplied by the issuer |
| internal_principal_id | Internal principal |
| tenant_id | Organizational scope if the relationship is tenant-scoped |
| linked_at | Timestamp of link creation |
| link_status | Active, suspended, or revoked |

Linking requires verification and auditing. When a user leaves the organization, an external identity is disabled, or an account is unlinked, roles derived from that link must be evaluated and revoked per policy.

## 6. Mapping groups from IdP to application roles

A mapping rule should explicitly declare its source, conditions, and target role. For example:

| Verified source | Application | Tenant | Target role |
|---|---|---|---|
| IdP Corp, group finance-viewers | Finance Portal | Tenant A | FinanceViewer |
| IdP Corp, group finance-approvers | Payment App | Tenant A | PaymentApprover |
| IdP Partner, entitlement support-tier-1 | Support Console | Partner tenant | SupportAgent |
| Workload issuer, subject invoice-worker | Invoice API | Service scope | InvoiceProcessor |

The group and role names in the table are examples. Real mappings must rely on group IDs or stable identifiers per the IdP contract, not on mutable display names.

### Avoid arbitrary string-based mapping

A rule like "if the group name contains the word admin, grant Admin" is dangerous. An attacker or configuration change could create a similarly named group to trigger privileged roles.

Instead use:

- Issuer allowlists.
- Stable group IDs/identifiers.
- Application/client context.
- Verified tenant or organization IDs.
- Exact-match rules or controlled, reviewed expressions.
- Version and owner for every mapping rule.

Do not use frontend-sent claims or request parameters as sources of group membership.

## 7. RBAC and role design

Role-Based Access Control (RBAC) groups permissions into roles, then assigns roles to principals. RBAC simplifies administration when jobs have relatively stable responsibilities.

For example:

| Role | Illustrative permissions |
|---|---|
| OrderViewer | order.read |
| OrderOperator | order.read, order.update |
| PaymentInitiator | payment.read, payment.create |
| PaymentApprover | payment.read, payment.approve |
| TenantAdmin | tenant.user.manage, tenant.policy.manage |
| SecurityAuditor | audit.read |

Avoid placing every permission into one generic Admin role. Separate user management, configuration, data access, and auditing permissions when risk levels differ.

### Role hierarchy

Some systems allow roles to inherit other roles, such as OrderOperator including OrderViewer. When using hierarchies, understand inherited permissions clearly and avoid cycles.

Role hierarchies should not automatically make every privileged role a parent of ordinary roles. In particular, TenantAdmin should not by default gain access across all tenants or bypass all policies.

### Role explosion

Creating a role for every combination of department, region, tenant, data type, and action causes the number of roles to grow rapidly and become hard to audit.

This can be reduced by:

- Using roles for stable responsibilities.
- Using attributes/context for tenant, resource, location, or sensitivity level.
- Using policy conditions for relationships and business state.
- Creating a new role only when it represents a meaningful, governed responsibility.

## 8. Distinguishing role mapping from ABAC

Attribute-Based Access Control (ABAC) makes permission decisions based on attributes of the subject, resource, action, and environment. Role mapping can be part of a combined RBAC/ABAC model.

For example, Minh holds the PaymentApprover role in Tenant A. That alone is not enough to approve every payment. A policy may require:

- Payment belongs to Tenant A.
- Current status is PendingApproval.
- Minh is not the creator of the payment.
- Amount is below Minh's limit.
- Minh recently completed step-up authentication.
- No risk flags or conflicts of interest exist.

Roles establish general capability; ABAC/policy conditions restrict based on specific context.

### Do not turn claims into final decisions

A claim like department=finance can be an attribute used in policy, but should not automatically grant all financial permissions. An authentication method claim can help determine authentication level, but does not by itself grant business permissions. Every attribute must be interpreted according to issuer definition and application policy.

## 9. Tenant-scoped roles and resource scope

In multi-tenant applications, a principal can be a Viewer in Tenant A, an Approver in Tenant B, and have no access in Tenant C.

Role assignments need scope:

- Global: applies system-wide, reserved only for truly global privileges.
- Tenant: applies within one organization/tenant.
- Resource: applies to a specific project, workspace, account, or object.
- Time-bound: valid only for a bounded time window.

For example, the ProjectAdmin role on Project X must not escalate to TenantAdmin. A user being an admin in one tenant does not make them an admin in another tenant.

### Checking resource ownership

Do not merely check whether the token contains the PaymentApprover role. The service needs to determine which tenant the payment belongs to, whether the role assignment is scoped to that tenant, and whether the action is allowed in the current business state.

Do not trust a tenant ID merely because the client put it in a header or body. Tenant must be verified through membership, trusted tokens/grants, or stored resource relationships.

## 10. Data sources and claim trustworthiness

Every attribute used in mapping needs a clear source and semantics.

| Source | Example | Required controls |
|---|---|---|
| Identity provider | issuer, subject, authentication context | Verify token/assertion, issuer, and audience |
| Enterprise directory | group membership | Authenticate connection, read permissions, and freshness |
| HR system | employment status, department | Data owner, synchronization, and change handling |
| Access governance | approved entitlement | Approval workflow, expiry, and auditing |
| Application database | internal role assignment | Access control, change logs, and reviews |
| Client/browser | form field, URL parameter, custom header | Do not use as a trusted source of permissions |

Not all claims in a token have the same trustworthiness. A validly signed token only proves the issuer issued that content; the application still needs to know whether the issuer has authority to assert that attribute.

### Group overage and omitted claims

Some IdPs omit full group lists from tokens when a user belongs to too many groups. The token may contain an indicator signaling that another directory/API must be queried. Applications must not treat a truncated group list as complete, nor grant default fallback permissions.

If additional queries are needed:

- Use authorized service-to-service APIs and credentials.
- Scope queries to the tenant, subject, and needed groups.
- Handle pagination and partial response errors.
- Do not fail open when membership cannot be retrieved.
- Record timestamps and provenance of the data used.

## 11. Deterministic and safe mapping rules

When multiple rules match, the system needs clear precedence rules. Do not let outcomes depend on arbitrary group ordering in a token or database read order.

### Rule template

A mapping rule may include:

- Rule ID and version.
- Issuer or source system.
- Subject/group/entitlement identifier.
- Target application/client.
- Tenant or scope.
- Target role.
- Additional conditions.
- Validity period.
- Owner and approver.
- Active/suspended/revoked status.

### Conflict handling

- Denied or revoked permissions must follow clear policy precedence.
- Do not allow a broad rule to override an intentional deny rule.
- When source data conflicts or is missing, apply default deny for protected permissions.
- Audit whenever rules change or mapping outcomes differ from before.
- Enforce a review process before activating privileged mappings.

### Default deny

No matching mapping means the principal receives no role through that mapping. Do not grant default roles like UserAdmin or broad Member merely to avoid UX errors. If baseline access is needed, define a narrow default role and assign it intentionally.

## 12. Direct role assignment and access governance

Not every role comes from IdP groups. Some permissions require internal workflows, especially privileged or time-bound roles.

A role-granting workflow should capture:

1. Requester and business justification.
2. Specific resource/tenant and permission.
3. Owner or manager approval.
4. Conflict of interest and separation of duties checks.
5. Expiration or review date.
6. Provisioning source and policy version.
7. Notification to the grantee and owner.
8. Revocation upon expiration, role change, or end of need.

### Just-in-time privilege

For administrative or sensitive operational privileges, temporary roles can be granted when a user requests them, reauthenticates, provides a justification, and gets approved. The role expires automatically after a short duration and all actions are audited.

Do not leave daily-use accounts permanently holding admin privileges simply because occasional support is needed. Use separate accounts/roles or controlled elevation mechanisms.

## 13. Role mapping lifecycle

Role mappings must evolve alongside employee, group, application, and organizational lifecycles.

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Reviewed
    Reviewed --> Active
    Reviewed --> Rejected
    Active --> Suspended
    Active --> Expired
    Active --> Revoked
    Suspended --> Active
    Suspended --> Revoked
    Expired --> [*]
    Revoked --> [*]
    Rejected --> [*]
~~~

### Events to handle

- New hire: create principal and assign roles per workflow.
- Department transfer: review old and new groups/claims and roles.
- Role change: revoke no-longer-needed permissions and grant appropriate ones.
- Employee offboarding: disable principal, sessions, and associated permissions per policy.
- Group renamed or deleted: map by stable identifier and handle invalidated memberships.
- Tenant closed or merged: review roles under the new scope.
- IdP compromised: suspend trust/mappings from the affected issuer and review granted permissions.

### Synchronization and caching

If roles are cached in sessions or tokens, membership changes may not take effect immediately. Design must define:

- Cache TTL and refresh timing.
- Push events when membership changes.
- Mechanisms to invalidate sessions/tokens or require reauthentication.
- Behavior when the directory/IdP is unavailable.
- Maximum duration old permissions may remain effective after revocation.

Do not claim permissions are revoked instantaneously if downstream tokens or caches still hold stale roles.

## 14. Privileged access, separation of duties, and anti-escalation

Role mappings can produce stronger permissions than intended if groups or rules are overly broad.

### Separation of duties

One person should not both create and approve the same transaction when policy requires dual control. Initiator and Approver roles must be separated; a single principal can be barred from holding both roles within the same scope or workflow.

### Common privilege escalation bugs

- Mapping the all-employees group to an Admin role.
- Using group display names instead of immutable group IDs.
- Accepting role claims sent by the browser.
- Merging roles from multiple issuers without distinguishing provenance.
- Failing to scope roles by tenant.
- Failing to revoke roles when a user leaves a group.
- Granting admin roles based on email domain.
- Falling back to broad permissions when directory lookups fail.
- Allowing users to modify role assignments via an API lacking authorization.

### Defensive rules

- Privileged mappings require approval and periodic review.
- Allowlist issuers, group IDs, and target applications.
- Scope roles by tenant/resource.
- Use default deny and explicit deny precedence.
- Apply MFA/step-up for role administration.
- Audit requester, approver, source, and outcome.
- Automatically detect anomalous or ownerless role assignments.

## 15. Mapping example for a payment application

**Context:** An enterprise uses an IdP to manage employees and groups. The Payment App needs Viewer, Initiator, Approver, and Auditor roles. Permissions are tenant-dependent and policy forbids a person from approving a payment they created.

### Design

1. Verify tokens from the enterprise issuer and extract the stable subject.
2. Look up group membership by registered identifier, not display name.
3. Map group payment-readers to PaymentViewer within the assigned tenant.
4. Map group payment-initiators to PaymentInitiator scoped by tenant.
5. Map group payment-approvers to PaymentApprover; this privilege requires access governance approval.
6. Grant PaymentAuditor via a separate workflow with audit-read permission only.
7. Policy verifies tenant, payment status, transaction limit, and that the subject is not the creator.
8. When a user leaves a group or employment status becomes inactive, corresponding roles are revoked.
9. Audits store issuer, subject, group ID, mapping rule/version, role, tenant, and timestamp.

### A concrete request

Minh holds PaymentApprover in Tenant A but created payment PAY-17. Even though role mapping succeeds, policy denies Minh from self-approving the payment she created. Another approver with the proper role, in the same tenant, and satisfying step-up, may proceed.

### What if IdP group claims are missing?

If a token indicates group overage or directory lookup fails, neither assume the user is absent from the group nor grant roles automatically. Apply an indeterminate state per policy, deny sensitive actions, and log an event for resolution.

## 16. Mapping rule example

The JSON example below illustrates a mock rule. This is illustrative configuration data; real systems require schema validation, approval, versioning, and modification access controls.

~~~json
{
  "rule_id": "map-payment-approver-tenant-a",
  "version": 3,
  "source": {
    "issuer": "https://idp.example.org",
    "group_id": "grp-9a31"
  },
  "target": {
    "application": "payment-app",
    "tenant_id": "tenant-a",
    "role": "PaymentApprover"
  },
  "conditions": {
    "principal_status": "active",
    "approval_required": true
  },
  "validity": {
    "not_before": "2026-11-22T00:00:00Z",
    "expires_at": "2027-02-22T00:00:00Z"
  },
  "owner": "access-governance"
}
~~~

Do not treat JSON received from a browser as a trusted rule. Rules must reside in a protected configuration store, be approved, and be applied by a mapping service with appropriate privileges.

## 17. Testing role mapping

Test in authorized environments with simulated principals, issuers, groups, and tenants:

| Case | Expected result |
|---|---|
| Token from non-allowlisted issuer | Do not apply mapping |
| Different subjects sharing an email | Do not automatically merge principals |
| Permitted group ID, right app and tenant | Maps correct role |
| Group display name mimics privileged group with different ID | Privileged role not granted |
| Client sends role=Admin | Ignored; role taken from trusted source |
| User in group but employment inactive | Revoke/deny role per policy |
| User leaves group | Role revoked within defined SLA |
| Group claim has overage | Query trusted source or fail closed |
| Directory lookup times out | Do not grant role from unverified data |
| Mapping rule expired | Do not continue granting role |
| Two conflicting rules | Apply defined precedence and audit |
| No matching rule | Default deny or defined narrow baseline role |
| Role belonging to Tenant A used in Tenant B | Denied |
| ProjectAdmin accesses resource outside project | Denied |
| User self-assigns role via API | Authorization denies |
| Same person creates and approves a payment | Separation of duties denies |
| Temporary admin role granted | Expires automatically and is audited |
| Role revoked while stale token/cache remains | Verify propagation and bounded lifetime |
| IdP compromised | Ability to suspend issuer/mappings and investigate |
| Mapping rule modified without authorization | Change control/audit detects and blocks application |

### Operational metrics

- Number of role assignments by source, tenant, and application.
- Percentage of role assignments with an owner, approver, and expiry/review date.
- Time from group change to role revocation in the application.
- Number of privileged roles granted outside standard workflows.
- Number of mappings rejected due to invalid issuer/group/tenant.
- Number of principals holding roles no longer needed or without an owner.
- Number of cross-tenant authorization attempts blocked.
- Number of mapping conflicts and directory sync errors.

## 18. Role mapping design checklist

- [ ] Distinguish identity claim, group, entitlement, role, permission, and policy.
- [ ] Identify principals using stable issuer and subject.
- [ ] Do not automatically link accounts solely by email.
- [ ] Mappings use issuer allowlists and stable group/entitlement IDs.
- [ ] Every rule has application, tenant/scope, role, owner, version, and validity.
- [ ] Do not trust roles, groups, or tenants sent by browsers/clients.
- [ ] Roles represent responsibilities; permissions represent concrete actions.
- [ ] Combine RBAC with policy conditions/ABAC when needed.
- [ ] Role assignments are scoped globally, by tenant, by resource, or by time.
- [ ] Enforce default deny and clear precedence when rules conflict.
- [ ] Handle group overage and directory lookup failures safely.
- [ ] Have workflows for granting, approving, reviewing, expiring, and revoking roles.
- [ ] HR/IdP/directory sync has SLAs and handles offboarding.
- [ ] Privileged roles require step-up, approval, and auditing.
- [ ] Enforce separation of duties for sensitive workflows.
- [ ] Caches/sessions/tokens have mechanisms to update or revoke stale permissions.
- [ ] Audits explain the source and rule that produced each role.
- [ ] Test spoofing, tenant isolation, stale membership, and privilege escalation.

## Key takeaways

Role mapping translates identity claims, group memberships, or entitlements from verified sources into meaningful application roles. Mappings must bind to issuer, subject, application, tenant, and resource scope; never rely on display names, emails, or client-supplied role headers.

Roles are only an input to authorization. Every service must still verify permissions, resources, tenants, business states, and separation of duties. Govern mappings like policies—with owners, approvals, versions, expiries, audits, and revocation workflows—so identity changes do not turn into unintended privilege escalation.
