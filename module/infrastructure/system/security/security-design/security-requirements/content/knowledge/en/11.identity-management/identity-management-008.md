# Role assignment

## 1. Role assignment is a privilege-granting decision

Role assignment binds a defined role to an identity within a specific scope and timeframe. For example, "Lan has the payment approver role" is insufficient for safe implementation. The system still needs to know which organization Lan belongs to, which units Lan may approve payments for, who approved granting the role, when permissions begin, and when they must be revoked.

In security requirements design, role assignment must answer:

- Who receives the role and from which source is that identity identified?
- What does the role mean, and which version or permission set does it belong to?
- In which tenant, project, unit, or resource group do permissions apply?
- What are the grant conditions, approver, and approval evidence?
- When do permissions take effect, and upon what expiration or event are they revoked?
- Which component enforces the decision and how is the entire permission propagation path verified?

This translates goals like "only authorized staff may approve disbursements" into requirements that can be specified, implemented, and tested. A row in a user–role join table is only part of the solution.

### Distinguishing nearby concepts

| Concept | Primary question | Example |
|---|---|---|
| Role definition | Which capabilities does the role include? | `payment_approver` may submit payment approval decisions |
| Role assignment | Which identity receives the role, where, and when? | Lan receives `payment_approver` at company C01 for 30 days |
| Authentication | Who is making the request? | Current session authenticated Lan's identity |
| Authorization | Is the current request permitted? | May Lan approve payment P17 right now? |
| Access review | Are granted permissions still appropriate? | Business owner reconfirms Lan's permissions |

A valid assignment does not guarantee every action is allowed. Authorization decisions may also check resource state, limits, transaction creator, authentication conditions, or other business constraints.

## 2. Modeling a complete assignment

An assignment can be modeled as:

```text
Assignment =
    identity
  + role
  + scope
  + validity
  + provenance
  + approval evidence
  + lifecycle state
```

Components cannot substitute for one another. "Approved by department head" does not specify scope; "belongs to accounting group" does not by itself prove the person may receive the payment approval role.

### 2.1. Identity must be stable with a clear source

Never use display name or email as the sole key of an assignment. Those attributes can change or be reused. Designs need a stable identifier, such as an `identitySource` and `subjectId` pair, plus tenant constraints if identities are managed per tenant.

A requirement can read:

> Every role assignment must reference an identity by an identifier that is non-reusable within the corresponding authoritative source. Changing email or display name must not transfer permissions to another identity.

Role recipients may be human users, service accounts, or workloads. Each type needs separate policies. Service accounts have no HR departure event like employees, yet still require owners, usage purposes, and permission-termination events.

### 2.2. Scope is a mandatory component of permissions

Roles with the same name may exist across many scopes. For instance, `project_admin` in project A is not inherently administrator of project B.

Scope specifications must clearly state:

- Scope type: tenant, organization, project, or specific resource.
- Scope identifier and relationship to tenant.
- Inheritance rules: does an organization-level grant cascade to child projects?
- Handling when a resource moves to another organization or project.
- Whether global roles are allowed, who may grant them, and who may receive them.

Never use an empty value to implicitly mean "everywhere." If global roles exist, global scope must be a named option with its own approval policy.

### 2.3. Roles can change after the grant date

Suppose today `support_agent` allows only reading tickets. Next week, an admin adds customer-data export permissions to that role. Old assignments may immediately inherit new capabilities even though nobody created new assignments.

Hence role assignment policies must align with role change management. Two common modeling approaches exist:

| Modeling approach | Meaning for existing assignments | What must be specified |
|---|---|---|
| Reference actively maintained role | Assignments inherit the role's current permission set | Review and approval workflow when a role gains permissions |
| Bind to role version | Assignments bind to a specific permission-set version | Conditions to migrate to new versions and maintaining old versions |

Do not assume the second approach is always needed. What matters is stating the choice and controlling privilege expansion. Simply storing a `roleVersion` field for historical lookup does not mean the system enforces permissions against that version.

## 3. Sources forming role assignments

Permissions can originate from many sources. During inventory or revocation, checking only direct assignments misses derived permissions.

| Source | How it forms | Risks to control |
|---|---|---|
| Direct grant | Approved request for an identity | Wrong role, wrong scope, or unbounded duration |
| Group membership | Role mapped from group | Group membership changes alter permissions |
| Attribute rules | Role derived from unit, position, or contract | Wrong attributes or unauthorized data source edits |
| Federation | Receiving role or group claims from external identity source | Trusting claims from unpermitted sources or tenants |
| Temporary activation | Eligible identity requests enabling a role for a window | Confusing eligible status with active effective permissions |

