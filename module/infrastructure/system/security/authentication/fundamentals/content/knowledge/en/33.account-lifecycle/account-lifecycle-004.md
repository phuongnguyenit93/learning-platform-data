# Role change — Managing role changes in the account lifecycle

> **Chapter:** Account lifecycle  
> **Topic:** Role change

**Role change** is the process of modifying the permissions and responsibilities assigned to an identity within a specific scope, such as promoting a learner to an instructor, appointing an employee as an administrator, or revoking management privileges when someone changes departments. Role changes can expand, reduce, or alter access types; therefore, they are critical security events in the account lifecycle.

A role is not a decorative user profile attribute. It typically represents a set of permissions that can affect data, users, and functions within a tenant or resource. If a role is misassigned, retained too long, or updated only in the UI without synchronizing to sessions, tokens, and APIs, the user can continue accessing resources beyond their current responsibilities.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting role change with authentication, authorization, sessions, tokens, SSO, provisioning, deprovisioning, and recovery. The focus is on controlled role transitions, least privilege, approvals, separation of duties, timely permission revocation, and consistent handling across multi-service systems.

## 1. Learning outcomes

After this lesson, learners will be able to:

1. Distinguish between role, permission, group, membership, and attribute.
2. Scope roles by account, tenant, project, or resource.
3. Design workflows to request, approve, apply, expire, and revoke roles.
4. Apply least privilege, separation of duties, and just-in-time privilege.
5. Handle role changes across RBAC, ABAC, and hybrid models.
6. Synchronize role changes with sessions, access tokens, refresh tokens, caches, and APIs.
7. Prevent privilege escalation, self-approval, stale privileges, and race conditions.
8. Design audits, notifications, rollbacks, and testing for role changes.

## 2. Roles, permissions, and memberships

These concepts frequently appear together but are not interchangeable.

| Concept | Meaning | Example |
| --- | --- | --- |
| **Principal** | Identity making a request | User, service account, workload |
| **Role** | Named collection of defined responsibilities/permissions | Learner, instructor, tenant admin |
| **Permission** | Right to perform an action on a resource type | `course:read`, `grade:publish` |
| **Group** | Collection of principals for management or mapping | Faculty of Science |
| **Membership** | Relationship of a principal belonging to a tenant/project/team | User is a member of School A |
| **Attribute** | Property used in policy decisions | Department, region, employment status |
| **Assignment** | Binding a role to a principal within a scope | User X is instructor at Tenant A |

Roles commonly group permissions to simplify administration. Membership defines which scopes a user belongs to; role assignment defines their responsibilities within that scope. A single person can be an instructor at School A, a learner at School B, and have no access at School C.

### 2.1. A role is not an identity

A role does not prove who the user is. Authentication verifies the principal; authorization evaluates whether the principal is permitted to perform an action. A user claiming "I am an instructor" in a form is never enough to grant the `instructor` role.

### 2.2. A role is not a single permission

A role can encompass multiple permissions and evolve across policy versions. APIs should never trust a role name submitted directly by the client. The server must load assignments from an authoritative source and compute effective permissions according to policy.

## 3. Why is a role change a security event?

Role changes can substantially alter access capabilities:

- A learner is promoted to instructor and gains access to view gradebooks;
- An employee is appointed tenant administrator;
- An administrator transfers to another department and must lose prior permissions;
- A contractor completes a contract and has membership revoked;
- An employee resigns while sessions or API keys still remain;
- A user is downgraded while an old access token still carries the higher role.

Mistakes can cause data exposure, unauthorized modification, fraud, separation-of-duties violations, or loss of system control.

### 3.1. Privilege escalation and privilege reduction

Increasing privileges generally requires stronger approvals and authentication because it expands action capabilities. Reducing or revoking privileges typically needs rapid application, especially upon job changes, organizational departure, or security incidents.

However, privilege reduction also requires assessing business impact: it might disrupt an ongoing workflow or prevent a user from finishing assigned duties. The solution is handover planning and time-bound revocation, rather than leaving old privileges indefinitely.

