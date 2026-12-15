# RBAC: Role-Based Access Control

## 1. Purpose and scope

**RBAC (Role-Based Access Control)** is an access control model in which permissions are attached to roles, and subjects are assigned appropriate roles. Instead of granting individual permissions one by one to each person, an organization describes meaningful groups of responsibilities and manages who takes on those responsibilities.

In the **Authorization requirements** chapter, learning RBAC must go beyond creating a users table and a roles table. The goal is to specify:

- Which roles are permitted to perform which actions.
- Which tenants, resources, and timeframes permissions apply to.
- Who is allowed to grant, edit, and revoke roles, and under which workflow.
- Which constraints must continue to hold when one person holds multiple roles.
- Where the system enforces decisions and how it behaves when permissions cannot be determined.
- How to verify that effective permissions match requirements and risks.

This lesson links RBAC to security requirements specification goals: turning risks into mandatory, well-scoped, measurable behaviors backed by verification evidence. Timing values and business data in the examples are illustrative assumptions, not universal thresholds.

## 2. Distinguishing authentication, roles, and authorization decisions

**Authentication** identifies the interacting subject and verifies identity evidence. **Authorization** decides whether that subject is permitted to perform an action on a specific resource in the current context.

A valid token or unexpired login session does not mean the user is permitted to call every function.

Example:

```text
Subject: employee U
Role: purchase requester
Action: purchase_request.submit
Resource: purchase request P
Context: tenant A, current session, request state
```

To allow the action, the system may need to confirm simultaneously:

1. U is authenticated and the account is still permitted to operate.
2. U's role has permission to submit requests.
3. That role is effective in tenant A.
4. P actually belongs to tenant A.
5. U satisfies business conditions associated with P.
6. No security constraints are violated.

A role name answers only part of the problem. Conditions like “only edit requests created by self” or “cannot approve own requests” must be described separately, because they depend on resource attributes or relationships.

### 2.1. Core concepts

| Concept | Meaning | Example |
|---|---|---|
| Subject | User or service identity performing an action | Employee, report processing worker |
| Role | Named group of responsibilities | Requester, approver |
| Action | Business operation requiring control | Create, submit, approve, export data |
| Resource | Object being read or modified | Purchase request, report, configuration |
| Permission | Allowing an action on a type or set of resources per specification | `purchase_request.approve` |
| Role assignment | Linking a subject to a role and effective scope | U is an approver in tenant A |
| Session | Interaction context of the subject | Web session, admin tool session |
| Constraint | Condition limiting assignment, activation, or use of permissions | Cannot self-approve created requests |

Permission names should tie to business actions with stable meanings. Names like `button_17_visible` or `page_3_access` poorly describe real operations, especially when the same function appears via APIs or background tasks.

## 3. Basic RBAC model

Simple notation:

- `U`: set of subjects.
- `R`: set of roles.
- `P`: set of permissions.
- `UA`: assignment relation mapping subjects to roles.
- `PA`: assignment relation mapping permissions to roles.
- `S`: set of sessions, if the system supports per-session role activation semantics.

In the basic model without hierarchy, permissions come from roles currently active for the subject. Some systems use all assigned roles immediately; others allow the subject to activate only a subset within a session. Specifications must pick the interpretation explicitly.

```text
Subject
    → Assigned and currently valid roles
    → Activated roles, if applicable
    → Permissions of those roles
    → Scope and constraint checks
    → Allow or deny decision
```

With the default choice being the union of allow permissions:

```text
CandidatePermissions(subject, session)
    = Union of permissions of valid roles in session
```

Candidate permissions are not yet sufficient to execute an action. The final decision still must check tenant, resource, expiration, and applicable constraints.

### 3.1. Do not infer permission levels from names or ordering

A list of roles `USER`, `MANAGER`, `ADMIN` does not automatically create the semantics:

```text
ADMIN > MANAGER > USER
```

Exact inheritance relationships, if any, must be specified. “Higher in the org chart” also does not automatically mean “permitted to read all subordinates' data.”

For example, a membership admin may be granted permission to manage membership without being permitted to read payroll data. Separating these responsibilities limits blast radius if an admin account is abused.

### 3.2. Direct permission grants and exceptions

A system may support both RBAC and direct user permission grants. However, if the requirement is to manage access via roles, direct grants must be forbidden or managed as scoped exceptions with an owner and expiration.

If direct grants are skipped during review, the role matrix may look right while users actually hold permissions beyond the matrix.

## 4. Designing the role and permission catalog

### 4.1. Start from actions and business risks

The design process can follow this sequence:

