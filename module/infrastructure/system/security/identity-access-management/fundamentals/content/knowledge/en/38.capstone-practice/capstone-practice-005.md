# Designing an Authorization Matrix

## 1. Practice Lab Objectives

An authorization matrix describes which subject is permitted to perform which action on which resource, under which conditions. The result needs to be clear enough for business owners to confirm, developers to implement, and testers to write both allow and deny test cases.

A table with roles as rows, functions as columns, and checkmarks in cells is only a starting point. In real IAM systems, the same role may view its own records but not a colleague's records; approve in one tenant but not in another; edit a draft but not a finalized document.

After this lesson, learners need to produce a design package containing:

- A catalog of subjects, resources, and business actions.
- A conditional permission matrix that is precisely defined.
- Mandatory guardrails applied to every authorization path.
- A list of test cases with expected outcomes and expected side effects.
- How versions, role changes, and permission revocations are managed.

The overarching context is a multi-tenant expense reimbursement management application. This is an illustrative design built for the lesson; the role names, monetary thresholds, and timeouts below are decisions for the practice scenario, not universal regulations for every organization.

## 2. Problem Statement: Multi-Tenant Expense System

The application serves independent companies. Employees create expense requests; managers approve by unit; the finance team checks and dispatches payments; auditors read evidence; tenant admins manage members and roles. A separate workload sends payment instructions to the payment system.

Each request has minimal attributes:

```text
Expense
  id
  tenantId
  ownerId
  approvalUnitId
  amount
  currency
  status: DRAFT | SUBMITTED | APPROVED | REJECTED | PAID
  approvedBy
  version
```

Human identities and workload identities have different structures:

```text
Human subject
  subjectId
  identityType = HUMAN
  accountStatus
  activeTenantId
  tenantMemberships
  roleAssignments: role + tenant + scope + validity
  authenticationContext

Workload subject
  subjectId
  identityType = WORKLOAD
  workloadStatus
  authorizedTenantIds
  permissions
  credentialValidity
```

`activeTenantId` in this design is the tenant context verified by the server against an active membership. Tenant values in the URL, header, or request body are inputs to be validated, never self-proving evidence of access rights.

Business questions that must be finalized before filling in the matrix:

1. Can a manager approve employees of their current unit or the unit bound to the record at submission?
2. May the creator approve their own request if they simultaneously hold a manager role?
3. May finance edit request content or only transition payment status?
4. May a tenant admin read all vouchers?
5. Does bulk export permission automatically accompany single-record view permission?
6. When a user transfers units, how do permissions on pending requests change?

Do not leave the answers as guesswork in source code. In the practice lab, `approvalUnitId` is locked at submission; changing the approval unit must go through a controlled reassignment outside the sample matrix scope. Someone holding multiple roles is still forbidden from self-approval. Tenant admins are not implicitly permitted to read vouchers.

## 3. Separating Roles, Permissions, and Scopes

### 3.1. Roles Describe Responsibilities

| Role | Responsibility | What Must Not Be Inferred |
|---|---|---|
| `REQUESTER` | Create and track own requests | Does not have permission to view all employees' requests |
| `MANAGER` | View and decide requests within assigned units | Does not have permission to approve requests they created themselves |
| `FINANCE` | Verify approved records and request payment | May not alter record content or bypass approval |
| `AUDITOR` | Read records and evidence for auditing | May not edit, approve, or pay |
| `TENANT_ADMIN` | Administer memberships and role assignments per workflow | Does not automatically hold business permissions of the four roles above |
| `PAYMENT_WORKLOAD` | Execute valid payment instructions using a machine identity | May not log in as a human user or grant IAM permissions |

One person may receive multiple roles if the organization permits. However, roles do not form a default permission hierarchy. Do not design an inheritance chain `TENANT_ADMIN > FINANCE > MANAGER > REQUESTER` merely because the names sound higher.

### 3.2. Permissions Use a Stable Vocabulary

Name permissions by resource and business action:

```text
expense:create
expense:read
expense:update-draft
expense:submit
expense:approve
expense:reject
expense:export
payment:request
payment:execute
membership:read
membership:manage
role-assignment:request
role-assignment:approve
role-assignment:revoke
audit-event:read
```