## 4. Role change model in the account lifecycle

Role assignments have their own lifecycle, not necessarily identical to the account lifecycle.

~~~mermaid
stateDiagram-v2
    [*] --> Requested: Submit role request
    Requested --> PendingApproval: Validate conditions
    PendingApproval --> Approved: Authorized approver approves
    PendingApproval --> Rejected: Reject
    Approved --> Scheduled: Future effective date
    Approved --> Active: Apply immediately
    Scheduled --> Active: Effective time reached
    Active --> Suspended: Suspend
    Active --> Expired: Expire
    Active --> Revoked: Revoke
    Suspended --> Active: Approved restoration
    Rejected --> [*]
    Expired --> [*]
    Revoked --> [*]
~~~

These states form a conceptual model. A system may represent them with `assigned_at`, `effective_from`, `expires_at`, `revoked_at`, `approval_status`, and `version` rather than an enum.

### 4.1. Role assignment record

An assignment should capture at minimum:

- Principal/user reference;
- Tenant/project/resource scope;
- Role ID and role version if applicable;
- Requester, approver, and granting source;
- Business justification;
- Effective start and expiration timestamps;
- Active/suspended/revoked status;
- Modification timestamp and correlation/audit reference.

Never store role assignments solely inside profile JSON or browser local storage. The authoritative source must reside server-side and be auditable.

## 5. Role scopes and multi-tenancy

Roles can apply at multiple scopes. Without explicit scope binding, a role in one organization can inadvertently affect another.

### 5.1. Common scopes

- **Global:** permissions across the entire system; must be tightly restricted.
- **Tenant:** permissions within a single organization/school/enterprise.
- **Project/team:** permissions within a project or team.
- **Resource-specific:** permissions on a specific class, record, or resource.
- **Environment:** permissions in development, staging, or production.

### 5.2. Example

An instructor belonging to two schools:

~~~text
Principal: usr_417

Tenant A:
  membership: active
  role: instructor
  permissions: course:read, grade:write

Tenant B:
  membership: active
  role: learner
  permissions: course:read, assignment:submit

Tenant C:
  membership: none
  effective permissions: none
~~~

The `instructor` role in Tenant A must never grant `grade:write` in Tenant B. Every request must resolve tenant/resource from trusted context and check current membership.

### 5.3. Never trust tenant ID from the client

Clients can send a tenant ID in a URL or request body, but that is only a scope request. The server must verify that the principal holds valid membership and assignment in that tenant. Never use a client-supplied tenant ID as grounds for granting a role.

## 6. RBAC, ABAC, and role changes

### 6.1. Role-Based Access Control (RBAC)

RBAC assigns permissions to roles, then assigns roles to users within a scope.

~~~mermaid
flowchart LR
    U["Principal"] --> A["Role assignment"]
    A --> R["Role"]
    R --> P["Permissions"]
    P --> D["Authorization decision"]
    D --> X["Resource/action"]
~~~

On a role change, the system updates the assignment. Subsequent APIs recompute permissions from the active role. RBAC is easy to administer when responsibilities are stable, though excessive roles or unrelated bundled permissions can cause role explosion and excessive privilege.

### 6.2. Attribute-Based Access Control (ABAC)

ABAC evaluates attributes of the principal, resource, action, and environment. For example, an instructor may only edit grades when:

- Active membership exists in the tenant;
- Department matches;
- Assigned to the class;
- Resource belongs to the current term;
- Account is not suspended.

A role change can update an attribute like `department` or `employment_status`; authorization decisions adapt via policy without necessarily creating new roles.

### 6.3. Hybrid models

Many systems use roles to define baseline permission groups and attributes to constrain scope. For example, the `instructor` role carries `grade:write`, while ABAC restricts edits to assigned classes. A role change must never bypass resource-level conditions.

## 7. Principle of least privilege

Users should only hold the permissions required for their current tasks, within the necessary scope and timeframe.