Every permission-granting path must carry provenance: why the identity holds this role and which source maintains it. When a role has multiple simultaneous sources, deleting one source does not necessarily eliminate effective permissions.

For example, Minh holds `report_reader` both via direct grant and via membership in `regional_auditors`. Removing the direct assignment still leaves permissions from the group. Admin UIs must show both sources, while revocation workflows must distinguish:

- Revoking a specific assignment.
- Removing every role-granting path within a designated scope.
- Suspending the identity to block use of effective permissions per suspension policy.

These three operations have different blast radii and require different admin privileges.

## 4. Separating requester, approver, and executor

A role-granting workflow usually involves at least four parties:

1. Requester: proposes granting the role and provides justification.
2. Recipient: the identity receiving permissions.
3. Approver: confirms necessity within their area of responsibility.
4. Enforcer/executor: creates or activates the assignment once policies are satisfied.

Requester and recipient may be the same person. For sensitive roles, the recipient must not simultaneously approve their own privilege grant.

### 4.1. Role-granting authority is a separate privilege

Holding a business role does not imply authority to grant that role to others. A payment approver cannot inherently appoint new payment approvers.

Specifications for role-granting privilege must define a constraint set:

```text
GrantAuthority =
    roles allowed to grant
  + scopes allowed to manage
  + recipient constraints
  + maximum duration
  + required approvals
```

Saying "admins may manage roles" is too broad. A concrete specification reads:

> Project admins may grant only delegated roles within projects they administer; they must not grant tenant-admin roles, expand scope to other projects, or bypass approvals for sensitive roles.

This constraint must be checked server-side when creating or activating assignments. UI dropdowns aid usability, not security boundaries.

### 4.2. Approvals must bind to exact request content

An approval must bind to a specific version of the request covering recipient, role, scope, duration, and related conditions. If these contents change, the system must determine whether the old approval remains valid or requires re-approval.

For example, an initial request seeks read access in project A for three days. If post-approval the requester alters it to tenant-wide admin access for one year while keeping the old approval signature, the process loses meaning.

Before activation, the system must also recheck things that may have changed: whether the identity was suspended, whether the approver still holds authority, whether the role remains grantable, and current permission conflicts.

## 5. Lifecycle and validity windows

Never equate "approved" with "currently having permissions." A request may be approved today yet start only next week.

An illustrative lifecycle model:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Rejected: Not approved
    Requested --> Approved: Sufficient approvals
    Approved --> Scheduled: Waiting for start time
    Approved --> Active: Activation conditions met
    Scheduled --> Active: Time reached and rechecks pass
    Approved --> Cancelled: Cancelled before activation
    Scheduled --> Cancelled: Cancelled before activation
    Active --> Expired: Expired
    Active --> Revoked: Revoked
```

This is a reference model. Systems may store requests and assignments in two separate objects: the request reaches `Approved`, then spawns a `Scheduled` or `Active` assignment. Whichever model is chosen, state clearly which states actually confer permissions and which serve workflow tracking only.

With time represented by absolute timestamps, a validity rule can be:

```text
effective(assignment, now) =
    assignment.state == ACTIVE
    AND assignment.validFrom <= now
    AND now < assignment.validUntil
    AND identity is enabled
    AND assignment scope matches target
    AND applicable policy constraints pass