Do not use a single `expense:write` permission for all editing, approving, and paying. These actions have different conditions, accountable actors, and risk levels. Nor should an `admin` permission be used as an exception bypassing all checks.

An endpoint is where an action is invoked, not the full meaning of a permission. `POST /expenses/{id}/approve` and a consumer handling an approval message must both enforce the same `expense:approve` rules.

### 3.3. Scope Is Part of Role Assignment

Example assignments:

```text
alice -> REQUESTER, tenant=T-A
bob   -> MANAGER, tenant=T-A, approvalUnits=[U-10], limit=50_000_000 VND
carol -> FINANCE, tenant=T-A
sam   -> TENANT_ADMIN, tenant=T-A
svc-pay-a -> PAYMENT_WORKLOAD, tenants=[T-A], permissions=[payment:execute]
```

If Bob is also a manager at `T-B`, that is a separate assignment with its own scope and validity period. Permissions at `T-A` must not be used to handle `T-B` records.

In the example, all requests requiring approval use VND. If supporting multiple currencies, comparison rules, exchange rate sources, and rate lock timestamps must be defined. Do not compare two numbers in different currencies as though they were equivalent.

## 4. Defining Conditions Before Building the Table

Use short symbols in the matrix, but every symbol must have complete content. A cell reading `ALLOW IF OWNER` is meaningless without agreeing who the owner is and where that data comes from.

### 4.1. General Conditions

| Code | Meaning in the Practice Scenario |
|---|---|
| `H` | Human identity is authenticated; account is active; tenant membership and role assignment are valid |
| `W` | Workload identity is authenticated; workload and credential are valid; matches audience or intended target per chosen auth mechanism |
| `T` | Resource's tenant equals server-verified tenant; role/permission applies to that exact tenant |
| `O` | `subjectId == expense.ownerId`; owner is read from trusted record |
| `U` | `expense.approvalUnitId` is within the unit scope of an active manager assignment |
| `N` | `subjectId != expense.ownerId`; forbids self-deciding own request |
| `L` | Record's amount and currency are within the granted approval limit |
| `F` | Step-up authentication evidence satisfies requirements of the sensitive action |
| `X` | Holds dedicated export permission, approved purpose, and appropriate export limits |

For workloads, `T` is evaluated via the payment instruction's tenant and the workload's authorized tenant set, not via human user memberships. The same symbol describes the same tenant boundary, though the attribute source differs by identity kind.

In the sample design, `F` requires a system-accepted MFA method and evidence of an authentication event satisfying that requirement within the last 10 minutes. Do not use token issuance time in place of when the user actually completed step-up authentication; a refresh token can mint a new access token without a new MFA event.

### 4.2. Business State Conditions

| Code | Condition |
|---|---|
| `DRAFT` | Record is in draft state |
| `SUBMITTED` | Record has been submitted and is awaiting decision |
| `APPROVED` | Record has been approved and not yet paid |
| `SEALED` | Record belongs to the audit-preserved state set: `APPROVED`, `REJECTED`, `PAID` |
| `VALID_REQUEST` | Payment instruction references an approved record, exact amount/recipient, and no prior successful payment |
| `GOVERNED` | Role assignment satisfies approval workflow, delegation scope, and anti-self-escalation constraints |

Conditions in a cell combine with logical AND unless OR is explicitly written. `O ∨ (U ∧ N)` differs from `(O ∨ U) ∧ N`. Even a single misplaced parenthesis can strip creators of read access or allow managers to self-approve.

## 5. Business Authorization Matrix

In the table below, `—` means that role does not provide a granting path for the action. It is not a separate explicit deny rule that could accidentally override another role. The mandatory guardrails in the following section act as blocking conditions across all granting paths.

Every human-allowed cell additionally requires `H ∧ T`. When creating a resource that does not yet have a tenant on the record, the server assigns tenant and owner from the verified context; never take those two values directly from the request body.