Apply least privilege when:

- Creating new roles;
- Elevating privileges;
- Transferring departments or tenants;
- Granting temporary access;
- Granting support/admin privileges;
- Integrating service accounts or workloads.

### 7.1. Do not grant a broad role to solve a narrow task

If a user only needs to view one report, grant `report:read` on that specific resource instead of `tenant admin`. If someone needs to assist one class, grant assignment for that class rather than school-wide instructor permissions.

### 7.2. Split roles by responsibility

Avoid "super user" roles bundling too many rights. Consider separating:

- User administrator;
- Billing administrator;
- Course administrator;
- Security auditor;
- Support operator.

These roles hold distinct scopes and permissions. When a task requires coordinating multiple roles, enforce separation of duties and appropriate approvals.

## 8. Separation of duties and approvals

A requester must not self-approve high-impact permissions. Separate requester, approver, and operator roles based on risk.

### 8.1. Approval workflow

1. User or manager submits a request specifying role, scope, duration, and justification.
2. Policy engine checks eligibility, conflicts, and privilege level.
3. Authorized approver approves or rejects.
4. System applies assignment at the effective time.
5. Audit event and notifications are sent to stakeholders.
6. Monitor expirations and conduct periodic reviews.

### 8.2. Approvers must hold authority

Approvers must be determined by tenant, role type, and scope. A manager may approve permissions within their team but lacks authority to grant global administrator access. Never rely solely on an email or title self-declared by the requester.

### 8.3. Dual control

For highly sensitive permissions, require two independent approvals. Both approvals must bind to the same request/version, and a single person must not use multiple identities to self-approve. Enforce conflict-of-interest checks and audits.

### 8.4. Approvals do not replace authorization

Approval authorizes creating an assignment; every runtime request still requires authorization. An approved role does not mean every action is permitted across all resources or after membership changes.

## 9. Just-in-time privilege and temporary roles

Some tasks require elevated privileges briefly. Instead of keeping standing admin roles, systems can grant just-in-time (JIT) privilege.

### 9.1. JIT workflow

- User holds a baseline account and meets eligibility;
- Submits a temporary role request with purpose;
- Performs step-up authentication using an appropriate method;
- Approver approves if policy requires;
- System grants an assignment with `expires_at`;
- Privileges automatically expire and are revoked at the authoritative source;
- All actions during elevation are audited.

### 9.2. Duration constraints

Never create temporary roles while omitting `expires_at`. Duration must be enforced server-side per policy, not chosen arbitrarily by the client. Users can be required to request renewal and obtain fresh approval.

### 9.3. Step-up at activation

Requesting temporary admin access typically requires reauthentication or phishing-resistant MFA. The step-up proof must bind to the specific role request and transaction; never reuse a step-up proof from another action.

### 9.4. Do not confuse JIT with JEA

Just-in-Time privilege grants rights for a bounded window. Just Enough Administration/privilege restricts the exact actions allowed. Both ideas can combine: grant temporary rights while limiting them to a specific action set.

## 10. Role sources and provisioning

Role assignments can originate from multiple sources:

- In-app administrators;
- HR or student information systems;
- Identity Providers via group/role claims;
- SCIM provisioning;
- Approval workflows;
- Controlled policy engines or automation.

### 10.1. Choosing the authoritative source

Each role type must have a known authoritative source. For example, employee status is managed by HR; student membership by the school; in-product admin rights may be approved by the tenant owner.

Never let multiple sources overwrite each other without clear precedence. If an IdP sends group claims while app admins also edit roles, define which roles are IdP-managed and which are local assignments.

### 10.2. Mapping groups to roles

Group claims from an IdP must pass through an allowlisted mapping per issuer and tenant. Do not automatically treat any group named "admin" as administrative rights. Verify:

- Trusted issuer;
- Exact subject;
- Group claim belongs to the right tenant;
- Mapping is governed and audited;
- Claim is fresh and verified;
- Deprovisioning propagates to the application.

### 10.3. SCIM and synchronization