```

The half-open interval `[validFrom, validUntil)` clearly defines behavior right at expiration. This is only the condition for one role-granting path; the final authorization decision must evaluate other granting paths and applicable deny rules.

### Expiring permissions must not rely solely on cleanup jobs

A background job can flip `Active` to `Expired` and update the UI. However, if that job lags, permission enforcement systems must still reject using the assignment past `validUntil` per the chosen time model.

Renewal is also a new privilege decision regarding duration. Editing an expiration date must not become a bypass around duration caps or initial approvals.

For emergency permissions, policies must define activation triggers, short durations, justification requirements, alert recipients, and post-use reviews. Never turn "emergency" into indefinite privilege or the ability to disable auditing.

## 6. Least privilege and separation of duties

### 6.1. Granting least privilege needed

Valid requests must choose roles and scopes fitting the duty at the right privilege level, rather than picking the broadest grantable role.

For example, a contractor needs to view reports for project A for seven days. Requesting indefinite `tenant_admin` is not equivalent to requesting `report_reader` on project A for the contract window.

Systems can assist via approved role catalogs, max durations, duty-based suggestions, and rejecting overly broad scopes. Automated suggestions never replace approval authority.

### 6.2. Role conflicts must be scoped

Separation of duties prevents one subject from accumulating capabilities that should not coexist.

For instance, policy forbids a person from holding both supplier bank-account editing and payment approval roles within the same company. To make this testable, clarify:

- Are conflicts checked per company or across the entire tenant?
- Are roles from groups and inheritance included?
- Are approved, pending-activation, and overlapping-validity assignments included?
- When policy changes, how are existing assignments handled?
- Are exceptions permitted, who approves them, and when do exceptions expire?

Conflicts cannot be detected accurately by checking role names alone without scope and time. Two conflicting roles in the same scope with disjoint validity windows may be treated differently by policy than simultaneously effective ones.

### 6.3. Static separation does not replace transaction-level checks

The rule "an invoice creator cannot approve that same invoice" depends on a specific transaction. One person may validly hold both creation and approval capabilities yet never perform both on the same invoice.

This is operation-time authorization control, unsolvable solely through role assignment checks. Security requirements must place enforcement accurately: role-granting controls privilege combinations; transaction-level decisions control actor-to-business-object relationships.

## 7. Concurrent grants, retries, and consistency

### 7.1. Two individual requests can create a forbidden combination

Suppose an identity holds neither of two conflicting roles. Two admins simultaneously submit requests for each role:

```text
Request A: reads current permissions → sees no role B → allows role A
Request B: reads current permissions → sees no role A → allows role B
Result: identity holds both conflicting roles simultaneously
```

Thus "check conflicts before writing" fails unless check and write share appropriate consistency guarantees. Specifications should require preserving business invariants under concurrent transactions. Locking, transaction isolation levels, optimistic versioning, or serialization mechanisms are implementation choices; whichever is chosen must prove the invariant holds.

If assignments originate from independent systems, define where decisions aggregate and how periods before convergence are handled. System-wide conflicts cannot be prevented solely by a unique constraint inside one local table.

### 7.2. Retries must not create extra permissions or extend validity

Granting APIs are often retried after lost responses. A request processed successfully without the client receiving the answer may be sent twice.

An idempotency requirement may state:

> Within the request-key retention window, retries with the same key and content must return the same business result, spawn no additional assignments, and never recalculate validity from the retry timestamp. Same key with different content must be rejected.

Specify key scope and retention window, e.g., per tenant and caller. Idempotency keys do not replace caller privilege checks and do not deduplicate identical assignments arriving from two independent requests.

## 8. Permission revocation must traverse the entire enforcement path

Role assignment does not end at deleting a record. Permissions may already live inside tokens, login sessions, caches, or target systems.

```text
Assignment source
    → identity management system
    → identity / token / group source
    → decision cache
    → authorization check service
    → action on resource