| Action | REQUESTER | MANAGER | FINANCE | AUDITOR | TENANT_ADMIN |
|---|---|---|---|---|---|
| `expense:create` | Allow | — | — | — | — |
| `expense:read` | `O` | `U` | `APPROVED ∨ PAID` | `SEALED` | — |
| `expense:update-draft` | `O ∧ DRAFT` | — | — | — | — |
| `expense:submit` | `O ∧ DRAFT` | — | — | — | — |
| `expense:approve` | — | `U ∧ N ∧ L ∧ SUBMITTED ∧ F` | — | — | — |
| `expense:reject` | — | `U ∧ N ∧ SUBMITTED ∧ F` | — | — | — |
| `expense:export` | — | — | `(APPROVED ∨ PAID) ∧ X ∧ F` | `SEALED ∧ X ∧ F` | — |
| `payment:request` | — | — | `APPROVED ∧ F` | — | — |
| `membership:read` | — | — | — | — | Allow |
| `membership:manage` | — | — | — | — | `GOVERNED ∧ F` |
| `role-assignment:request` | — | — | — | — | `GOVERNED ∧ F` |
| `role-assignment:approve` | — | — | — | — | `GOVERNED ∧ F` |
| `role-assignment:revoke` | — | — | — | — | `GOVERNED ∧ F` |
| `audit-event:read` | — | — | — | Business events within tenant | Identity admin events within tenant |

This is the chosen matrix for the practice lab, not the sole valid answer. For instance, the manager role may read records in the unit even if self-created, yet still may not approve or reject those records. Read limits for finance and auditors must also be confirmed against actual business needs, not inferred from role names.

Export permission is a permission over a dataset: each record must still satisfy the corresponding read condition. Holding `expense:export` does not mean exporting drafts, other tenants' records, or fields masked in the read view.

The matrix for workloads is kept separate:

| Action | PAYMENT_WORKLOAD | Additional Condition |
|---|---|---|
| `payment:execute` | `W ∧ T ∧ VALID_REQUEST` | Only accepts instructions from authenticated channels and authorized workflows |
| `expense:read` | — | Minimal payment inputs supplied via instruction, no free-form read API |
| `expense:approve` | — | Workload must not create approval conditions for its own payment instruction |
| All IAM operations | — | Does not manage users, memberships, or role assignments |

If a workload needs extra data to execute, design a clearly scoped read permission or expand the trusted payload; do not solve it by granting the workload a tenant administrator role.

## 6. Mandatory Guardrails and Combining Multiple Roles

### 6.1. Decision Rule

One way to express the practice lab policy:

```text
ALLOW if and only if:
  required input data is valid and from trusted sources
  AND all mandatory guardrails pass
  AND at least one matching granting path in the matrix applies

All other cases: DENY
```

For example, Alice holds both `REQUESTER` and `MANAGER`. For Alice's own request, the manager path denies approval because `N` is false. No requester path grants `expense:approve`, so the outcome is deny. Never write an `if manager then allow` branch before checking self-approval.

The lesson chooses the rule "mandatory blocking conditions are evaluated before allowing paths." This is a design choice for the example; when using a policy engine, configure the corresponding rule-combining algorithm rather than assuming every engine behaves identically.

OWASP recommends deny-by-default, checking permissions on every request, and evaluating permissions against the exact target object. These principles underpin the general conditions here. [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)

### 6.2. Never Cross Tenant Boundaries

A user with permissions in tenant A sending a URL containing a tenant B record ID must be denied, even if role names are identical across both tenants. Child resources such as receipt images, attachments, and download paths must also link back to the tenant and parent object for permission evaluation.

Do not filter by tenant only on list screens while skipping checks on detail endpoints. File previews, CSV exports, report downloads, searches, statistics, and background task handlers all fall within design scope.

### 6.3. No Self-Escalation or Self-Approval

`GOVERNED` needs to be broken down into testable rules. For this model:

- A role-grant requester must not self-approve the same request.
- The beneficiary must not be the approver of that assignment.
- The approver must hold authority for the exact role type and requested scope.
- Requests to grant `TENANT_ADMIN` require approval by another authorized administrator; single-admin situations must use a predefined separate recovery workflow.
- Scopes or limits must not be granted beyond delegated authority.
- Membership operations must not be used as a backdoor to alter role assignments, create unauthorized alternate identities, or take over another account.
- Revoking the last administrator is blocked in normal flows to avoid stranding tenant administration; exceptions must go through a separate recovery workflow.

Do not create a generic user-update endpoint accepting all fields from JSON and allowing simultaneous modification of display name, tenant, roles, and limits. Profile management permission does not imply permission to manage authorization-deciding attributes.