1. Inventory assets and operations needing control.
2. Distinguish read, create, edit, state-transition, data export, and administrative permissions.
3. Identify which responsibility needs to perform each operation.
4. Group permissions into meaningful roles.
5. Check least privilege and dangerous combinations of duties.
6. Define scope and assignment workflows for each role.
7. Write acceptance criteria and test matrices.

For instance, permission to view a request does not automatically include downloading all attachments or exporting the entire list of requests. Actions with different impacts must be evaluated separately.

### 4.2. Example permission catalog

| Permission code | Meaning |
|---|---|
| `purchase_request.read` | Read requests within granted scope |
| `purchase_request.create` | Create requests |
| `purchase_request.edit_draft` | Edit requests in draft status per conditions |
| `purchase_request.submit` | Submit requests into the approval workflow |
| `purchase_request.approve` | Approve requests per business constraints |
| `purchase_request.export` | Export request sets within granted scope |
| `membership.manage` | Perform permitted membership operations |
| `role_binding.propose` | Propose granting or revoking roles |
| `role_binding.review` | Review proposed role changes |

These codes describe actions. Data scope and conditions for each action must be defined further. Do not implicitly assume holding `read` means reading the entire tenant.

### 4.3. Role and permission matrix

| Role | Read | Create/edit draft/submit | Approve | Export | Manage members | Propose role change | Review role change |
|---|---:|---:|---:|---:|---:|---:|---:|
| READER | Yes | No | No | No | No | No | No |
| REQUESTER | Yes | Yes, conditionally | No | No | No | No | No |
| APPROVER | Yes | No | Yes, conditionally | No | No | No | No |
| REPORT_EXPORTER | Yes | No | No | Yes, conditionally | No | No | No |
| ACCESS_ADMIN | No | No | No | No | Yes, within scope | Yes | No |
| ACCESS_REVIEWER | No | No | No | No | No | No | Yes |

The matrix is a design example, not yet a complete policy. For instance, REQUESTER may only edit drafts they own; APPROVER may only approve requests matching tenant and business conditions.

Explicitly writing “No” helps uncover unconscious assumptions that access admins always have all business permissions. If admins need to read data for support, there must be a dedicated permission and proper workflow.

## 5. Permission scope: tenant, resource, and time

### 5.1. A role assignment must have context

A role binding model can include:

```text
RoleBinding
  subjectId
  roleId
  tenantId
  scopeType
  scopeId
  validFrom
  expiresAt
  state
  approvedBy
  version
```

These fields are an illustrative model. Not every project needs all of them, yet every scope dimension affecting decisions must be explicitly represented and checked.

**RBAC-SCOPE-01 — Scoped role assignment**

> A role granted within one tenant must only create permissions inside that tenant. The system must verify the resource's tenant from a trusted source and match it against active role bindings, rather than relying solely on a caller-supplied `tenantId`.

Users can select a tenant in the UI, but that selection is an input requiring verification. It does not prove the user holds membership or roles in the chosen tenant.

### 5.2. Functional permissions vs. object permissions

Two different questions:

- Does the subject have permission to call the approval function?
- Does the subject have permission to approve this specific request?

**RBAC-OBJECT-01 — Checking on a specific resource**

> For every operation on an object, the system must simultaneously check action permission and object scope. Knowing an object ID or being able to send a URL must not be treated as evidence of access rights.

For lists, searches, aggregations, attachments, and exports, scope must also be applied. Never protect only the detail-fetch API while the list API still returns out-of-scope data.

### 5.3. Avoiding role explosion

If you create roles like `APPROVER_TENANT_A_DEPT_1_LIMIT_10M` and repeat across every combination, the catalog can grow rapidly and become hard to review.

A more manageable choice is keeping roles with stable meanings, binding them to clear scopes, and using attribute constraints when needed. When decisions depend on department, transaction value, or ownership relationships, the real model is combining RBAC with other conditions.

State that honestly in the design. You cannot prove all object controls merely by having a `role` column.

## 6. Role hierarchy and inheritance

Role hierarchy allows one role to inherit permissions from another role. Example:

```mermaid
flowchart TD
    Q[REQUESTER] -->|Inherits permissions| R[READER]
    A[APPROVER] -->|Inherits permissions| R
    E[REPORT_EXPORTER] -->|Inherits permissions| R
```

In this example, REQUESTER inherits read permission from READER; APPROVER also inherits READER. REQUESTER and APPROVER do not inherit from each other.

**RBAC-HIERARCHY-01 — Explicit acyclic inheritance relationships**

> The system must define inheritance direction, compute effective permissions across the entire inheritance graph, and reject changes creating cycles. Least-privilege and conflict checks must evaluate effective permissions, not only directly assigned permissions.

Cases to consider:

- A parent role gains a permission, causing all inheriting roles to gain that permission.
- A composite role indirectly receives both sets of separated duties.
- A tenant-scoped role inherits a permission lacking tenant constraints.
- A role name or ID change causes runtime enforcement to diverge from documentation.

Because changing one node can affect many subjects, modifying inheritance relationships is a security policy change. Determine affected users and permissions before applying.

Avoid creating a “top-level” role holding all permissions just to simplify hierarchy. If emergency or platform admin permissions are genuinely needed, state their scope and constraints separately.

## 7. Separation of duties and limiting aggregated permissions

### 7.1. Static separation

**Static Separation of Duty (SSD)** restricts the same subject from being assigned conflicting roles.

For example, ACCESS_ADMIN proposes role changes while ACCESS_REVIEWER reviews those proposals. The design can forbid one person from simultaneously holding both roles in the same tenant.

**RBAC-SSD-01 — Preventing conflicting role combinations**

> The system must reject assignments that give a subject conflicting roles within the same defined scope. Checks must cover direct grants, inherited roles, identity groups, and all supported provisioning paths.

If the constraint applies per tenant, someone who is ACCESS_ADMIN in tenant A is not necessarily forbidden from being ACCESS_REVIEWER in tenant B. That scope must be decided by risk model, not inferred from the constraint's name.

### 7.2. Dynamic separation per session

**Dynamic Separation of Duty (DSD)** restricts which roles may be activated simultaneously within a session.

For example, someone is assigned both operator and auditor roles, yet may activate only one of the two in the same session.

**RBAC-DSD-01 — Controlled role activation**

> If per-session role activation is supported, the system must verify that activated roles belong to currently valid assigned roles and reject activation combinations violating dynamic constraints.

Not every system needs a role activation mechanism. If none exists, do not use the phrase “switching roles in the UI” as if it reduced server-side permissions. The system must genuinely constrain effective permissions of the session or request.

### 7.3. No self-approval is an object- and history-based constraint

The rule:

> Request creators must not approve their own requests.

is not guaranteed merely by forbidding simultaneous activation of REQUESTER and APPROVER. Someone could still create a request in a first session and switch to a second session to approve it.

**RBAC-SOD-OBJECT-01 — No self-approval**

> When approving a request, the system must compare the approver's identity with the creator recorded on the resource. If it is the same subject, the operation must be denied regardless of current roles, session used, or request creation time.

In the example, users can hold both REQUESTER and APPROVER to handle different requests, yet cannot self-approve. This is a business constraint combined with RBAC, distinct from pure session-based DSD.

If the system allows multiple accounts for the same human, decide which identity is used for separation of duties. Comparing two account IDs is insufficient if policy truly requires two independent humans. That may require identity linking and organizational processes outside basic RBAC.

### 7.4. Checking post-change state

Two concurrent role-assignment requests can both pass checks if each looks only at old state.

**RBAC-CONSTRAINT-ATOMIC-01 — Constraints cannot be bypassed via concurrency**

> Validating and committing role-binding changes must ensure the resulting state still satisfies constraints. Concurrent requests must not jointly create a forbidden combination merely because each was checked individually.

Enforcement mechanisms can be transactions, version checks, or equivalent guarantees. The critical criterion is preserving the final invariant, not the name of a technology.

## 8. Decision rules: permission union, deny by default, and errors

### 8.1. Permissions from multiple roles

In the common choice, allow permissions of valid roles are unioned. Yet constraints must continue to apply after unioning.

```text
Allow
  = HasCandidatePermission
    AND RoleBindingStillValid
    AND MatchesTenantAndResourceScope
    AND SatisfiesBusinessState
    AND NoConstraintViolated
```

If a mandatory condition is missing, the outcome is deny.

**RBAC-DEFAULT-01 — Deny by default**

> An action lacking a matching allow permission or unable to verify mandatory conditions must be denied. Unrecognized roles, permissions, or actions must never map automatically to broader permissions.

Avoid conditions like “if not a regular user, treat as admin.” New roles, malformed data, or invalid strings could fall into the high-privilege branch unexpectedly.

### 8.2. Explicit deny rules do not exist automatically

RBAC does not inherently define a universal `deny` mechanism for every application. If a system adds deny permissions or exceptions, define combination semantics:

- Does deny take precedence over allow?
- Do exceptions apply by user, role, or resource?
- Does inheritance propagate denials?
- If multiple policies apply, which result wins?

In the lesson's example, allow permissions union together, while violating any mandatory constraint results in denial. There is no branch saying “another role allows it so ignore no-self-approval.”

### 8.3. Errors must not turn into permissions