SCIM can update user/group memberships, but applications must handle lost, duplicate, or out-of-order events. Implement idempotency, versions/ETags where applicable, periodic reconciliation, and deactivation handling. Do not rely solely on the last sync if sensitive permissions require rapid revocation.

## 11. Role changes and sessions/tokens

This is one of the easiest areas to overlook. A role changes in the database, yet old sessions or tokens may continue carrying prior privileges.

### 11.1. Roles in JWTs

If an access token embeds roles/permissions at issuance time, the token retains old claims until expiration. APIs checking only signature and `exp` may continue permitting revoked rights.

Options:

- Short access token TTLs;
- Checking authorization state/version in APIs;
- Token introspection;
- Denylists/revocation for tokens or sessions requiring revocation;
- Omitting granular permissions from tokens when immediate updates are required;
- Using claims as hints while querying current policy for sensitive actions.

### 11.2. Session versions

Store `authorization_version` or `role_version` on the principal/tenant. On role change, increment the version; requests compare session/token version against current version. On mismatch, require refresh/re-auth or reject and rebuild context.

This only works if APIs actually verify the version and cache invalidation meets the required SLA. Self-contained JWTs do not automatically know a role changed.

### 11.3. Refresh tokens

Refresh tokens can keep minting new access tokens. When revoking rights or deprovisioning an account, revoke the refresh token family/session per policy. If the authorization server keeps issuing tokens with stale claims, the role change is not fully enforced.

### 11.4. Existing sessions

For privilege reduction or compromise, revoke relevant sessions or force session refresh. For minor changes, authorization context can update on the next request. The choice depends on risk level and consistency requirements.

## 12. Timely revocation in distributed systems

Roles may be cached across many API instances, services, or regions. Upon revocation, all of them must receive the updated state.

### 12.1. Mechanisms

- Reading assignments from a shared database/authorization service;
- Publishing domain events with outbox/retry;
- Invalidating caches by principal/tenant/role version;
- Using token introspection or a policy decision point;
- Setting short cache TTLs aligned with revocation needs;
- Periodic reconciliation to catch missed events.

### 12.2. Defining revocation SLAs

Never claim permissions are revoked instantaneously if caches can hold stale data for minutes. Define:

- Maximum time for a role change to reach APIs;
- Which actions require online checks;
- Which caches may tolerate staleness;
- What happens if the event bus or authorization service fails;
- How the SLA is proven with metrics and tests.

### 12.3. Fail closed for sensitive actions

If current permissions cannot be verified for a high-impact action, policy can deny or require retry instead of trusting indefinitely stale caches. Low-risk actions may use degraded mode if accepted by the organization.

## 13. Role changes during department or tenant transfers

Changing positions typically requires both granting new permissions and revoking old ones. Adding new roles while forgetting to remove old ones is a common cause of privilege accumulation.

### 13.1. Department transfer

1. HR source records the department/employment change.
2. Policy identifies old roles to revoke and new roles eligible for grant.
3. Manager/owner approves if required.
4. Memberships and assignments update on the effective date.
5. Sessions/tokens/caches are updated or revoked.
6. Owned resources, data, and tasks are handed over.
7. Audits and notifications are recorded.

### 13.2. Tenant transfer

A user transferring from School A to School B does not mean School A membership automatically becomes School B membership. The two tenants have distinct policies and authoritative sources. Require:

- Revoking assignment A as of the effective date;
- Verifying eligibility at B;
- Granting membership/role B upon approval;
- Reviewing data and resource ownership;
- Blocking session A from continuing to access tenant A resources once permissions are revoked.

### 13.3. Resignation or contract end

Deprovisioning must address accounts, memberships, roles, sessions, refresh tokens, API keys, certificates, and linked identities. Simply marking a user inactive while tokens or service credentials remain valid leaves permissions intact.

## 14. Role conflicts and toxic combinations

Certain permission combinations create conflicts, even when each role alone is valid.

Examples:

- Someone creating a vendor who can also approve payments;
- Someone managing grades who can also edit audit logs;
- Someone creating admin accounts who can also approve admin roles;
- Someone deploying production changes who can also approve those deployments;
- Someone authorized to export data who also manages monitoring policies.

### 14.1. Conflict matrix

Organizations can define roles/actions that must never be assigned simultaneously to the same principal within the same scope. When a new role is requested, policy checks current assignments and inherited permissions.

### 14.2. Mitigation

If business operations require an exception:

- Require independent approval;
- Impose a time limit;
- Mandate step-up authentication;
- Increase auditing/monitoring;
- Enforce dual control at commit time;
- Conduct periodic reviews and automatic expiration.

Do not check role names alone. Two differently named roles may contain overlapping permissions creating an action-level conflict.

## 15. Role hierarchy and inherited permissions

Role hierarchies allow higher roles to inherit permissions from lower roles. This is convenient but can cause unintended privilege expansion.

~~~mermaid
flowchart BT
    L["Learner"] --> I["Instructor"]
    I --> C["Course administrator"]
    C --> T["Tenant administrator"]
~~~

This diagram illustrates a simple inheritance model, not a mandatory design. If a role hierarchy exists, ensure:

- Inherited permissions are explicitly defined;
- Cycles or ambiguous relationships are prevented;
- Effective permissions—not just direct roles—are checked;
- Conflicts are analyzed across inherited permissions too;
- Parent or child role changes are audited;
- Privilege reduction and revocation are tested after hierarchy updates.

Never assume a role named "admin" inherits every permission automatically; policy must define it explicitly.

## 16. Role changes and SSO/federation

In SSO, roles may be mapped from groups/claims issued by an IdP or managed locally at the RP.

### 16.1. Claims are not unconditional authorization

The RP must verify issuer, audience, signature, expiration, and subject of the token/assertion before reading claims. Groups/roles must then be mapped by tenant and allowlist. Never trust group claims sent directly by the client.

### 16.2. Stale claims in sessions

An ID or access token issued before a role change may hold stale group claims. The RP must determine when to re-check membership/role at the authoritative source. For sensitive actions, do not rely solely on long-lived tokens.

### 16.3. SCIM deprovisioning

If the IdP sends a SCIM update removing a user from a group, the RP must update assignments and revoke sessions/tokens per SLA. Delayed or dropped events must be caught via reconciliation.

## 17. Secure role change workflow

~~~mermaid
sequenceDiagram
    participant U as Requester
    participant P as Policy engine
    participant A as Approver
    participant R as Role service
    participant E as Event bus
    participant API as Application APIs
    U->>P: Request role + scope + duration
    P->>P: Check eligibility, conflicts, and least privilege
    P-->>A: Request approval if needed
    A-->>P: Approve / reject
    P->>R: Validated decision
    R->>R: Update assignment atomically + version
    R->>E: Publish role-changed event via outbox
    E->>API: Invalidate cache / refresh authorization state
    API->>API: Enforce current role on next request
    R-->>U: Result and effective time
~~~

### 17.1. Pre-change checks

- Is the requester allowed to request this role?
- Does the approver hold authority in this scope?
- Is the principal active and eligible?
- Does the role conflict with current assignments?
- Are scope and duration valid?
- Is step-up or dual approval required?
- Is an authoritative source managing this assignment?

### 17.2. Atomic updates

Updates to assignment, version, and audit reference must be consistent. If a transfer removes an old role and adds a new one, use a transaction or state transition to prevent intermediate windows with wrong permissions.

### 17.3. Event delivery

If the database commits but event publishing fails, caches can retain the old role. Use a transactional outbox or durable retry mechanism. Consumers must be idempotent and handle out-of-order events using versions.

## 18. Pseudocode to validate and apply a role change

