# Role assignment policy

## 1. Assigning a role is a permission change, not an ordinary profile edit

A support staff member has permission to update user accounts. The API uses a single DTO for display name, department, and role list. The staff member submits `roles = ["FINANCE_APPROVER"]` for themselves, then approves requests they were previously not allowed to approve.

The vulnerability lies in treating role assignment as a routine data update. When an assignment can grant approval, disbursement, or administrative permissions, creating that assignment is itself a sensitive business action.

**Role assignment policy** governs who may request, approve, activate, modify, or revoke a role for which subject, in which scope, and under what conditions and validity period.

In protecting business logic, this policy must block paths such as:

- Self-granting or cross-granting special permissions to bypass approval.
- Assigning the right role name while expanding tenant, department, limits, or duration.
- Granting permissions indirectly via groups, role inheritance, or editing role definitions.
- Reusing an approved request for an assignment with different contents.
- Creating conflicting permission combinations through two concurrent requests.
- Revoking an assignment while mistakenly assuming all effective permissions have disappeared.

A complete design must enforce controls both when granting permissions and when those permissions are used. Assigning the right role does not guarantee that every action on every object is allowed.

## 2. Distinguishing permission to use a role from permission to manage assignments

### 2.1. Holding a role does not imply permission to grant that role

A person with `EXPENSE_APPROVER` may perform certain approval actions under policy. That does not automatically allow them to assign `EXPENSE_APPROVER` to others.

Conversely, someone delegated assignment administration may be allowed to grant an approval role within a specific scope without being allowed to use approval permissions themselves. This separates permission administration from business execution.

Do not use the simplistic rule “may only grant roles one already holds” as the entire policy. It can both block legitimate administration and allow holders of sensitive roles to arbitrarily replicate their own privileges.

| Capability | Question to answer |
|---|---|
| Exercise business permissions | May the subject approve this record? |
| Request a role | May the subject submit an assignment request for this role on that target? |
| Approve role grant | Who is independent and authorized to accept this assignment? |
| Activate an assignment | Who or which service may put an approved request into effect? |
| Edit/revoke | Who may change scope, extend, suspend, or revoke? |
| Edit role definition | Who may change the permissions a role carries? |

These permissions do not imply one another.

### 2.2. Do not infer administrative authority from display names or titles

Names like `ADMIN`, `MANAGER`, or `SENIOR_APPROVER` are not evidence that a role may assign every other role. Explicit administrative configuration or policy is required.

A role inheriting business permissions also does not inherently inherit role-assignment permissions. If the system allows inheriting administrative permissions, that part must be documented and reviewed as a privileged capability.

## 3. Defining an assignment with complete semantics

An assignment should not be merely a `userId → roleName` pair if permissions depend on tenant, scope, and time.

| Component | Illustrative meaning |
|---|---|
| Recipient subject | User account, service identity, or supported inheritance source |
| Tenant | Organizational space where the assignment is effective |
| Role | Stable identifier and applied role semantics |
| Scope | Permitted department, unit, project, or resource group |
| Constraints | Amount limit, currency, record type, or additional conditions |
| Time window | Start, end, and renewal bounds |
| Source | Direct grant, group, delegation, or provisioning workflow |
| Basis | Business request, approval decision, and relevant policy version |
| State | Requested, approved, active, suspended, expired, or revoked |

Do not interpret a missing or `null` scope as system-wide unless that is explicitly defined behavior and appropriately authorized. Implicitly widening scope is a common escalation path.

### 3.1. Keep constraints bound per assignment

Suppose the same person has:

```text
Assignment A: APPROVER, department A, max 10 million VND
Assignment B: APPROVER, department B, max 1 million VND
```

If the application merges these into `departments = {A, B}` and `maxLimit = 10 million`, that person could approve 10 million in department B, exceeding what was granted.

Conditions must stay bound together:

```text
(department A AND amount <= 10 million)
OR
(department B AND amount <= 1 million)
```

Then still apply shared mandatory conditions such as no self-approval. Never detach attributes from multiple assignments and recombine them into a broader permission than any individual assignment granted.

### 3.2. Role identifier and version semantics

It must be clear whether an assignment follows the current role definition or pins an approved version:

- If it tracks the current definition, editing the role can expand permissions for everyone holding that role.
- If it pins a version, moving to a new definition requires an explicit update flow; active revocations or current restrictions must also never be accidentally bypassed.