### 6.4. Business State and Atomicity

`expense:approve` is only valid on records currently in `SUBMITTED`. Between checking permissions and writing the outcome, another transaction might change the state or amount.

Bind the update to the checked version and state, such as a conditional update:

```sql
UPDATE expense
SET status = 'APPROVED',
    approved_by = :actor_id,
    version = version + 1
WHERE id = :expense_id
  AND tenant_id = :tenant_id
  AND status = 'SUBMITTED'
  AND version = :checked_version;
```

This SQL only illustrates protecting state transitions; it does not replace checking roles, unit scopes, limits, MFA, and anti-self-approval. If the updated row count is 0, do not report approval success; handle conflict per the API contract.

Similarly, `payment:execute` needs deduplication mechanisms and linkage between the payment instruction and the approved record. Authorization answers "who may request", while transactional consistency and idempotency protect executing exactly one valid business operation.

## 7. From Matrix to Enforcement Point

A minimal authorization decision requires four groups of data:

```text
subject   = identity and active permission assignments
resource  = object and attributes loaded by server
action    = action mapped by endpoint or handler
context   = verified tenant, time, authentication evidence
```

Approval request processing flow:

```mermaid
flowchart TD
    A[Request to approve a submission] --> B[Authenticate identity and tenant context]
    B --> C[Load record within allowed tenant]
    C --> D[Check role, scope, owner, limit, state, and MFA]
    D --> E{Allowed?}
    E -->|No| F[Deny and record appropriate event]
    E -->|Yes| G[Conditional update by state and version]
    G --> H[Record decision, outcome, and policy version]
```

If using a separate PDP for decisions and a PEP at the service for enforcement, the PEP must still block the operation when the decision does not allow it. Placing decision logic outside the service does not automatically ensure every endpoint and consumer calls it. [OWASP Authorization Patterns Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Patterns_Cheat_Sheet.html)

The Java pseudocode below illustrates an approval branch. Types `Subject`, `Expense`, `Context`, `Decision`, and role-lookup helpers are design notation, not a complete library:

```java
Decision canApprove(Subject subject, Expense expense, Context context) {
    if (!subject.isActiveHuman()
            || !context.hasVerifiedTenantMembership()) {
        return Decision.deny("INACTIVE_OR_INVALID_SUBJECT");
    }

    if (!expense.tenantId().equals(context.verifiedTenantId())) {
        return Decision.deny("TENANT_MISMATCH");
    }

    if (subject.id().equals(expense.ownerId())) {
        return Decision.deny("SELF_APPROVAL_FORBIDDEN");
    }

    if (expense.status() != SUBMITTED) {
        return Decision.deny("INVALID_RESOURCE_STATE");
    }

    if (!context.hasRequiredRecentMfa()) {
        return Decision.deny("STEP_UP_REQUIRED");
    }

    boolean hasMatchingGrant = subject.activeManagerAssignments(
            context.verifiedTenantId(), context.now()).stream()
        .anyMatch(grant ->
            grant.approvalUnits().contains(expense.approvalUnitId())
            && grant.currency().equals(expense.currency())
            && expense.amount().compareTo(grant.limit()) <= 0);

    return hasMatchingGrant
        ? Decision.allow("MATCHING_MANAGER_GRANT")
        : Decision.deny("NO_MATCHING_GRANT");
}
```

Note that each assignment must independently satisfy both unit scope and limit. Never combine scope from a first assignment with a higher limit from a second assignment to synthesize an ungranted combined permission. The code above must still be paired with trusted data loading, transaction protection, and system-wide guardrails in real implementation.

On denial, internal diagnostic reason codes need not be returned verbatim to the client. The API needs a consistent response contract; if using `404` to conceal out-of-scope resource existence, test that no data leaks through body content, timing, or secondary endpoints. Never treat returning `403` or `404` as sole proof that the operation was prevented.

## 8. Representing Policies for Both Humans and Machines

The human-readable matrix needs to link to rules and test cases with stable identifiers. An internal structure like the following can be used:

```yaml
policyVersion: expense-authz-1
ruleId: EXPENSE_APPROVE_MANAGER
subjectType: HUMAN
role: MANAGER
action: expense:approve
resourceType: Expense
effect: ALLOW
allOf:
  - account_and_membership_active
  - role_assignment_active_in_verified_tenant
  - resource_in_verified_tenant
  - approval_unit_in_same_assignment_scope
  - amount_within_same_assignment_limit
  - actor_is_not_owner
  - expense_is_submitted
  - required_recent_mfa
owner: expense-process-owner
testCases:
  - AP-01
  - AP-02
  - AP-03
  - AP-04
  - AP-05
  - AP-06
  - AP-07
  - AP-08
  - AP-09
```

This is an illustrative schema, not standard syntax of a policy engine. Condition names must link to concrete definitions, data sources, and missing-data handling. A YAML file containing the word `ALLOW` provides no protection if the service has not loaded, tested, and enforced it.

OWASP presents storing the matrix in machine-readable format and using it as input for integration testing. This practice lab applies that idea using the illustrative schema above; it does not require picking the same format or tool. [OWASP Authorization Testing Automation](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation.html)

Do not let the test suite merely call the policy function itself and use its output as the expected answer. Expected answers must derive from approved business rules; otherwise, a policy bug can simultaneously corrupt both enforcement and tests while the test suite stays green.

## 9. Test Data and Test Case Design

### 9.1. Minimal Dataset

Create two tenants `T-A`, `T-B`; two units `U-10`, `U-20` in `T-A`; requester Alice; another requester David; manager Bob scoped only to `U-10`; one person who is both requester and manager; finance user Carol; an auditor; tenant admin Sam; and workload `svc-pay-a` allowed only on `T-A`.

Prepare separate records for each case to avoid execution-order dependencies. Include drafts, pending approvals, over-limit requests, approved records, paid records, and tenant B records. Using unguessable ID formats does not substitute for testing out-of-scope IDs.

### 9.2. Allow and Deny Cases

| ID | Scenario | Expected Result |
|---|---|---|
| AP-01 | Bob approves Alice's record, right tenant, right unit, under limit, `SUBMITTED`, fresh MFA | Allowed; transitions to `APPROVED` exactly once |
| AP-02 | Same as AP-01 but record is in `T-B` | Denied; does not disclose content or alter state |
| AP-03 | Same as AP-01 but `approvalUnitId = U-20` | Denied due to out-of-management-scope |
| AP-04 | Person holding both REQUESTER and MANAGER self-approves own record | Denied even though manager assignment is valid |
| AP-05 | Bob approves amount exceeding limit by one smallest currency unit | Denied; also test exact boundary equal to limit |
| AP-06 | Bob approves record already `PAID` | Denied; does not create a new approval decision |
| AP-07 | Bob has a fresh access token but expired MFA evidence | Does not execute approval; requires completing step-up per app flow |
| AP-08 | MANAGER role was revoked but old token still carries the role | Denied within committed revocation latency bound |
| AP-09 | Two separate assignments whose scope and limit do not match together | Denied; do not merge attributes to create new permission |
| RD-01 | Alice reads David's record within the same tenant | Denied unless another granting path exists |
| RD-02 | Sam holding only TENANT_ADMIN reads expense vouchers | Denied because IAM admin does not grant business read access |
| EX-01 | Carol has read permission but lacks dedicated export permission | Export denied, still allowed to view valid records |
| EX-02 | Auditor exports `SEALED` records, with X and valid MFA | Exports only records/fields within granted scope |
| IAM-01 | Sam requests and self-approves FINANCE grant for himself | Denied; produces no active role assignment |
| IAM-02 | Admin alters role via member profile update endpoint | Reject fields outside endpoint's authority |
| WL-01 | `svc-pay-a` executes valid instruction for `T-A` | Allowed, records outcome, and prevents duplicate execution |
| WL-02 | `svc-pay-a` receives structurally identical instruction for `T-B` | Denied as outside authorized tenants |
| WL-03 | Workload invokes approval or role-granting operation | Denied because no granting path exists |
| RC-01 | Record changes version after authorization check | Does not write successfully on stale data; returns appropriate conflict |

For every denied case, inspect both response and post-request state: record untouched, no export file generated, no payment message emitted, no role assignment granted, and no usable download URL created. A handler returning an error after already emitting an event still violates authorization control objectives.

### 9.3. Testing Different Access Paths

One action can have multiple entry points: REST, GraphQL, batch import, background tasks, or admin tools. Build a mapping table from each entry point to action and enforcement point, then test the paths that actually exist in the system.