~~~text
request_role_change(request):
    require requester_is_authenticated(request.actor)
    require account_is_active(request.subject)
    require scope_is_valid(request.tenant, request.scope)

    policy = load_role_policy(request.role, request.scope)
    require requester_may_request(policy, request.actor)
    require subject_is_eligible(policy, request.subject)
    require no_unmitigated_role_conflict(request.subject, request.role)
    require requested_duration_within_policy(request.duration)

    if policy.requires_step_up:
        require verified_step_up_for_purpose(request.actor, ROLE_CHANGE)

    approval = evaluate_approval_requirements(policy, request)
    if approval.required:
        require independent_approval_from_authorized_approver(approval)

    begin transaction
    lock_role_assignments(request.subject, request.scope)
    recheck_current_version_and_conflicts()
    apply_assignment_transition(request)
    increment_authorization_version(request.subject, request.scope)
    write_audit_event_without_secrets(request)
    write_outbox_event("ROLE_CHANGED", request)
    commit

    notify_affected_parties()
    return effective_date_and_assignment_status()
~~~

This pseudocode illustrates responsibilities. Implementations must handle optimistic/pessimistic locking, unique constraints, idempotency, approval expiration, event retries, and rollbacks. Never execute external side effects before the transaction commits successfully.

## 19. Testing role changes

Test in staging with simulated principals, tenants, roles, and resources.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Valid grant | Authorized approver grants role in tenant | Assignment created with exact scope |
| Unauthorized approver | Approver lacks authority | Reject |
| Self approval | Requester self-approves sensitive role | Reject per separation of duties |
| Least privilege | User only needs permission on one resource | Do not grant broader role |
| Tenant isolation | Tenant A role used to access Tenant B | Authorization `DENY` |
| Role conflict | Assigning a toxic combination | Reject or require mitigation |
| Temporary role | Role with valid `expires_at` | Automatically expires and revokes |
| Expired request | Approval expires before application | No assignment created |
| Concurrent grant | Two requests update role/version together | No duplicate or policy-violating assignment |
| Concurrent revoke | Revocation happens while an API request is in flight | Check permissions at commit point |
| JWT stale claim | Access token contains old role | API blocks via version/introspection/policy |
| Refresh token | Refresh after role revocation | New token does not carry old permissions |
| Cache invalidation | Role change event reaches API instances | Caches update within SLA |
| Event loss | Publish fails after DB commit | Outbox/retry guarantees event delivery |
| Out-of-order event | Old version event arrives after newer event | Consumer ignores stale version |
| SCIM update | IdP removes group membership | Assignment updates per mapping |
| User deprovision | Employee leaves organization | Sessions/tokens/keys/memberships handled |
| Hierarchy change | Parent role permissions change | Effective permissions recomputed |
| Session context | User downgraded while session active | Next requests drop old privileges within SLA |
| Audit | Role elevated/reduced/revoked | Records actor, approver, reason, scope, timestamp |
| Logging | Debug enabled | Never logs tokens, passwords, or secrets |

### 19.1. Security invariants

- Users cannot self-assign or self-approve sensitive roles;
- Every assignment has explicit scope and granting source;
- Effective permissions never exceed current policy;
- Role changes propagate to APIs/sessions/tokens within SLA;
- Privilege reductions are not retained indefinitely in caches or tokens;
- Temporary roles have expirations and revocation mechanisms;
- Deprovisioning addresses related credentials and sessions;
- Audits suffice to trace requester, approver, actor, and change.

## 20. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing client-sent roles | Users self-elevate privileges | Server-side assignment and policy |
| Roles without tenant scope | Permissions leak across organizations | Explicit scope and per-request checks |
| Adding new roles without removing old ones | Privilege accumulation | Transfers with revocation and reviews |
| No independent approval | Self-approval / insider abuse | Separation of duties and dual control |
| Standing admin roles | Larger blast radius upon compromise | JIT, expiry, and least privilege |
| JWT retains old roles | Revoked permissions stay usable | TTL/version/introspection/revocation |
| No cache invalidation | APIs keep using stale permissions | Events/outbox, TTL, and SLA |
| Trusting group claims directly | Mis-scoped IdP claims over-privilege users | Issuer/tenant mapping allowlist |
| Ignoring role conflicts | One user controls both create and approve | Conflict matrix and mitigation |
| Tenant transfer keeps old tenant access | Access to data after leaving org | Deprovision membership and sessions |
| Non-idempotent events | Duplicates or reversed state | Versioning and idempotent consumers |
| Ignoring role hierarchy | Unexpected inherited permissions | Effective permission analysis |