No single choice fits every system. What matters is preventing two parts of the application from interpreting assignments in two different ways.

## 4. Conditions of a role assignment policy

A new role-assignment decision typically requires:

```text
actor is authenticated
AND has specific assignment-management authority
AND role belongs to the grantable catalog
AND recipient is eligible in the exact tenant
AND scope and constraints lie within administrative authority
AND duration meets limits
AND does not violate separation of duties
AND has sufficient approvals per risk level
AND activated content matches approved content
```

### 4.1. Who may grant which role to whom?

An illustrative matrix:

| Administrative subject | Manageable roles | Target/scope | Conditions |
|---|---|---|---|
| Department administrator | Listed operational roles | Valid members of assigned department | Must not exceed department scope; duration bounded |
| Tenant-level permission admin | Roles in tenant catalog | Subjects belonging to tenant | Sensitive roles require independent approval workflow |
| Provisioning service | Assignments permitted by integration contract | Verified subjects and data sources | Cannot self-expand catalog, scope, or duration |
| Self-service user | Published low-risk roles | Self under defined conditions | Does not mean self-activating privileged roles |

These are policy examples, not default privileges of the titles above.

### 4.2. Recipient eligibility

Consider membership, subject type, account status, and role prerequisites. An existing account does not mean it may receive every role in every tenant.

If a role is meant for human approvers, do not assign it to a service account and treat that service as an independent human approver. If automation needs a role, define its capabilities and scope separately.

If conflict policy applies per person, link accounts belonging to the same identity. Checking each account separately can let one person hold two forbidden roles across two accounts.

### 4.3. Granting accurate scope and limits

An administrator of department A must not grant roles in department B merely because both departments are in the same tenant. Every identifier in scope must exist, belong to the appropriate scope, and fall under administrative authority.

If limits are currency-denominated, keep currency paired with the limit. Do not treat a unitless number as a universal limit across all currencies.

Dynamic scopes like “all current and future departments” have different impact from an explicit department list. If supported, define them clearly and require corresponding authority; never allow wildcards as a convenient default.

## 5. Assignment request and activation lifecycle

An approval-gated workflow may use:

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> APPROVED: independentReview
    REQUESTED --> REJECTED: reject
    REQUESTED --> CANCELLED: withdraw
    APPROVED --> ACTIVE: activateAfterCurrentChecks
    APPROVED --> CANCELLED: cancelBeforeActivation
    ACTIVE --> REVOKED: revoke
    ACTIVE --> EXPIRED: reachExpiry
```

The diagram illustrates only the main states. If future start schedules or temporary suspensions exist, add appropriate semantics rather than overloading an ambiguous `enabled` flag.

### 5.1. Approving a concrete specification

The approval decision must bind to specific contents:

```text
tenant + recipient subject + role and related version
+ scope + constraints + time window
+ source/delegation type if applicable
```

The specification can be frozen and a server-side digest computed from a canonical representation. The decision references that exact specification.

Do not allow changing the recipient, widening scope, removing `expiresAt`, or raising limits after approval while reusing the old approval. Edits altering approvable content must go through a re-edit/re-approval flow per policy.

### 5.2. Approved does not mean unconditionally activatable

Between approval and activation, the recipient might leave the tenant, the role might change, or a conflict with another assignment might arise.

In this lesson's example, activation must re-check mandatory current conditions and confirm the role definition still matches the approved content. If not, stop or require re-evaluation according to version-transition rules.

If a system treats approval as a time-bounded activation delegation, document the scope and retention conditions of that delegation. Never implicitly treat every approval as a perpetual role-grant authorization.

### 5.3. Self-requesting differs from self-approving

Users may be allowed to submit a request for access for themselves. That does not allow them to approve their own request.

For sensitive roles requiring independence, verify the requester and approver identities per policy, including secondary accounts or delegations. A service activating after approval must preserve the original requester and decision, rather than falsely recording the service as the sole actor involved.

## 6. API design and input boundaries

A role assignment request API might accept:

```http
POST /tenants/{tenantId}/role-assignment-requests
Content-Type: application/json