```

Depending on architecture, some components may not exist or may be merged. Specifications still need to identify which points can keep permitting old access after the assignment source changes.

### 8.1. Defining exact revocation deadlines

"Revoke immediately" is too vague in distributed systems with tokens or caches. A measurable requirement defines start event, deadline, and observation points.

The following uses illustrative figures for a hypothetical business system, not thresholds applicable to all systems:

> From time `T0` when a revocation decision commits at the authoritative assignment source, within at most 60 seconds, all new authorization decisions across services in scope must deny permissions derived solely from the revoked assignment. This property must be tested against sessions, tokens, and caches created before `T0`.

If a token embeds roles and services trust it until expiry 30 minutes later, updating only the assignment store fails the 60-second limit. Design must add status checks, invalidation, or refreshes matching the chosen requirement.

Cross-system clocks, event propagation lag, and cache TTLs must fit inside the latency budget. Without measuring `T0` and decision timestamps at target services, meeting the bound is hard to prove.

### 8.2. Distinguishing new decisions from in-flight work

Revoking permissions does not undo already-executed operations. For long-running or queued tasks, explicitly decide:

- Are permissions checked on submission, on worker pickup, or before each sensitive step?
- May a job started before revocation continue running?
- Are there irreversible execution points needing permission rechecks?
- Who may cancel or compensate a job that already produced effects?

For example, data export privileges are revoked while a job sits in the queue. If policy requires rechecking before performing export, the job must be denied even though the user held permissions when submitting it.

### 8.3. Unreachable permission sources

For sensitive actions, requirements may stipulate denying when assignment data exceeds allowed staleness and cannot refresh. Specify both the staleness limit and how it is measured, rather than writing vague "fail closed."

If less sensitive actions may rely on stale data for availability, exceptions need clear scope and duration. Never let individual services pick inconsistent fallback behaviors without architectural decisions.

## 9. Example specification for a multi-company payment system

Suppose a tenant manages multiple companies. Each company has report readers, supplier-info editors, and payment approvers.

The security objective is ensuring only currently accountable staff perform financial actions, sensitive privileges carry approval evidence, and actions never exceed assigned company scope.

### 9.1. Illustrative assignment data

```json
{
  "assignmentId": "asg-7012",
  "tenantId": "tenant-17",
  "subject": {
    "identitySource": "workforce-directory",
    "subjectId": "person-2048"
  },
  "roleId": "payment-approver",
  "scope": {
    "type": "COMPANY",
    "id": "company-01"
  },
  "state": "ACTIVE",
  "validFrom": "2026-01-01T00:00:00Z",
  "validUntil": "2026-01-31T00:00:00Z",
  "source": {
    "type": "APPROVED_REQUEST",
    "requestId": "req-9981",
    "requestRevision": 2
  },
  "approvalEvidenceId": "approval-6621",
  "policyVersionEvaluated": "role-assignment-policy-12"
}
```

This is a data model explaining requirements, not a mandatory public API. Fields like `state`, provenance, and approval evidence must be set or verified by authoritative components; never trust client-declared values. The system must also verify `company-01` truly belongs to `tenant-17`.

`policyVersionEvaluated` records the policy evaluated at grant time. It does not exempt the assignment from future policies or skip current authorization checks.

### 9.2. Verifiable requirements set

Numbers in this table belong to this example; real systems must pick values matching accepted risk and operational capabilities.

| ID | Requirement | Verification evidence |
|---|---|---|
| RA-01 | Only active identities in permitted sources may receive effective assignments | Request to grant a suspended identity is denied; yields no effective permission |
| RA-02 | Every assignment must have valid tenant and scope; company scope must belong to that tenant | Modifying `scope.id` to a company in another tenant is rejected server-side |
| RA-03 | Company admins may grant only delegated roles within companies they manage | Calling API directly to grant tenant roles or another company's roles is denied |
| RA-04 | Payment approval roles require an independent approver with authority in the receiving company | Self-approval or approval from another company fails activation eligibility |
| RA-05 | Approvals must reference the exact request version; editing recipient, role, scope, or duration post-approval forces re-evaluation | Modifying any protected field cannot use the old approval to activate |
| RA-06 | Temporary payment approval roles cannot exceed 30 days; renewals follow corresponding approval workflows | Validity periods over 30 days are denied even via API calls bypassing UI |
| RA-07 | Before `validFrom` or at/after `validUntil`, assignments confer no permissions | Test timestamps before, at, and after both boundaries; lagging background jobs do not keep expired access usable |
| RA-08 | Within the same company, supplier bank-editing and payment-approval permissions cannot overlap effectively on one identity | Test direct grants, groups, inheritance, and concurrent requests; no forbidden combination created |
| RA-09 | Permissions derived solely from a revoked assignment stop being accepted for new decisions within at most 60 seconds from `T0` | Use pre-revocation sessions, tokens, and caches to measure across every service in scope |
| RA-10 | Retries with same key and content within a 24-hour idempotency window spawn no extra assignments or extend durations | Replay after lost response; same key with different payload is denied |
| RA-11 | Every request, approval, denial, activation, duration edit, and revocation has traceable audit events | Reconcile assignment, request version, actor, timestamp, outcome, and reason |
| RA-12 | Pending data export jobs must re-evaluate permissions when beginning execution | Create job while authorized, revoke before processing; job must not export data |
| RA-13 | Authorized admin UIs and APIs must show all sources generating effective permissions within viewed scope | Revoke direct source while keeping group source; output must show remaining permission from group |
| RA-14 | Before activating an approved assignment, recheck identity status, approver authority, and applicable grant constraints | Disable identity or revoke authority post-approval yet pre-activation; assignment must not activate |

One requirement may require multiple layers of evidence. For example, RA-08 must test both role-grant flows and group membership changes; testing only an "Add role" button misses alternate permission-creation paths.

## 10. Test scenarios from an abuse perspective

### Scenario A — Privilege escalation by swapping role in request

A project admin authorized to grant `project_reader` sends a request with `roleId=tenant_admin`.

Expected outcome is server-side denial based on grant authority. Create no assignment, do not silently downgrade to another role, and log the denied grant attempt with enough detail to investigate. Messages returned to callers must match their information-viewing permissions.

### Scenario B — Changing scope post-approval

A request for a role in company A is approved. The requester alters scope to company B before activation.

Expected outcome is that the edit produces a request version requiring re-evaluation; approval for company A cannot grant access in company B. If the design disallows editing approved requests, the edit must be denied and a new request required.

### Scenario C — Escalation via groups

Someone without permission to grant `payment_approver` holds permission to edit members of a group mapped to that role.

This is a real permission-granting path. Policy must restrict group administration or enforce an equivalent approval workflow. During testing, adding members via group APIs must also honor chosen role-granting and separation-of-duties constraints.

### Scenario D — Incomplete revocation

An admin deletes a direct assignment and the UI reports "revoked." The user still holds permissions from a group.

Outcomes must accurately state operation scope: direct assignment removed, effective permissions remain via group source. If the admin requested removing all permissions in scope, the workflow must resolve remaining sources or report incomplete, never reporting success for an unmet goal.

### Scenario E — Assignment expired while session stays open

User logs in before expiration, keeps the session open, then performs an action past `validUntil`.

Outcomes must obey expiration rules at enforcement points. If architecture merely embeds roles inside tokens with no way to honor expiration, that is a gap between requirement and design, not a reason to skip the test case.

### Scenario F — Conflicting roles granted concurrently

Two conflicting role requests are sent simultaneously for the same identity and company. Both begin from a state lacking either conflicting role.

Valid outcomes must never leave both assignments effective within the prohibited timeframe. Tests must observe final state and authorization decisions, not just individual request status codes.

## 11. Auditing and governance evidence

Audits serve two questions: "how did permissions change?" and "who had grounds to permit that change?". An event saying only "update user success" fails to answer.

Commonly required data includes:

- Event, assignment, and related request IDs.
- Tenant, scope, receiving identity, and identity type.
- Role, granting source, and version markers per chosen model.
- Actor, approver, and executing component identities.
- Before and after states, before and after validity windows.
- Timestamp, outcome, reason, evaluated policy, and correlation ID.
- Revocation reason or lifecycle event altering permissions.

Do not include tokens, credentials, or unnecessary personal data in audits. Policies must specify who may read audits, integrity protection, and appropriate retention periods. Grant recipients must not inherently possess ability to delete evidence of that grant.

For permission-changing transactions, define how audit events are reliably recorded or recoverable. For example, assignment state and pending audit outbox records can commit in one transaction before forwarding to the audit system. Logging only post-commit without recovery can leave un-traceable permission changes upon process crashes.

Access reviews must rely on effective permissions and provenance, not merely direct assignment lists. Reviewers also benefit from knowing whether permissions were used if available, though "unused" does not prove superfluous and "used" does not prove still appropriate.

## 12. Common specification pitfalls

| Unclear phrasing | Why hard to implement or verify | How to clarify |
|---|---|---|
| Admins may grant all roles | Fails to specify admin type and delegation boundaries | List permitted roles, scopes, recipients, and approval conditions |
| Grant permissions by department | Unclear attribute source, latency, and exceptions | State authoritative data source, mappings, change conditions, and revocation |
| Approved means having permissions | Ignores start dates, suspensions, and post-approval edit constraints | Separate approval from activation and recheck before effective time |
| Deleting user-role finishes revocation | Permissions may persist via groups, tokens, or targets | Define revocation scope, all permission sources, and propagation deadlines |
| Temporary permissions auto-expire | Missing boundary timing and behavior when background jobs lag | Define validity intervals and check at authorization decisions |
| Conflicting roles disallowed | Missing scope, timeframe, and concurrency behavior | Specify prohibited combinations, sources checked, and concurrency invariants |
| Log all changes | Missing fields, durability, and read/delete permissions | Define events, tracing IDs, protection, and failed-emission recovery |

Role assignment is fully specified when a security objective traces cleanly to grant rules, approval evidence, validity scopes and timeframes, revocation paths, and observable test cases. Only then does "this identity holds this role" possess a clear lifecycle and verifiable foundation.