**RBAC-ERROR-01 — Deterministic error behavior**

> For protected operations, if required policy, resource attributes, or role-binding state cannot be retrieved, the system must return an error or denial per defined contract and execute no protected side effects.

This does not mean halting the entire system. Public features can continue per their own design; operations requiring permission evidence must never guess allow.

If using cached policies when the primary source fails is permitted, specify maximum age, operation scope, and revocation limits. “The cache still has data” is insufficient to prove current permissions remain valid.

## 9. Lifecycle of roles and role assignments

### 9.1. Granting, changing, and revoking

A specification must answer:

- Who can propose granting a role?
- Who approves and who is eligible to receive it?
- What justification, duration, or evidence is needed?
- Which policy version and scope does the approval apply to?
- Do roles auto-expire?
- Upon leaving a tenant, offboarding, or changing duties, which assignments must be revoked?
- How does revocation take effect on sessions, tokens, and background tasks?

**RBAC-LIFECYCLE-01 — All change paths enforce policy**

> Admin UI, APIs, bulk imports, group syncs, operational tools, and automated tasks must obey the same relevant authorization constraints. Sync paths must not skip conflict or scope checks merely because there is no user interaction.

External group sources can be authoritative inputs, yet mapping rules, source owners, and error handling when source data is wrong or out of sync must be specified.

### 9.2. Authority to grant a role differs from permission to use a role

Someone may be allowed to manage granting APPROVER without being permitted to approve requests themselves. Conversely, someone permitted to approve requests is not necessarily allowed to grant that role to others.

**RBAC-DELEGATION-01 — Administrative scope specified separately**

> Administrative subjects may only propose or execute changes within their delegated set of roles, recipients, tenants, scopes, and durations. Role-assignment admin permissions must be evaluated separately from business permissions of the granted role.

Avoid relying solely on “the grantor must hold every permission they grant” because governance models may intentionally separate those two duties. An explicit delegation policy is required.

**RBAC-SELF-GRANT-01 — Prevent out-of-process self-elevation**

> Requesters must not self-approve changes increasing their own permissions. If workflows require two independent people, the system must verify requester, recipient, and approver per chosen identity and scope.

A two-person rule does not automatically eliminate collusion. Risk reviews should also examine secondary account creation, editing synced groups, or altering role definitions.

### 9.3. Editing a role is also indirect permission granting

Someone barred from assigning high roles who can still edit permissions on a role they hold can elevate their own privileges.

**RBAC-ROLE-CHANGE-01 — Check effective permissions after edits**

> Before changing permissions or inheritance of a role, the system must determine affected effective permissions and constraints. Privilege-increasing changes must follow corresponding governance workflows, with versioning and audit.

For pending approval proposals, specify which version they reference. Never approve a role with content A and silently apply version B with broader permissions.

### 9.4. Temporary roles and emergency access

Temporary roles should have start time, expiration, purpose, and owner. Expiration must take effect in authorization decisions, not just change a UI label.

If emergency permissions are needed, specify separately:

- Activation conditions and permitted identities.
- Appropriate step-up authentication or approval.
- Permission scope and maximum duration.
- Audit, alerts, and post-use review.
- Revocation and handling when governance dependencies fail.

Emergency access must never exist as a secret admin backdoor unknown to enforcement and audit layers.

## 10. Enforcement points in the architecture

Three responsibilities can be distinguished:

| Responsibility | Content |
|---|---|
| Policy administration | Defining roles, permissions, hierarchies, constraints, and approving changes |
| Decision making | Evaluating subject, action, resource, and context against policy |
| Enforcement | Blocking or allowing actions where resources are used |

These responsibilities may live together or in separate services. The design must identify which point holds final responsibility for each access path.

### 10.1. Server-side protection

**RBAC-ENFORCEMENT-01 — Cover every access path**

> APIs, workers, scheduled tasks, data export flows, and admin tools must check permissions at appropriate points before protected operations. Hiding buttons or blocking navigation client-side does not count as authorization enforcement.

If a gateway checks only functional permissions, the resource-owning service still needs to verify object scope. You cannot verify a request's tenant solely from a route name without trustworthy data about that request.

### 10.2. Tokens and permission caches

**RBAC-REVOKE-01 — Bounded revocation latency**

> Revoking a role assignment must remove corresponding permissions across protected paths within the agreed maximum time, even if sessions, tokens, or caches were created before revocation.

For example, a project may choose a 60-second limit from the moment the revocation transaction commits. All relevant instances, caches, tokens, and workers must then be tested against the same timeline.

A validly signed token proves only the claims issued and that it was not tampered with per verification mechanism. If tokens carry stale roles, use an appropriate design like short lifetimes, version checks, or revocation mechanisms to meet goals.