{
  "subjectId": "user-27",
  "roleId": "expense-approver",
  "scope": {
    "departmentIds": ["department-A"]
  },
  "constraints": {
    "approvalLimit": "10000000",
    "currency": "VND"
  },
  "requestedDurationHours": 8,
  "reason": "Thay thế người phụ trách trong ca làm việc"
}
```

The body expresses what is requested, not content the server must blindly accept. The server verifies tenant, subject, role, scope, limit, and duration bounds, then locks in a versioned specification.

If relative durations are used, specify the anchor timestamp and lock the resulting timestamps into the specification. Do not recompute them arbitrarily on each retry, pushing the deadline further and further out.

### 6.1. Do not use user-profile update endpoints to grant privileges

Fields such as roles, administrative scopes, approval state, grantor, and delegation basis must be protected by dedicated command contracts.

```text
updateUserProfile
requestRoleAssignment
approveRoleAssignment
activateRoleAssignment
extendRoleAssignment
revokeRoleAssignment
```

Method names only express intent. Real protection still lies in server-side policies and the absence of alternative write paths bypassing those policies.

### 6.2. Editing an assignment is a new administrative action

Adding departments, raising limits, changing the recipient, allowing further delegation, or extending duration can all expand permissions. Do not allow editing them under a generic `assignment:write` permission without checking what the change means.

An edit that narrows scope may have different requirements from one that widens scope, yet both require authority and an audit trail as designed. Do not assume every field change carries the same risk level.

### 6.3. Client-supplied identifiers are not administrative evidence

Client-sent `grantorId`, `approvedBy`, `status = ACTIVE`, or `policyVersion` do not establish authority. The server determines the actor from authenticated context, checks server-stored decisions, and loads authoritative policies.

A user header forwarded by a service must also have source and scope verification. Do not allow a broadly privileged service to become a role-granting proxy for arbitrary client-asserted identities.

## 7. Inherited roles, groups, and indirect permission-expansion paths

### 7.1. Group membership can be equivalent to role assignment

If the `finance-reviewers` group carries an approval role, adding someone to that group changes effective permissions. You cannot protect only direct role-assignment APIs while leaving group-management APIs to expand permissions unchecked.

Consider:

- Who may add/remove members of privileged groups.
- Which groups may carry which roles.
- Eligibility and conflict conditions of current and new members.
- Inherited permissions via nested groups if supported.
- Scope, duration, and provisioning source of membership.

When assigning a role to a large group, know who will gain permissions under system semantics. Do not treat a group as a simple subject to skip mandatory impact checks.

### 7.2. Editing role definitions also changes effective permissions

An administrator might be unable to assign `PAYMENT_APPROVER` to themselves, yet be able to add approval permission to `REPORT_VIEWER`, which they already hold. Controlling assignments alone still lets them escalate.

Therefore, role-definition management, role-assignment authority, and membership-editing authority must be evaluated within the same threat model. Modifying an active role can impact everyone holding it, introducing sensitive permissions or new duty conflicts.

The change workflow must assess impact under the chosen versioning semantics. Do not check eligibility only on the day the role is assigned and ignore all subsequent changes.

### 7.3. Do not use role hierarchy as an administrative bypass

If role A inherits B, adding an inheritance edge can grant all of B's permissions to holders of A. Control who may edit relationships and verify associated bounds.

If the structure is designed as an acyclic graph, block cycles and handle corrupt data properly. More importantly, inspect effective permissions after changes rather than only checking direct role names recorded on the user.

### 7.4. Sub-delegation must be bounded

Do not assume a role recipient may grant or sub-delegate that role. Delegation capability must be granted explicitly.

If delegation chains are supported, child permissions must not exceed the scope, constraints, and duration allowed by the chain. Define how revoking a parent right affects child rights; never leave chains creating permissions that persist independently beyond original intent.

This differs from an administrator authorized to grant roles under a separate administrative policy. Those two authority sources should not be conflated into a “having a permission lets you pass it on” mechanism.

## 8. Separation of duties in role assignment

### 8.1. Forbidden role combinations

A policy might forbid the same person from simultaneously holding permission to edit a policy and permission to approve exceptions to that same policy. Checks must evaluate effective permissions—including direct grants, groups, inheritance, and supported sources.

Checking only the target account's direct role list lets someone receive conflicting roles via another account or via a group.

Conflict scope must be explicit: same tenant, same unit, or organization-wide. Do not turn a single-scope rule into an overly broad ban, nor allow switching tenants to bypass a global rule.

### 8.2. Assignment rules do not replace per-record maker–checker

A person may hold both creation and approval roles to work across different records. The system must still forbid them from self-approving their own record if that is a business invariant.

Do not try to encode every per-record relationship into thousands of static roles. Role assignment provides baseline capabilities; object-level permissions and state decide whether a specific action may proceed.

### 8.3. Administrators do not inherently self-grant sensitive permissions

If policy requires independence, assignment-management authority must also be subject to anti-self-grant and anti-self-approval rules. An admin account and an operational account belonging to the same person do not constitute two independent subjects.

Exceptions, if any, must be explicitly defined with clear scope and audit. Never use `force = true`, policy-loading errors, or a shared service account to silently bypass conditions.

## 9. Transactions and Java activation illustration

### 9.1. Protecting the decision until the assignment is written

A race condition can occur when two transactions both observe that the user has no conflicting role, and each grants a different role. Two new rows might violate no simple unique constraint, yet post-commit total permissions are forbidden.

A mechanism is needed to protect the effective-permission scope being evaluated—such as locking a coordination record by identity/tenant, version control, or appropriate synchronization. Group, role-graph, and policy edit paths must also be accounted for in that protocol.

Locking a nonexistent assignment row does not solve cross-source invariants. Ordinary read transactions also do not prevent interleaved changes.

### 9.2. Illustrative service handling new activation

The following code illustrates integration contracts, not a complete application. An idempotency branch has already determined this is a new activation command.

```java
record ActivateAssignmentCommand(
        long expectedRequestVersion,
        String expectedSpecDigest) {}