For lists, searches, and statistics, test that filtering happens before pagination and that total counts, facets, or aggregates do not leak out-of-scope information. For async exports, test permissions at job creation and result download; specify clearly whether revoking permissions mid-job cancels the job or blocks download.

There is no need to multiply every dimension into a massive Cartesian product. Start with one valid case per allowing path, then toggle each mandatory condition one by one to prove it has effect. Add error-prone combinations like multiple roles, multiple scope assignments, tenant switching, and concurrent state changes.

## 10. Permission Lifecycle and Decision Data

The matrix describes policy; role assignments, memberships, management relationships, and account state are data changing over time. A design valid only at login time is insufficient.

Define the authoritative source and update timing for each attribute:

| Attribute | Authoritative Source in Example | Changes to Handle |
|---|---|---|
| Account status | Identity service | Lock or offboarding |
| Tenant membership | Application membership store | Leaving tenant, suspended membership |
| Role and scope | Permission assignment store | New grant, expiration, revocation, limit change |
| Resource owner and tenant | Business store | Resource creation; ownership transfer only via allowed business flow |
| Locked approval unit | Request record | Controlled reassignment |
| MFA evidence | Verified authentication result | Step-up window expiration |
| Record state and version | Business store | Submission, approval, payment, concurrency conflicts |

If caching allow decisions, cache keys must reflect all relevant inputs; caching by `userId + role` fails to distinguish tenant, action, object, and state. TTL and invalidation must align with revocation requirements. Do not claim instant revocation if the system still accepts stale tokens or caches for some period.

For the practice lab, the team must declare a concrete commitment, e.g., all services stop accepting revoked roles within at most 60 seconds. Then test actual elapsed time from revocation to first denial. This number is a sample design requirement, not a default met by all IAM systems.

Do not log tokens, secrets, voucher images, or sensitive content in audit logs. Decision records can include timestamp, actor, identity type, tenant, action, appropriate resource ID, outcome, reason code, policy version, and correlation ID. Reading logs also requires scope; an overly broad audit API can become a bypass to read data blocked at business APIs.

## 11. Managing Matrix Changes

Every permission change should be treated as a change in system behavior. Matrix versions should travel with policy versions, lists of affected endpoints/handlers, and related test cases.

Example new request: "Managers can export all records in their unit." Before adding an allow mark, lock down which states can be exported, which fields are masked, volume limits, step-up requirements, result download permissions, and how to handle a manager losing scope while export is running.

Suggested workflow for the practice team:

1. Business owner states the need and explains required data scope.
2. Team updates matrix cells, conditions, and relevant guardrails.
3. Data and security owners review the exact changed parts.
4. Developers update policies and affected enforcement points.
5. Testers add allow, out-of-scope, and revocation cases.
6. Deploy by version, monitor anomalous denials, and maintain a rollback plan.

When adding a new action, keep deny-by-default until a confirmed granting path exists. Do not automatically assign the new action to all existing roles just to avoid breaking a release.

## 12. Exercise and Completion Criteria

Extend the design with a `DELEGATE_MANAGER` role: allowed to approve on behalf of another in one unit, for a finite duration, with a limit no higher than the delegator's. The delegate still may not approve their own records. Revoking delegation must take effect within the team's declared deadline.

Submission deliverables include an updated matrix, scope and condition definitions, three allowed examples, at least six denied examples, plus an explanation of how to avoid combining one delegation's scope with another delegation's limit. Include an exact boundary expiration test case and a case where delegation is revoked while the recipient still holds an active session.

The design meets requirements when someone outside the team can consistently answer the following questions from the documentation:

- Who may do what, on which objects and tenants?
- Which attributes determine permissions and from which sources are they obtained?
- How are multiple roles or multiple assignments combined?
- Could anti-self-approval and anti-self-escalation rules be bypassed by any granting path?
- Where are lists, attachments, exports, background tasks, and workloads controlled?
- After revoking a permission, within how long will requests be denied?
- Which test cases prove each condition and also verify side effects?

A good authorization matrix is not judged by the number of checkmarks. It is judged by whether every allowed path has a business justification, clear scope, defined enforcement point, and test evidence; and all cases outside those paths consistently yield denial.