**RBAC-CACHE-01 — Caches preserve proper scope**

> Decision cache keys and lifetimes must include factors capable of changing outcomes, such as subject, tenant, action, relevant resource or attributes, and policy or permission version. Invalidation mechanisms must meet revocation requirements.

Not every system caches per object. However, if decisions depend on creator or request state, never reuse a coarse decision that omitted those factors.

### 10.3. Asynchronous tasks and service identities

Workers have their own identity to access infrastructure while executing tasks on behalf of a person. Distinguish the worker's technical permissions from the requester's business permissions.

**RBAC-ASYNC-01 — Delegation context is not lost**

> Task messages must carry or reference verifiable delegation context. Workers must apply the specified permission-check timing policy and must not use broad infrastructure permissions to bypass business scope.

The team must decide whether tasks use current permissions at runtime or a pre-approved delegation with its own scope and expiration. Do not assume the two are equivalent.

### 10.4. Gap between time of check and time of use

A request may change state or amount after permissions were checked yet before approval is recorded.

**RBAC-CONSISTENCY-01 — Decisions bind to the state being used**

> If authorization conditions depend on resource state, the operation must ensure conditions still hold at the moment state transition is recorded. When detecting that resource version changed, the system must re-evaluate or deny per contract.

Transactions or version control can support this requirement. Performing an early check disconnected from the final write can leave a time-of-check to time-of-use gap.

## 11. End-to-end example: multi-tenant purchase request system

### 11.1. Context

The system serves tenant A and tenant B. Each request has:

```text
PurchaseRequest
  id
  tenantId
  departmentId
  createdBy
  status
  version
```

Creator identity is recorded from the verified authentication context, not taken directly from client-supplied `createdBy`.

Business assumptions of the example:

- Business roles are scoped to a department within a tenant.
- Inherited read permissions apply only within the scope of the corresponding role binding.
- REQUESTER may create, edit own drafts, and submit requests within granted scope.
- APPROVER may approve submitted requests within granted scope, but may not approve requests created by themselves.
- One person may hold both REQUESTER and APPROVER to handle different requests.
- ACCESS_ADMIN and ACCESS_REVIEWER conflict within the same tenant.
- Membership administration does not automatically create permission to read or approve requests.
- Business roles in tenant A grant no permissions in tenant B.

These assumptions are design decisions of the example. For other businesses, read scopes or approval conditions may differ and must be specified anew.

### 11.2. Complete requirement sample

**ID:** RBAC-APPROVAL-01  
**Risk source:** R-01 — Unauthorized user or creator self-approving a request.  
**Enforcement point:** Request state-transition service, across all direct or indirect call paths.

**Mandatory statement:**

> The service may transition a request from SUBMITTED to APPROVED only when the caller holds effective `purchase_request.approve` permission on the exact tenant and department of the request, the role binding is active, the caller differs from the request creator, and the request version used for evaluation remains the version being transitioned. If any condition is not confirmed, the service must not record an approval.

**Acceptance criteria:**

1. Valid APPROVER approves others' requests within proper scope.
2. REQUESTER lacking approval permission is denied.
3. User holding both REQUESTER and APPROVER still cannot self-approve own request.
4. Using another session or re-logging in does not bypass the no-self-approval constraint.
5. Swapping request ID to an out-of-scope tenant or department cannot approve.
6. Requests not in SUBMITTED status cannot be approved via this operation.
7. Request version changes during processing result in re-evaluation or defined denial.
8. Policy retrieval or mandatory data failures produce no approval side effects.
9. Appropriate events exist for approvals and sensitive denials; no session secrets logged.

**Evidence:** integration tests for the above conditions, enforcement point verification, concurrency test results, and post-operation data state verification.

### 11.3. Illustrative processing flow

```text
1. Authenticate subject and session context.
2. Confirm selected tenant context.
3. Fetch request along with version from trusted data source.
4. Identify currently active role bindings in the relevant scope.
5. Compute effective permissions and check purchase_request.approve.
6. Verify tenant, department, creator, and request status.
7. Write state transition with consistency-enforcing mechanism.
8. Record event and return result per contract.
```

This is a logical order, not a requirement for exactly eight separate calls. An implementation can combine steps in transactions or queries while preserving the required properties.

If data is denied, public responses must follow the application's information disclosure policy. For instance, use a response indistinguishable between nonexistent objects and out-of-scope objects when necessary. Detailed internal reasons are kept in channels with appropriate access.

### 11.4. Multi-role scenario

User U has:

```text
REQUESTER: tenant A, department D1
APPROVER:  tenant A, department D1
```