## 21. Production checklist

1. **Role model:** Are role, permission, group, attribute, and membership separately defined?
2. **Scope:** Are assignments explicitly bound to global/tenant/project/resource?
3. **Source of authority:** Which person or system is authorized to grant each role?
4. **Eligibility:** Are role assignment preconditions checked server-side?
5. **Least privilege:** Are only necessary permissions and scopes granted?
6. **Approval:** Are requester, approver, and operator separated by risk?
7. **Conflict:** Is there a conflict matrix checking inherited permissions too?
8. **JIT:** Do privileged rights have expiration, purpose, and step-up?
9. **Lifecycle:** Do effective date, expiry, suspension, revocation, and transfer have clear semantics?
10. **Tenant:** Can a role from one tenant be used in another tenant?
11. **Session/token:** Do role changes affect sessions, access tokens, refresh tokens, and APIs within SLA?
12. **Consistency:** Do cache invalidation, event outbox, retries, and reconciliation work?
13. **Federation:** Are group/role claims verified and mapped per issuer/tenant?
14. **Deprovision:** Upon leaving the org, are memberships, credentials, sessions, and keys revoked?
15. **Audit:** Are requester, approver, reason, scope, old/new assignment, version, and timestamp recorded?
16. **Notification:** Do affected parties receive appropriate alerts without leaking secrets?
17. **Testing:** Have self-approval, privilege escalation, stale tokens, races, event loss, and cross-tenant access been tested?

## 22. Case study exercise

An instructor transfers from School A to School B. The system only adds the `instructor` role at School B while keeping the old assignment at School A. JWT access tokens list roles and have a 12-hour lifetime. APIs verify only signature and `exp`. Users can submit `role` in the request body to update their profile. Managers can request and self-approve tenant admin privileges.

**Tasks:**

1. Identify at least **eight risks** across tenant transfer, privilege accumulation, token staleness, and approvals.
2. Design a role/tenant transfer workflow with effective date, revocation, and approval.
3. Propose how to make role changes take effect at APIs before old JWTs expire.
4. Define how to validate role claims and memberships from IdP/SCIM.
5. Design separation of duties for tenant admin and a JIT privilege plan.
6. Write tests for cross-tenant access, stale JWTs, concurrent role changes, and event delivery failures.

**Reference guidance:** assignments must carry tenant scope; tenant transfer must revoke old roles; APIs need authorization versions, introspection, or live policy checks; never trust roles from body; independent approver; admin roles use JIT/expiry and audits.

## 23. Takeaways

- **Role change** is an account-lifecycle permission transition requiring explicit scope, granting source, duration, and audit.
- Role, permission, group, membership, and attribute are distinct concepts; authentication never grants roles by itself.
- Least privilege, separation of duties, and approvals prevent over-provisioning and self-approval.
- Temporary roles should use JIT privilege, step-up, expiration, and automatic revocation.
- Role changes must synchronize with sessions, access tokens, refresh tokens, caches, and APIs; old JWTs can retain revoked permissions.
- Department/tenant transfers require both granting new permissions and revoking old ones; avoid privilege accumulation.
- SSO/SCIM claims must be verified and mapped per issuer/tenant; deprovisioning must handle sessions and credentials.
- Every permission change requires auditing, appropriate notifications, race-condition testing, and revocation SLAs.

A role change is secure when the organization can clearly answer **who may request, who may approve, which permissions are granted in which scope, how long they remain valid, and how quickly the system revokes old permissions**. Managing assignments consistently keeps identities aligned with current responsibilities rather than accumulating privileges from past roles.