AssignmentReceipt activate(
        UUID assignmentRequestId,
        ActivateAssignmentCommand command) {

    Actor actor = identity.requireAuthenticatedActor();
    validateInput(command);

    return transactions.required(() -> {
        AssignmentContext context = assignmentContexts
                .lockForActivation(actor.tenantId(), assignmentRequestId);

        grantPolicy.requireActivationAuthority(actor, context);

        AssignmentRequest request = context.request();
        request.requireState(AssignmentRequestState.APPROVED);
        request.requireVersion(command.expectedRequestVersion());

        ApprovedAssignmentSpec spec = context.approvedSpec();
        if (!spec.digest().equals(command.expectedSpecDigest())) {
            throw new Conflict("ASSIGNMENT_SPEC_CHANGED");
        }

        approvals.requireBoundApproval(request, spec);
        grantPolicy.requireCurrentEligibility(context, spec, clock.instant());
        grantPolicy.requireAllowedScopeAndConstraints(actor, context, spec);
        separationPolicy.requireNoForbiddenCombination(context, spec);

        RoleAssignment assignment = assignments.insertFromApprovedSpec(
                spec, actor.principalId(), request.id());

        requestProgress.markActivated(request, assignment);
        long newEpoch = authorityVersions.advanceFor(context, assignment);

        audit.appendAssignmentActivated(actor, context, assignment, newEpoch);
        outbox.appendAuthorityChanged(context.tenantId(), newEpoch);

        return AssignmentReceipt.from(assignment);
    });
}
```

Key contracts:

- `lockForActivation` loads the request for the exact tenant and holds the protections needed for permission sources/versions under the application's protocol. The method name alone does not guarantee all tables and external systems are locked.
- `requireActivationAuthority` checks not merely whether the caller holds the target role; it verifies specific administrative or activation-delegation authority.
- `approvedSpec` is server-frozen data. The client digest is only matched against it, never used as authoritative content.
- `requireCurrentEligibility` checks membership, subject type, time window, and mandatory current conditions.
- Scope and constraints are checked against established grant authority; never widen them during DTO mapping.
- Conflict checks rely on effective permissions and identity per policy, not solely a direct role table.
- Assignment, request progress, authority version, successful audit, and outbox must share the same transaction to achieve the described atomicity.
- Write failures or condition violations must roll back according to the transaction manager's contract.

If a mandatory authorization condition cannot be established, never grant the role by default. Dependency errors must be distinguished from policy denials, though neither permits unauthorized activation.

### 9.3. Constraints and command retries

A unique constraint per tenant and source request can prevent one request from activating into multiple unintended assignments:

```sql
UNIQUE (tenant_id, source_assignment_request_id)
```

This is not a complete constraint for every model. It does not check role conflicts, scopes, or overlapping time windows.

When a response is lost after commit, resending the same command must return the result per contract without creating another assignment. The replay branch still checks current authority to read the result and does not re-run the transition as a new command.

## 10. Duration, renewal, revocation, and remaining effective permissions

### 10.1. Expiration must be enforced on the usage path

A background job can update state from `ACTIVE` to `EXPIRED` for administration. However, if the job runs late, permissions must not remain usable merely because the status column still says `ACTIVE`.

Assignment-usage decisions must compare validity windows against the chosen clock and timing assumptions. Never use client-reported time to extend permissions.

### 10.2. Renewal is a new authority expansion

Renewal must re-verify who is authorized, whether the recipient remains eligible, whether scope/limits changed, and whether a new approval is needed.

Do not let every refresh or retry reset the expiration time. For temporary permissions, policy may limit total duration and renewal count; if so, check against appropriate history.

### 10.3. Revoking an assignment differs from revoking all of a subject's permissions

Someone holds a role directly and via a group. Deleting the direct assignment does not eliminate the group source.

Responses and admin UIs must state this accurately: “assignment revoked” does not necessarily mean “the user no longer has this capability.” Provide explainability of remaining effective sources for authorized administrators.

If the goal is blocking all activity in a tenant, a membership or subject-status mechanism applying across all sources per policy may be needed. Do not attempt that by assuming only one role row exists.

### 10.4. Tokens and caches must reflect changes

Revoking in the database while caches or tokens remain trusted indefinitely leaves the assignment effective. Advance authority versions, invalidate caches, and verify freshness according to the action's consistency guarantees.

TTLs and async events do not by themselves guarantee immediate revocation. If business rules require blocking commits after a revocation commits, administrative and execution paths need a sufficiently strong consistency protocol.

### 10.5. Historical decisions do not disappear

An approver losing a role does not make a past decision cease to exist. Unexecuted actions must follow current policy; externally dispatched operations require appropriate reconciliation or compensation.

Do not delete assignment/approval history to hide which permission source was used. Persisting change events explains who held what permissions at decision time.

## 11. Policy changes, provisioning, and privileged paths

### 11.1. All permission-change paths must share the same semantics

Admin portals, internal APIs, imports, identity sync, and data-fix jobs can all alter effective permissions. Do not secure one UI while assuming all remaining sources are unconditionally trustworthy.

A provisioning source needs an explicit contract for tenant, subject type, role, scope, and edit/revoke authority. Never ingest an external group name and blindly map it to system-wide administrative permissions.

### 11.2. Policy changes while a request is pending

Define which policy governs pending requests, which conditions require current checks, and which changes force re-approval.

For instance, a role gains disbursement permission after an assignment request was approved. Do not auto-activate under the broader content if approval covered only the prior definition. Clear versioning or re-evaluation rules are required.

Pinning an old policy to explain history does not mean allowing it to bypass an active revocation or current protective guard.

### 11.3. Role administration is an escalation path to evaluate

Someone unable to directly approve records might grant roles to an ally, edit a role they hold, or change group membership to gain permissions indirectly. Risk assessments must evaluate capability combinations, not just individual endpoints in isolation.

For highly sensitive roles, independent approval, short duration, or on-demand activation may be needed. Choose these controls based on risk rather than treating an `admin` label as an exemption from all checks.

### 11.4. Direct database edits

Application policies do not automatically stop someone who can arbitrarily modify underlying permission data. If that is an in-scope threat, address write permissions, operational tooling, administrative separation, and corresponding audit trails.

An emergency path also needs its own authority, scope, and audit. Never turn a provisioning or cache incident into an excuse for broad temporary grants with no controlled end point.

## 12. Audit and assignment explainability

A change record should indicate:

- Who requested, who approved, and who or which service activated.
- Which subject received the role and in which tenant.
- Role/definition, scope, constraints, and before/after time windows.
- Specification and approval decision used.
- Direct, group, delegation, or provisioning source.
- Policy version, authority version, and related request/correlation IDs.
- Reason for granting, renewing, editing, or revoking at the needed data granularity.

Do not log merely `user X updated`. An investigator must distinguish changing a display name from granting tenant-wide approval authority.

### 12.1. Explaining effective permission sources

When a subject has a capability, the system should let authorized administrators trace the corresponding assignment or inheritance path. This helps uncover excess roles, mis-merged scopes, and incomplete revocations.

That information is also sensitive. Do not expose full role, group, and administrator structures to arbitrary users just to aid debugging.

### 12.2. Logging denials

Blocked self-grants, out-of-scope grants, duty conflicts, or stale-specification uses should be recorded according to system observability requirements.

If logging denials inside a transaction would roll back, use an appropriate mechanism so traces are not lost. Audit failures must never become a reason to allow role grants.

Do not log tokens, secrets, or unnecessary personal data. Use references and reason codes sufficient for diagnosis while limiting response details per caller permissions.

### 12.3. Periodic reviews based on ongoing need

Long-lived assignments need an accountable owner and periodic confirmation of ongoing need per organizational policy. Cleaning unused roles, inspecting inheritance sources, and handling staff transfers curb accumulated privileges.

Reviews do not replace real-time checks when performing actions. A recently revoked permission must still stop taking effect per commitment rather than waiting for the next review cycle.

## 13. Testing flawed role-assignment paths

| Scenario | Expectation |
|---|---|
| Business-role holder tries to assign that role to others without admin authority | Denied |
| Assignment admin permitted to grant a role they cannot personally use | Valid flow works per administrative policy |
| Department A admin grants department B scope or wildcard | Cannot expand beyond permitted scope |
| Granting role to subject outside tenant or with inactive membership | Does not activate violating conditions |
| Requester self-approves sensitive role via another account of same person | Does not bypass independence condition |
| Forged body `approvedBy`, `status`, `grantorId` | Does not replace authoritative data |
| Editing scope, limit, or duration after approval | Old approval does not authorize new specification |
| Two assignments with different scopes/limits | Not merged into cross-permissions broader than each assignment |
| Conflicting role received indirectly via group or inheritance | Included in effective permissions and blocked per policy |
| Two transactions concurrently grant two conflicting roles | Cannot commit forbidden combination from reading stale snapshot |
| Editing role definition already held by users | Impact and validity evaluated under chosen version semantics |
| Adding user to privileged group | Cannot bypass eligibility, scope, or separation of duties |
| Child delegation exceeds parent scope/duration | Cannot be created beyond allowed chain bounds |
| Expiration job runs slowly | Assignment unusable after expiry even if status not yet updated |
| Direct revocation while group source remains | System reflects remaining permissions accurately, does not falsely report all access gone |
| Response lost after activation commit | Retry creates no new assignment for same intent |
| Cache or token retains stale data after revocation | Matches committed freshness guarantee, does not allow indefinitely |
| Import/provisioning missing source or requesting out-of-contract role | Does not fall back to granting a broader role |

### 13.1. Checking data and actual permissions

After a rejected command, confirm no new active assignment exists, no indirect permission source changed, and no event was emitted causing other systems to grant unintended permissions.

After a successful command, verify subject, role, scope, constraints, and time window match the specification; attempt one action inside scope and one outside scope. Seeing a row in the assignment table does not prove permission semantics are right.

### 13.2. Concurrency and time testing

Control execution scheduling so two transactions both read no conflict and both request grants. Concurrently test role-definition edits, membership revocations, or request cancellations during activation.

Use a test clock for start, expiration, and renewal. Do not just wait for a job to run and conclude durations are protected.

For locks, transactions, and constraints, test against the actual target database engine. For DTOs and identity sources, test across the actual API boundaries used by the application.

### 13.3. Positive tests to avoid over-blocking

Include valid administrators granting valid roles/scopes to eligible recipients, valid requests passing independent approval, and valid revocations/renewals per policy.

Do not write tests that only check for error responses. A policy that rejects every assignment also fails business requirements.

## 14. Self-reviewing a role assignment policy

Before deploying or extending a role type, be able to answer:

1. Who may use the role and who may administer its assignments?
2. Which subjects are eligible, in which tenants and scopes?
3. Are constraints preserved per assignment or merged into broader permissions?
4. What are the rules for duration, renewal, sub-delegation, and revocation?
5. Who must approve sensitive roles and how is self-granting via secondary accounts prevented?
6. Which specification does an approval bind to, and which changes require re-approval?
7. Do groups, role inheritance, role definitions, and provisioning create uncontrolled indirect grant paths?
8. How do transactions protect effective-permission conflicts against concurrent changes?
9. What permission sources remain after revoking one assignment, and how do caches/tokens update?
10. Can you explain who granted what to whom, why, and until when?

A sound role assignment policy controls every path that creates or alters effective permissions rather than protecting a single admin button. Every assignment must bind the right subject, scope, constraints, and validity window, with verified grant authority and business invariants still enforced at usage time.