U can create request P1 in A/D1. U can also approve request P2 created by V in A/D1. However:

- U cannot approve P1 because it violates the no-self-approval constraint.
- U cannot approve requests in A/D2 because it is out of scope.
- U cannot approve requests in B/D1 because it is the wrong tenant.
- U cannot edit V's draft merely because they hold approval permission.
- Activating a different role does not alter the creator recorded on P1.

This example shows aggregated permissions must pair with per-action constraints. An additional role must never accidentally drop mandatory conditions.

### 11.5. Role assignment with approval

Illustrative workflow:

1. ACCESS_ADMIN creates a proposal specifying recipient, role, scope, duration, and role version.
2. System checks proposal authority, delegation scope, and potential conflicts.
3. Independent ACCESS_REVIEWER reviews the proposal; reviewer cannot be the proposer or beneficiary of privilege escalation.
4. At application time, the system re-checks constraints and version rather than relying entirely on results from proposal time.
5. Role binding is recorded with effective timestamp and audit.
6. Caches or permission-issuing mechanisms are updated per latency target.

If two separate proposals jointly create an ACCESS_ADMIN and ACCESS_REVIEWER combination for one person, the application step must uphold the SSD constraint even when both are processed concurrently.

### 11.6. Expiration and revocation

The example selects a 60-second maximum revocation time:

> Measured from when the revocation transaction succeeds, at most 60 seconds later all new decisions on protected paths must exclude permissions originating from the revoked role binding.

For long-running tasks and in-flight operations, define appropriate re-check or cancellation points. For example, export tasks must check permissions before querying and before serving files; approval operations must bind decisions to recorded state.

Revoking permissions cannot take back content a user already read or downloaded validly beforehand. If post-export data control is required, design additional mechanisms and state practical limits clearly.

## 12. Logging, auditing, and access reviews

### 12.1. Permission administration events

**RBAC-AUDIT-01 — Traceability of privilege changes**

> Creating, editing, or deleting roles; changing permissions or hierarchies; proposing, approving, granting, revoking, and expiring role bindings must emit audit events. Events must identify actor, target, scope, timestamp, outcome, correlation ID, and relevant versions.

For sensitive changes, include enough information to determine which permissions changed, who benefited, and the approval basis. Do not log passwords, tokens, or full business data contents into events.

An illustrative structure:

```json
{
  "eventType": "ROLE_BINDING_REVOKED",
  "actorId": "operator-example",
  "subjectId": "user-example",
  "roleId": "APPROVER",
  "tenantId": "tenant-A",
  "scopeType": "DEPARTMENT",
  "scopeId": "D1",
  "bindingVersion": 8,
  "policyVersion": "policy-v4",
  "approvalRef": "review-example",
  "outcome": "SUCCESS",
  "correlationId": "change-example"
}
```

Actual timestamps must be recorded in a consistent format. Read and write permissions on the audit store should be separated appropriately from role admin permissions so someone changing permissions cannot easily erase their own tracks.

### 12.2. Access decision events

For sensitive actions, events should indicate subject, action, resource ID, tenant, outcome, reason code, and policy version. Logging levels for high-volume read actions should be chosen based on risk, cost, and investigation goals.

It is unnecessary to return all internal reasons to clients. A generic denial message may fit, while audit stores codes such as:

```text
NO_APPLICABLE_PERMISSION
TENANT_SCOPE_MISMATCH
ROLE_BINDING_EXPIRED
SELF_APPROVAL_FORBIDDEN
POLICY_UNAVAILABLE
RESOURCE_VERSION_CHANGED
```

Reason codes must have stable meanings and contain no arbitrary client-injected data. The system also needs deterministic behavior if a mandatory audit event cannot be written, such as bounded durable buffering or denying sensitive operations per policy.

### 12.3. Periodic reviews

**RBAC-REVIEW-01 — Confirming permissions remain appropriate**

> Sensitive role bindings must be reviewed on a defined schedule or event trigger, with owner confirmation, outcomes, and remediation deadlines for inappropriate permissions.

Reviews do not just ask “is this person still at the company?” Check:

- Whether the user still belongs to the corresponding tenant or department.
- Whether permissions are still needed for current duties.
- Whether the role changed contents since the last confirmation.
- Whether any temporary bindings failed to expire properly.
- Whether unexpected direct grants, synced groups, or inherited roles exist.
- Whether service accounts are still used and have owners.

Review cadence should fit sensitivity and how quickly duties change. A report listing roles that nobody confirms or acts upon is not proof a review was completed.

## 13. Tracing from risks to evidence

| Risk | Primary requirements | Enforcement point | Required evidence |
|---|---|---|---|
| R-01: creator self-approves request | RBAC-SOD-OBJECT-01, RBAC-APPROVAL-01 | Request state transition | Same person, different session still denied |
| R-02: cross-tenant read or approval | RBAC-SCOPE-01, RBAC-OBJECT-01 | APIs, queries, workers, exports | Swapping object and tenant returns no data or side effects outside scope |
| R-03: admin self-elevates privileges | RBAC-DELEGATION-01, RBAC-SELF-GRANT-01 | Proposals, approvals, role edits | Out-of-delegation grants and self-approvals blocked |
| R-04: stale permissions remain effective | RBAC-REVOKE-01, RBAC-CACHE-01 | Decision points, caches, tokens | Measure revocation effectiveness across instances within chosen deadline |
| R-05: inheritance creates dangerous permissions | RBAC-HIERARCHY-01, RBAC-ROLE-CHANGE-01 | Role definition management | Verify effective permissions and conflicts after changes |
| R-06: concurrent grants create forbidden combo | RBAC-SSD-01, RBAC-CONSTRAINT-ATOMIC-01 | Role-binding transaction | Final state always preserves constraints |
| R-07: background paths bypass authorization | RBAC-ENFORCEMENT-01, RBAC-ASYNC-01 | Workers, schedulers, bulk imports | Tasks preserve context and check-timing policy |
| R-08: dependency failure creates allow branch | RBAC-ERROR-01 | Decision and enforcement | Simulated failures trigger no protected actions |
| R-09: privilege changes lack trail | RBAC-AUDIT-01 | Admin event store | Proposal, approval, application, and revocation chain reconcilable |

Traceability tables help identify a requirement lacking an enforcement point or a risk lacking verification. They do not replace the full content of requirements.

## 14. Designing verification for RBAC

### 14.1. Multi-dimensional testing

A test suite with only “ADMIN allowed, USER denied” misses most requirements. Combine:

```text
Subject
  × Effective roles
  × Tenant and scope
  × Action
  × Resource and state
  × Time / policy version
  × Access path
```

Not every combination requires the same test level. Teams should prioritize risk, use representative data, and document which cases are verified at policy, integration, or operational levels.

### 14.2. Key scenario matrix

| Scenario | Expected observation |
|---|---|
| Permitted user on in-scope resource | Business operation succeeds properly |
| Authenticated subject without matching role | Denied, no protected side effects |
| Unrecognized role or invalid binding data | Does not map to higher permissions |
| Same role but different tenant | Cannot access the other tenant's resources |
| Right tenant but out-of-scope department | Denied per granted scope |
| Holds both REQUESTER and APPROVER, approves own request | Denied regardless of same or different session |
| Role with valid permission inheritance | Permission effective within proper inherited scope |
| Adding relationship causing a cycle | Change rejected, old graph remains valid |
| Indirect inheritance causing conflict | Cannot bypass checks merely because not directly assigned |
| Two concurrent conflicting role-binding requests | Final state does not violate SSD |
| Expired role binding | Permissions from that binding unusable |
| Revocation while tokens and caches hold stale data | Loses permission within specified maximum time |
| Switching across APIs, workers, and export paths | No path bypasses scope or permissions |
| Request changes state between check and write | Does not record approval under stale, invalid conditions |
| Policy source or resource attribute failure | Produces no protected side effects |
| Admin edits currently held role to add permissions | Complies with privilege-change controls and approvals |
| Approver modifies role changes for themselves | Handled per chosen independence constraints |
| Admin operations via bulk import or group sync | Still preserves scope, conflicts, and auditing |

For denied operations, check data state, emitted messages, and generated files. Error response codes are insufficient if data already changed before generating the response.

### 14.3. Sample acceptance scenario

```gherkin
Feature: No self-approval of purchase requests

  Scenario: Creator switches session yet still cannot self-approve
    Given U holds roles REQUESTER and APPROVER in tenant A department D1
    And U created request P within scope A and D1
    And P is in SUBMITTED status
    When U logs in with another session
    And U requests to approve P
    Then the system denies approval
    And P remains in SUBMITTED status
    And no business event is emitted indicating P was approved
    And a denial event exists with an appropriate internal reason
```

This is a verification requirement scenario, not evidence that the system has been tested. During implementation, teams link it to dataset, environment, version, and actual results.

### 14.4. Measuring revocation latency

Verification plan for the 60-second target in the example:

1. Grant a test role and verify the permission is genuinely active.
2. Create sessions or tokens before revocation across relevant paths.
3. Record the timestamp of the successful revocation transaction.
4. Continue sending protected requests across instances and cached components.
5. Check the timestamp of the last decision still using the revoked permission.
6. Confirm past the limit no protected path allows access based on that binding.
7. Also test lost cache invalidation events or unresponsive permission sources.

Clocks and measurement marks must be synchronized. Observing only that the admin UI removed the role name does not prove APIs and workers revoked the permission.

### 14.5. Evidence to retain

A verification dossier may include:

- Role matrix version, permission definitions, and constraints.
- Application, policy, configuration, and test data versions.
- Allowed and denied scenarios.
- Before- and after-operation data results.
- Concurrency, dependency failure, and revocation test results.
- Secret-scrubbed event IDs or audit references.
- Environment limitations and unverified cases.

The existence of role-check annotations or an authorization library does not replace evidence that every access path enforces the right policy.

## 15. Common pitfalls

| Mistake | Why dangerous? | How to improve |
|---|---|---|
| Using one ADMIN role for all duties | Broad permissions and hard to separate duties | Separate access admin, data access, and business operations |
| Treating job titles as complete policies | Titles do not express actions and scope | Build permission matrices and conditions by duty |
| Checking only in the UI | APIs or background tasks can be called directly | Enforce server-side at resource usage points |
| Checking only functional permissions | Authorized users can hit out-of-scope objects | Check tenant and specific object |
| Forbidding two roles in one session to stop self-approval | Users can switch sessions or switch roles | Add constraints by creator and resource |
| Checking conflicts only on direct grants | Inheritance or groups can yield equivalent permissions | Check effective permissions and roles |
| Assuming signed tokens always hold current permissions | Tokens can hold revoked bindings | Align with latency requirements and version, cache, revocation design |
| Protecting only the role-grant API | Editing roles or syncing groups can still elevate privileges | Cover all privilege-changing paths |
| Creating one role per attribute combination | Catalog becomes hard to govern and test | Separate stable roles from scope and constraints |
| Closing work after updating the matrix | Matrix does not prove correct implementation | Close based on evidence at the required level |

RBAC fits well when responsibilities group into relatively stable roles. When decisions depend heavily on attributes, relationships, or state, combine additional mechanisms and clarify each mechanism's responsibilities. Keeping the RBAC label does not cause non-role conditions to enforce themselves.

## 16. Applied exercise

A system has three roles: EMPLOYEE, MANAGER, and ADMIN. MANAGER inherits EMPLOYEE; ADMIN inherits MANAGER. ADMIN holders may edit the permission lists of all roles.

The project team states these business requirements:

- Employees submit expense requests.
- Managers approve requests in their department.
- Creators cannot self-approve.
- Account admins cannot automatically read expense data.
- Revoked manager permissions must lose effect within a defined timeframe.
- There is a bulk role import tool and a report export worker.

Complete the following:

1. Point out undefined assumptions and permissions that might be granted too broadly.
2. Propose a more suitable catalog of roles, permissions, and scopes.
3. Distinguish role-assignment constraints, per-session activation, and object-based no-self-approval.
4. Write a requirement for permission revocation, including measurement mark, affected components, and behavior when caches fail.
5. Write a requirement preventing editing role definitions to self-elevate.
6. Create at least six verification scenarios covering APIs, bulk import, and workers.
7. Specify audit events needed to explain who granted which permissions to whom and why.

Self-check hints:

- ADMIN inheriting MANAGER may unintentionally create read or approval rights on business data.
- “In their department” must be defined using trusted attribute sources and scopes.
- Forbidding activating two roles in one session is insufficient to prevent someone from self-approving across two sessions.
- Permission to edit roles can create indirect permissions for many people.
- Background tasks need explicit policy on identity and permission-evaluation timing.
- Revocation latency must be verified where permissions are actually used.

## 17. RBAC specification self-checklist

Before finalizing the design, confirm:

- Is the business action catalog clear enough without relying on UI button names?
- Does each role have a defined owner, purpose, and permission set?
- Are tenant, object, and time scopes of role assignments described?
- Are inheritance relationships and effective permissions computed consistently?
- Are permission-combination, denial, and error-handling rules non-contradictory?
- Does separation of duties apply at the right level: assignment, session, or object?
- Are granting, editing, revoking, and expiration controlled across all paths?
- Is role-grant administration separated from business usage permissions?
- Do caches, tokens, and background tasks meet revocation requirements?
- Does each critical risk have a requirement, enforcement point, and verification evidence?
- Does auditing allow reconciling decisions without collecting unnecessary secrets?
- Are re-evaluation mechanisms defined for changes in duties, policies, and architecture?

An RBAC specification is valuable when the team can trace **business responsibilities → roles and permissions → scope and constraints → enforcement points → evidence**. This chain makes granting explainable, revocation measurable, and denials verifiable.
