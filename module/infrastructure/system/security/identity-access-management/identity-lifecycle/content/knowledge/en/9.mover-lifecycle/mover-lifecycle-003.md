# Role Change in the Mover Lifecycle: Safely Updating Identity and Access

In **Identity and Access Management (IAM)**, **Mover** is the scenario where a person who has an existing relationship with the organization moves to a different role, department, position, responsibility, or scope of work. **Role change** is one of the most important Mover events: the user may retain the same identity and login account, yet their valid access permission set must be re-evaluated.

For example, an operations engineer moves to a data analyst role. Previously, that person had permission to modify production configurations; in the new role, they need read access to certain datasets, but no longer have justification to retain deployment or administrative privileges. If IAM only **adds** permissions for the new position, old privileges can persist for years. This phenomenon is called **privilege accumulation** or **residual access**.

This lesson belongs to the **Mover lifecycle** chapter in the IAM module following the **Joiner–Mover–Leaver (JML)** model. The focus is on the workflow for identifying and applying role changes from HRIS/authoritative sources, reconciling **RBAC/ABAC**, checking **least privilege** and **Segregation of Duties (SoD)**, synchronizing via IdP/SSO/SCIM or application APIs, handling sessions and privileged accounts, auditing, and confirming that old permissions have actually been revoked.

## 1. What Can "Role" Mean Here?

To manage a Mover event accurately, it is first necessary to know **which role is changing**. The term *role* in HRIS and in applications does not always represent the same object.

| Concept | Description | Example | Significance During Mover |
| --- | --- | --- | --- |
| **Job / Position** | Work position recorded in HRIS or organizational management system. | `Operations Engineer`, `Finance Analyst`. | A strong business signal for determining new access needs. |
| **Business role** | Set of responsibilities defined by the business to translate into permissions. | `Payment Reviewer`, `Customer Support`. | Must be re-evaluated when responsibilities change, even if job title stays the same. |
| **Technical / Application role** | Group of permissions implemented by a platform or application. | `crm-editor`, `db-read-only`, `cloud-admin`. | The actual object that may need to be granted/removed at the target system. |
| **Group membership** | Group mechanism in a directory, IdP, or application; may map to roles. | `ops-prod-deployers`. | May require removing old groups and adding new ones; effectiveness must be verified in the app. |
| **Entitlement** | Unit of access managed by a system, such as a role, group, license, or resource permission. | Permission to deploy to production; permission to read financial reports. | The unit to reconcile between desired and actual access. |
| **Contextual attribute** | Department, location, project, region, contract type, or personnel status. | `department=finance`. | May alter ABAC results without directly adding/removing groups. |

**Distinguishing example:** HRIS updating `jobCode=FIN-ANALYST` does not mean an application already assigns a role named `FIN-ANALYST`. IAM policy might map that job to report read permissions, a shared directory group, and require separate approval for sensitive data. Conversely, someone may keep the same job title while being assigned payment approval duties; this is still a responsibility change that likely alters access.

### 1.1. How Does Mover Differ from Joiner and Leaver?

- **Joiner:** begins a working or collaborative relationship; requires identity verification, creating/linking accounts, and initial access provisioning.
- **Mover:** the relationship continues, yet access conditions have changed; typically **preserves the identity ID**, re-evaluates current entitlements, revokes inappropriate ones, and grants new ones.
- **Leaver:** ends the relationship or eligibility for access; requires blocking access paths at the specified time and executing deprovisioning.

A Mover is not necessarily just an employee transferring departments. A worker may change managers, change rank, rotate temporarily, switch projects, relocate, or change responsibilities within the same position. For contractors, a sponsor may change the scope of work. The organization must define **which events can alter permissions**, based on governed policies and data.

## 2. Control Objectives During a Role Change

An effective Mover workflow must simultaneously ensure these objectives:

1. **Right person and right time:** the role change event links to the correct identity, accurately determining the effective date and authoritative source.
2. **New access supports the job:** permissions needed for the new position are granted according to least privilege, approval authority, and resource conditions.
3. **Unjustified old access is removed:** rather than only adding new rights, review all entitlements affected by the role change.
4. **Avoid duties conflicts:** identify unsafe permission combinations, especially the ability to both initiate and approve the same transaction.
5. **Miss no access paths:** examine directory groups, direct in-app permissions, local accounts, temporary privileges, sessions, tokens, and related credentials.
6. **Evidence and accountability:** know who confirmed the change, which policy/approvals applied, which operations ran, and what the actual outcome was.

**Important distinction:** HRIS confirming a new role is a **source data change**; IAM computing desired access is a **policy decision**; sending provisioning tasks is an **execution request**; and reading back permissions from the application is **result verification**. These four activities do not substitute for one another.

## 3. Mover Flow from HRIS to Target Applications

~~~mermaid
flowchart TD
    HR["HRIS / Authoritative Source: old → new role"] --> ING["Intake event, verify identity, effective time, version"]
    ING --> POL["IAM / IGA: compute desired access"]
    CATALOG["Role catalog, RBAC/ABAC policy, owner"] --> POL
    POL --> SOD{"SoD, risk, approval"}
    SOD -->|Valid| PLAN["Plan: keep / revoke / grant / inspect"]
    SOD -->|Needs approval| APR["Owner approve / reject"]
    APR --> PLAN
    APR -->|Rejected| REJECT["Do not grant unapproved access"]
    PLAN --> IDP["Directory / IdP: attributes, groups"]
    PLAN --> CON["SCIM / API / IAM connector"]
    CON --> APP["Application: account, role, entitlement"]
    IDP --> SSO["SSO: authenticate and pass claims"]
    SSO --> APP
    APP --> VERIFY["Reconcile actual state"]
    IDP --> VERIFY
    VERIFY -->|Access drift| REM["Error/ticket, owner, retry or manual revoke"]
    REM --> VERIFY
    VERIFY -->|Matches| CLOSE["Close Mover event, retain audit evidence"]
~~~

This is a **reference model**, not a mandatory structure of a specific IAM product. An enterprise may use multiple authoritative sources, support both automated and manual updates, or enforce policies only inside applications. Regardless of implementation, distinguish **who decides**, **who executes**, and **who verifies**.

### 3.1. Step 1 — Receive the Role Change Event

The source is typically an **HRIS**, contract management system, or an organizationally authorized duty-assignment workflow. Minimum data must suffice to identify:

| Logical Field | Meaning |
| --- | --- |
| **identity / employment reference** | Which subject is affected; identifies the person via a stable ID with clear source/scope. |
| **oldRole / newRole** | Before and after roles, per defined business role dictionary or position codes. |
| **effectiveAt** | When the change takes effect in business terms. |
| **recordedAt / eventId / sourceVersion** | Recording timestamp, deduplication key, version info if supported by the source. |
| **manager / department / assignment** | Related attributes that may affect RBAC/ABAC, approvers, or owners. |
| **reason / approval reference** | Basis for change under permitted workflow, if required by policy. |

**Internal illustrative** message example, not a universal HRIS or SCIM JSON standard:

~~~json
{
  "eventId": "hr-mover-2026-0142",
  "eventType": "BUSINESS_ROLE_CHANGED",
  "sourceSystem": "HRIS",
  "identityId": "person-2048",
  "employmentRecordId": "employment-923",
  "oldRole": "operations-engineer",
  "newRole": "finance-analyst",
  "effectiveAt": "2026-09-01T00:00:00+07:00",
  "recordedAt": "2026-08-25T08:30:00+07:00",
  "sourceVersion": 34,
  "reasonRef": "hr-change-5821"
}
~~~

**`effectiveAt` differs from `recordedAt`:** the system may learn of a planned role change days in advance. Distinguish between **staging accounts/permissions awaiting activation**, **granting effective access**, and **revoking old access**. Do not immediately apply all permissions of the new position the moment HR enters the decision if policy requires waiting for the effective date.

### 3.2. Step 2 — Identify the Exact Identity and Linked Accounts

IAM should not bind role changes to users solely by name or email. People can change emails when transferring units; an email might be recycled per policy; multiple accounts can map to a single identity.

When intaking Mover, verify:

- The event source is trusted and authorized to change roles within that scope.
- Identity ID, employee identifier, and employment/assignment record are consistently linked.
- Whether multiple concurrent engagements or multiple active roles exist, to avoid mistakenly revoking valid permissions of another relationship.
- Linked target accounts including IdP, internal apps, cloud resources, developer tools, privileged accounts, and relevant local login paths.
- Whether unmapped accounts or orphaned accounts exist that need to be brought into reconciliation.

A standard **role change** does not mean creating a new identity. If policy requires separating accounts for special duties, IAM must still preserve linkage and accountability across the person, accounts, and permissions.

### 3.3. Step 3 — Recalculate Desired Access

Rather than interpreting Mover as "add the new role's groups," compute **the valid permission set after the change** from current policy.

An intuitive model:

\[
D_{after} = f(R_{new}, A_{effective}, E_{active}, P, X_{approved})
\]

Where:

- `R_new`: active business roles and responsibilities.
- `A_effective`: active HR attributes and assignments, such as department, location, contract type.
- `E_active`: other engagements/projects that remain valid.
- `P`: RBAC/ABAC policies, SoD, and mandatory rules.
- `X_approved`: approved and unexpired exceptions.

The function above is a **conceptual model**, not a standardized formula. Every IAM system must implement clear semantics, including how direct grants and exceptions are managed.

Suppose:

- `C` is the known actual entitlement set across target systems.
- `D` is the approved desired entitlement set at the time of application.
- `T_remove = C − D` are permissions to evaluate for revocation.
- `T_grant = D − C` are permissions to grant once conditions are met.
- `T_keep = C ∩ D` are permissions that remain appropriate.

In practice, distinguish **IAM-governed permissions** from special/out-of-scope permissions or pending-sync states; do not automatically delete a permission based solely on set subtraction if the system lacks sufficient data sources, owners, or policies to determine validity. However, every permission outside desired state must be **investigated and brought to a justified state**, preventing surplus permissions from persisting indefinitely.

### 3.4. Step 4 — Check Risk and Approvals

A Mover event may require higher-sensitivity access than the old role. The process needs to check:

- **Baseline / birthright access:** are default permissions of the new role eligible for automatic provisioning?
- **Access request/approval:** who has authority to approve above-baseline permissions?
- **Least privilege:** do the resource scope and duration exceed business need?
- **SoD:** does temporary coexistence of the old and new roles create a conflict? Is there a rule prohibiting both permissions on the same transaction?
- **Privileged access:** admin rights should require PAM, strong MFA, Just-in-Time (JIT), session limits, or additional monitoring when appropriate.
- **ABAC:** do attributes of role, unit, location, device, or sensitivity alter access conditions at request time?

**Revoking an old permission** usually does not require the same kind of approval as **granting new sensitive access**, though an organization may have handover or exception workflows with an owner and expiration date. Never use a pending approval for new permissions as a reason to permanently retain old permissions whose justification has expired.

## 4. "Keep, Revoke, Grant" Are Three Separate Decisions

Suppose an employee leaves the operations team to join financial analysis:

| Entitlement | Before Mover | Desired After Mover | Action |
| --- | --- | --- | --- |
| `company:sso-user` | Present | Present | **Keep** account, MFA, and shared service usage rights. |
| `ops:monitor-read` | Present | Absent, unless needed by another assignment | **Revoke** per new policy. |
| `ops:production-deploy` | Present | Absent | **Priority revoke**, check related sessions/tokens. |
| `finance:reports-read` | Absent | Present, when attributes are valid | **Grant** per approved baseline. |
| `finance:payment-approve` | Absent | Not yet approved | **Do not auto-grant**; create owner approval request if needed. |
| `developer:git-account` | Present | Depends on active duties | **Review**; may keep account while removing old repo/admin rights. |

It is crucial not to equate **account** with **entitlement**. In Mover, the account may persist to preserve email, history, and sign-in capability, while roles and permissions inside change substantially. **Closing the entire account** may be wrong if the person remains in the organization; **keeping all permissions unchanged** is also wrong if the new function no longer needs them.

### 4.1. Indirect vs. Direct Permissions

An employee can receive permissions via multiple paths:

~~~text
Identity
  ├── HR business role -> IAM access policy -> IdP group -> App role
  ├── Project membership -> Application group -> Resource scope
  ├── Direct app assignment -> App entitlement
  ├── Privileged / JIT access -> Time-bound admin permission
  └── Local credentials / tokens -> Additional access path
~~~

Removing an IdP group **may be insufficient** if the person is still directly assigned `app-admin` inside the application. Consider permissions via nested groups, cloud IAM delegations, API keys/personal access tokens, and active exceptions. Which permission model applies depends on each product; IAM must maintain a sufficiently reliable entitlement map to decide and reconcile.

### 4.2. Combining RBAC and ABAC in Mover

**RBAC (Role-Based Access Control)** determines permission sets based on roles. **ABAC (Attribute-Based Access Control)** additionally evaluates attributes of the subject, resource, action, and context; these policies can be combined.

Illustrative example, not syntax of any specific policy engine:

~~~text
ALLOW read finance-report
WHEN
    subject.employmentStatus == "ACTIVE"
    AND subject.businessRole == "finance-analyst"
    AND subject.departmentId == resource.ownerDepartmentId
    AND resource.classification != "RESTRICTED"
ELSE DENY
~~~

If a user just moved to Finance but **`departmentId`** has not yet updated in the application, an ABAC policy may rightly deny the request per business rules; that is a signal to inspect the sync pipeline. Conversely, old tokens or sessions still carrying operations roles pose a risk if the application trusts long-lived claims without re-evaluating permissions when necessary.

The **role catalog** must specify which roles are HR-defined, which are technical objects, which permissions belong to the baseline, and who owns each policy. Creating a separate technical role for every department × location × project combination can make administration unmanageably complex; business roles plus attributes/scopes can be used depending on tool support.

## 5. Effective Dates, Handover Periods, and Multiple Concurrent Roles

### 5.1. When Must Old Permissions Be Revoked?

Distinguish the milestones:

| Milestone | Meaning |
| --- | --- |
| `recordedAt` | HRIS or source system recorded the role change decision. |
| `effectiveAt` | The new role starts taking effect in business terms. |
| `grantScheduledAt` | Scheduled time to grant new permissions; may be staged beforehand or right at effective time, per policy. |
| `oldAccessExpiresAt` | Time when old permissions must no longer be usable per policy or exception. |
| `verifiedAt` | Time when IAM verifies actual permissions at the target are accurate. |

There is no universal rule that **every old permission must vanish at exactly 00:00** or that every new permission can open early. For sensitive permissions, overlap restrictions and revocation latency requirements may be very strict. For valid handover permissions, the organization can grant temporary access **with an owner, reason, scope, expiration, and audit**.

### 5.2. Example of Time-Bound Handover Access

Lan transfers from Operations to Finance on **01/09**. Operations needs Lan to assist with reading incident logs until **03/09**, without deployment rights.

An appropriate plan might be:

1. 01/09: immediately remove `ops:production-deploy` and all related privileges; retain `ops:logs-read` under an approved exception.
2. 01/09: grant `finance:reports-read` per valid permissions of the new position.
3. No later than 03/09 per approval milestone: revoke `ops:logs-read`, never letting the exception linger because someone "forgot to close the ticket."
4. Record evidence of the operations owner approving handover access, the finance owner approving new access, and entitlement verification results across target systems.

If granting new access before removing old access creates an SoD conflict, the overlap period must be **evaluated or prevented**. An SoD exception should not be deemed valid just because a ticket exists; policy may strictly prohibit certain combinations or require approved mitigating controls.

### 5.3. People with Multiple Concurrent Assignments

An employee may hold a primary duty in Finance while also joining a short-term project in Operations. Changing **one** assignment does not mean removing permissions still valid for **another assignment**. Desired access should be computed from the **active set of relationships/assignments**, applying merge, conflict, and expiration rules; at the same time, prevent temporary permissions from becoming permanent.

In systems that do not manage multiple assignments, a single-valued role field can strip valid permissions or retain wrong ones. Clearly define the primary business role, secondary responsibilities, and temporary entitlements instead of concatenating multiple roles into a hard-to-parse text string.

## 6. Executing Mover via IdP, SSO, SCIM, and APIs

### 6.1. Updating the IdP/Directory

The directory or **Identity Provider (IdP)** may store attributes like department, job title, groups, and account status. After Mover, IAM can update policy-selected attributes, modify group memberships, and adjust authentication conditions.

**The IdP authenticates identities**, while **IAM/IGA or applications** determine business permissions. An IdP group can map to an application/role, but it must be clear who owns the mapping, which groups carry sensitive permissions, and how long group changes take to affect the target.

**Single Sign-On (SSO)** lets users log in via the IdP using SAML or OIDC per application configuration. Successful SSO login after Mover does not prove entitlements across all applications have updated. Nor does SSO automatically terminate all existing sessions or application personal access tokens.

### 6.2. SCIM and Provisioning

**SCIM 2.0** provides a resource/API model commonly used to create, update, and disable Users/Groups across systems. An example logical structure for a post-Mover change might include:

~~~yaml
event: MOVER
identityId: person-2048
desiredChanges:
  - target: CorporateIdP
    action: UPDATE_ATTRIBUTES
    changes:
      department: Finance
  - target: CRM
    action: REMOVE_ENTITLEMENT
    entitlement: ops-production-deploy
  - target: FinanceAnalytics
    action: GRANT_ENTITLEMENT_AFTER_APPROVAL
    entitlement: finance-reports-read
verification:
  requireObservedState: true
  onFailure: ALERT_AND_RECONCILE
~~~

**This is an illustrative IAM plan, not standard SCIM request syntax.** In SCIM, User and Group have standard attributes; specific entitlements/roles depend on schema and provider support. One cannot assume all application permissions are managed directly via `roles` or `groups` fields; proprietary APIs or manual steps may be needed.

For an application supporting SCIM provisioning, a PATCH request updating a User attribute might look like:

~~~http
PATCH /scim/v2/Users/12345 HTTP/1.1
Content-Type: application/scim+json

{
  "schemas": ["urn:ietf:params:scim:api:messages:2.0:PatchOp"],
  "Operations": [
    { "op": "Replace", "path": "title", "value": "Finance Analyst" }
  ]
}
~~~

This is an example of **updating the `title` attribute on a User**, not a role revocation operation. Changing `title` does not automatically cause the application to remove operations groups or grant finance permissions. The connector must execute the corresponding entitlement/Group membership changes per the integration contract and follow up with readback.

### 6.3. Sessions, Tokens, and Active Permissions

In some systems, permissions are checked **continuously** against current state; in others, permissions may be copied into a token or session at login time. After Mover:

- An OIDC **ID token** describes identity authentication info per protocol; it should not be used as a guarantee that all API permissions have updated.
- An **Access token** may contain scopes/claims enforced while the token remains valid, depending on how the API validates and supports revocation.
- A **Refresh token** may allow requesting new access tokens if the authorization server has not revoked it or has not applied the new policy.
- **Application/IdP sessions** may persist after directory groups or attributes change.
- **Personal access tokens, API keys, local credentials** can create SSO-independent access paths requiring separate handling when old permissions are revoked.

For sensitive Movers, policy must determine when to revoke sessions/tokens, force re-authentication, limit token lifetime, or evaluate permissions at the backend on every request. Never infer "permissions are gone" solely from HR or IdP attributes changing.

## 7. Privileged Role Changes and Separation of Duties

### 7.1. Least Privilege for Administrative Access

For `cloud-admin`, `db-owner`, `production-deploy`, or sensitive-information management permissions, a role change must evaluate **direct permissions**, **inherited roles**, **privileges across other systems**, and **credentials that remain usable**.

**PAM (Privileged Access Management)** can support session-based privilege grants, request/approval logging, privileged activity monitoring, or password rotation depending on product capabilities. **JIT (Just-in-Time)** enables activating permissions for a limited window under conditions; Mover must ensure temporarily activated rights do not become permanent exceptions.

When an employee leaves an administrative role, beyond removing admin groups, it may also be necessary to check SSH/RDP sessions, cloud sessions, issued credentials, API tokens, or permissions delegated to other accounts. Not every access path sits under a single IdP.

### 7.2. Checking SoD Before Granting New Access

**Segregation of Duties** reduces the risk of one person performing multiple steps that must be separated by responsibility. For example:

| Permission Combination | Risk | Illustrative Control |
| --- | --- | --- |
| `payment-create` + `payment-approve` on the same transaction set | Can create and self-approve payments. | Separate roles or apply policy checking the actor at the transaction level. |
| `user-grant-admin` + `audit-log-delete` | Can expand privileges and conceal traces. | Separate account administration and audit log management permissions. |
| `production-deploy` + `security-approval` | Can self-approve high-risk changes. | Independent approval workflow, duty-based control. |

**Static SoD** can reject assigning two roles simultaneously; **dynamic SoD** can deny an action on a transaction if the user already performed the conflicting step earlier. IAM must know the scope of checks so it does not confuse "no role conflict" with "every business workflow is safe."

When a Mover is approved for a new role while the old role is not yet revoked, the system can create a **temporary conflict**. The change plan must set appropriate execution ordering or barriers, especially for sensitive access: e.g., verifying removal of the old approval right before activating the new transaction-creation right if policy forbids coexistence.

## 8. Governing Service Accounts When the Owner Changes Roles

An operations engineer may be the **owner** of the `billing-etl` service account, which serves long-running automation. When the engineer transfers to a finance role, IAM should not automatically lock the service account just because the owner changed roles. Distinguish:

- **Human identity:** the employee's identity and personal permissions must change on Mover.
- **Service/workload identity:** the identity of a job, application, or runtime environment; has its own owner, purpose, entitlements, and credentials.
- **Ownership relationship:** the person or team responsible for configuring, provisioning, and operating the service; may require handover.

The Mover workflow should inspect **non-human accounts** owned or operable by that person:

1. Assign a new owner or appropriate accountable team; avoid orphaned service accounts.
2. Transfer service administration permissions if the transitioning person no longer needs to operate it.
3. Assess and rotate credentials/secrets if the former owner may know secrets or hold access paths no longer valid.
4. Review the workload's own permissions against actual work needs; do not alter arbitrarily and break running services.
5. Record handover timing, approver, outcome, and deprovisioning plan when the workload retires.

**Example:** the legacy system administrator leaves Operations, yet `billing-etl` must still run nightly. Ownership is handed over to the data team, credentials exposed to the former owner (if any) are replaced, and the employee's personal permissions are removed. The service account is deprovisioned only when the **workload lifecycle** requires it.

## 9. Event Safety and Error Handling

### 9.1. Late Events, Replays, and Consecutive Changes

Suppose HRIS emits two events:

- **Version 34:** employee moves from Operations to Finance, effective 01/09.
- **Version 35:** decision amended: employee moves to Internal Audit, effective 01/09.

If version 34 arrives **after** version 35, IAM must not apply the older version as current state. Check source version, effective time, and update rules from the authoritative source. `eventId` supports deduplication (*idempotency*), yet **`eventId` alone does not solve event ordering**.

Scenarios requiring explicit design:

- **Duplicate event:** receiving the same event multiple times does not create duplicate accounts/roles.
- **Out-of-order event:** an older event does not overwrite a newer valid state.
- **Retroactive correction:** HR amends a decision effective earlier; re-evaluate existing permissions and preserve history.
- **Concurrent assignments:** multiple events affecting different relationships do not erase permissions that remain valid.
- **Partial failure:** one target updates while another fails; there is no default global transaction across SaaS systems.
- **Manual grant drift:** an admin assigns permissions directly outside IAM; a role change may not automatically catch them without reconciliation.

### 9.2. Stateful Execution Plan

A Mover workflow may track:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED: HR / approved change
    RECEIVED --> VALIDATING
    VALIDATING --> REVIEW_REQUIRED: Conflict/SoD/missing approval
    VALIDATING --> PLANNED: Policy valid
    REVIEW_REQUIRED --> PLANNED: Approved and resolved
    REVIEW_REQUIRED --> REJECTED: Rejected
    PLANNED --> EXECUTING: Effective time reached
    EXECUTING --> VERIFYING: Commands executed/response received
    EXECUTING --> REMEDIATION: Error or uncertain state
    VERIFYING --> COMPLETED: Desired state matches actual state
    VERIFYING --> REMEDIATION: Access drift remains
    REMEDIATION --> VERIFYING: Remediate, re-reconcile
    REJECTED --> [*]
    COMPLETED --> [*]
~~~

Statuses are a **reference model**, not a mandatory standard. A job returning `HTTP 200` or `204` may still be insufficient if the target processes asynchronously or permissions originate elsewhere. The workflow should include **readback/reconciliation** and report which targets remain unconfirmed.

### 9.3. Pseudocode for Delta Computation and Safe Execution

~~~text
onMoverEvent(event):
    assert trustedSource(event.sourceSystem)
    identity = resolveVerifiedIdentity(event.identityId)
    assert validVersionAndEffectiveTime(event)

    if alreadyProcessed(event.eventId):
        return existingWorkflowResult(event.eventId)

    rolesAfter = effectiveBusinessAssignments(identity, event)
    desired = calculateEntitlements(rolesAfter, policies, approvedExceptions)
    riskCheck = validateSoDAndApprovals(desired, identity)
    if riskCheck.requiresDecision:
        createApprovalOrExceptionReview(event, riskCheck)
        return WAITING_APPROVAL

    actual = discoverManagedAndRelevantDirectAccess(identity)
    toRemove = accessNoLongerJustified(actual, desired)
    toGrant  = desired - actual
    toKeep   = actual intersect desired

    plan = buildTimedPlan(
        remove=toRemove,
        grant=toGrant,
        keep=toKeep,
        effectiveAt=event.effectiveAt,
        conflicts=riskCheck.conflicts
    )
    persistPlanAndAudit(event, plan)
    executeByTargetWithSafeRetries(plan)
    observed = readbackAndReconcile(identity, plan.targets)

    if observed != approvedDesiredStateAtNow(identity):
        assignRemediationOwnerAndAlert(event, observed)
        return PENDING_REMEDIATION

    recordVerifiedCompletion(event, observed)
    return COMPLETED
~~~

This is **process-explaining pseudocode**, not a production implementation. The `actual` and `desired` logic must accurately account for accounts, non-IAM-managed permissions, permissions from multiple assignments, and grant sources; in particular, permission comparison may need normalization of roles/groups/permissions per target. For sensitive permissions, the *remove/grant* sequence may need to obey SoD constraints and effective milestones rather than arbitrary order. Outcomes may be eventually consistent (*eventual consistency*), so retries need deadlines, alerts, and verification.

## 10. End-to-End Scenario: Transferring from Operations to Finance

**Context:** Minh has IAM identity `person-2048` and employee number `004281`. Prior to 01/09, Minh belonged to System Operations with permissions to view logs and deploy to production. HR confirms Minh transfers to **Finance Analyst** starting 01/09. Minh remains an employee, keeping the same email and IdP account.

| Milestone | Event / Decision | Required Evidence |
| --- | --- | --- |
| **25/08** | HRIS sends Mover decision effective 01/09. | Event ID, HR record, old/new role, source version, effective time. |
| **26/08** | IAM computes desired access, checks SoD, finds active direct and JIT permissions. | Policy/version, permission diff, owner, approval or exception decision. |
| **01/09** | Remove production deploy; add financial report read once approved. | IdP/SCIM/API tasks, per-system results. |
| **01/09** | Verify IdP and application accounts reflect the new state; check privileged tokens/sessions. | Actual state snapshot, session/action log, verification timestamp. |
| **02/09** | Reconciliation discovers a Git team still retaining deploy rights from a direct assignment. | Drift report, owner assigned ticket, Git team removal outcome. |
| **03/09** | Verify Git old rights are gone and finance rights are properly scoped. | Verification result, audit trail, ticket closure timestamp. |

### 10.1. Before and After Permission Sets

~~~text
BEFORE (observed)
  company:sso-user
  ops:monitor-read
  ops:production-deploy
  git:release-maintainer  <-- directly assigned in application

AFTER (approved desired state)
  company:sso-user
  finance:reports-read

CHANGE PLAN
  KEEP:   company:sso-user
  REMOVE: ops:monitor-read, ops:production-deploy, git:release-maintainer
  GRANT:  finance:reports-read
  DENY:   finance:payment-approve if not approved
~~~

By 01/09, the system had updated roles per IAM, yet the direct Git permission remained unrevoked. This shows that **successfully dispatching a Mover request** differs from **no residual access remaining**. The process is marked complete only when evidence shows the Git permission was removed or a valid exception was recorded per policy.

### 10.2. Example Workflow Audit Data

This is **internal illustrative JSON**, not a mandatory SCIM or HRIS schema:

~~~json
{
  "workflowId": "mover-2048-20260901",
  "eventId": "hr-mover-2026-0142",
  "subject": {
    "identityId": "person-2048",
    "oldBusinessRole": "operations-engineer",
    "newBusinessRole": "finance-analyst"
  },
  "effectiveAt": "2026-09-01T00:00:00+07:00",
  "decision": {
    "policyVersion": "iam-role-policy-v5",
    "approvedGrant": ["finance:reports-read"],
    "requiredRemoval": ["ops:production-deploy", "ops:monitor-read", "git:release-maintainer"]
  },
  "execution": {
    "idpUpdate": "SUCCEEDED",
    "financeProvisioning": "SUCCEEDED",
    "gitDirectGrantRemoval": "FAILED_RETRYABLE"
  },
  "verification": {
    "status": "PENDING_REMEDIATION",
    "drift": ["git:release-maintainer"],
    "ticket": "iam-incident-882",
    "accountableOwner": "git-access-owner"
  }
}
~~~

An aggregate event can be stitched from sub-events via `workflowId`, `eventId`, `targetAccountId`, and task IDs. When an error is fixed, record a **new verification event** rather than silently rewriting failure history as "never failed."

## 11. Access Reviews and Reconciliation After Role Change

### 11.1. Access Review Does Not Duplicate Reconciliation

| Activity | Question | Example |
| --- | --- | --- |
| **Access review / Recertification** | Does an approved permission still serve a business need? | New manager confirms Minh no longer needs operations log viewing. |
| **Reconciliation** | Do actual permissions in the application match desired state? | Git still shows Minh in release maintainers even though IAM computed removal. |
| **Audit / Accountability** | Who requested, who approved, who executed, how did the system respond, and who fixed errors? | HR event ID, policy version, Git admin change, error ticket, verification result. |

A permission may be **technically provisioned correctly** under old policy yet **no longer business-justified** after Mover. Access review detects that. Conversely, a person may be validly approved for new permissions that the application **has not provisioned properly**; reconciliation detects implementation drift. Both mechanisms complement each other and are non-interchangeable.

### 11.2. Tracking Residual Access

After a role change, IAM must look for unjustified access paths:

- Old roles/groups in the IdP and directory.
- Entitlements granted directly in applications, including via nested groups or cloud permissions.
- Local accounts and admin accounts not yet brought under centralized management.
- Open sessions, tokens/API keys, credentials, SSH keys, or unexpired PAM/JIT privileges.
- Temporary permissions and exceptions no longer fitting after the role change.
- Service accounts the employee can still administer despite an ownership transfer.

Not every item needs to be deleted immediately in the exact same way. Consider **validity**, **effective timing**, **revocability**, **risk level**, and **evidence** on each target. Permissions still valid due to another assignment must be clearly noted to avoid accidental revocation.

## 12. Audit Trails and Division of Responsibilities

An accountable Mover workflow should answer:

1. **Who confirmed the change?** Which HRIS or assignment source is authoritative and which person/unit owns the data?
2. **Who decided entitlements?** Which RBAC/ABAC policy, which version, and which application owner/manager approved above-baseline access?
3. **Who executed?** Which IAM connector, service account, or manual admin ran the change?
4. **What changed?** Which account, before/after role/group/entitlement, start and end times?
5. **What is the actual outcome?** Which targets updated and were read back, and which still have errors or residual access?
6. **Who owns error remediation?** Which owner received the ticket, completion deadline, and closing confirmation evidence?

**Separation of responsibilities:** HR primarily confirms relationships and business roles; business/application owners decide needed permissions; IAM/IT operates workflows and connectors; security/audit teams verify duty-aligned controls. A **RACI** matrix helps avoid situations where everyone is notified yet no one owns the revocation outcome.

### 12.1. Protecting Data and Evidence

Audit logs should store identifiers and references sufficient to correlate events, while minimizing unnecessary personal data. Do not log **passwords, refresh tokens, full access tokens, private keys, or secrets**. Protect logs from unauthorized modification/deletion, synchronize clocks across systems, set retention per applicable regulations, and restrict access via least privilege.

For Mover events, preserve **old/new role history and effective timestamps**. Overwriting `currentRole` without storing history makes investigating why a user held access at a past point in time difficult.

## 13. Common Design Mistakes and Remediations

| Implementation Error | Consequence | Remediation |
| --- | --- | --- |
| Only adding the new role's groups. | Old role permissions accumulate and create residual access. | Compute new desired state, build keep/remove/grant lists, and verify. |
| Using email as the sole key for Mover. | Email changes can create duplicate accounts or update the wrong person. | Use identity ID and account mappings with clear source/scope. |
| Treating HR job title as application role. | Semantic mapping error; applications grant wrong permissions. | Use business role catalog, policy, and owner-backed entitlement mapping. |
| Not handling multiple concurrent assignments. | Removes valid permissions or retains expired ones. | Calculate access from active assignments and approved exceptions. |
| Treating HR/IdP updates as all targets being correct. | Local roles, tokens, sessions, and direct rights remain unrevoked. | Per-target provisioning, readback, reconciliation, and session management when needed. |
| Skipping SoD checks during role transition. | User temporarily holds two conflicting permission sets. | Check both old/new permissions, remove/grant ordering, and exception limits. |
| Not distinguishing effective date from recorded date. | Permissions open too early or revoke too late. | Schedule actions per effective milestone and monitor actual latency. |
| Retrying old events reverses new roles. | State and permissions are rolled backward. | Idempotency, source version, event ordering, and backdating rules. |
| Deleting accounts when only entitlements need changing. | Loss of service, data, or work history. | Distinguish account lifecycle from entitlement lifecycle. |
| Failing to transfer service account ownership. | Orphaned service accounts or credentials held by someone no longer accountable. | Transfer owner, review permissions, and handle secrets per risk. |
| Closing tickets immediately upon SCIM/API success. | Unknown whether actual access at the target remains residual. | Require readback or reliable verification before completion. |
| No owner for failed connectors. | Mover stalls and surplus access lingers indefinitely. | Assign owners, risk-based alerts, retries, remediation, and verification. |

## 14. Operational Mover Metrics Worth Tracking

No single threshold fits all organizations. Metrics must clearly state **scope**, **denominator**, **timeframe**, and **evidence reliability**.

| Metric | Reference Measurement | Meaning |
| --- | --- | --- |
| **Mover event coverage** | Role change events with linked IAM workflow ÷ in-scope events requiring handling. | Detects missed HR changes. |
| **Verified access-change completion** | Mover workflows with desired state verified across all mandatory targets ÷ due workflows. | Avoids confusing dispatched jobs with updated permissions. |
| **Old-role revocation latency** | Time from policy revocation milestone until old access is verified inactive. | Measures exposure duration. |
| **SoD exception rate** | Role changes requiring SoD conflict/exception handling ÷ SoD-checked events. | Tracks risk level and role model quality. |
| **Residual entitlement rate** | Unjustified old entitlements detected ÷ total entitlements reconciled in scope. | Observes residual access, dependent on reconciliation coverage. |
| **Provisioning failure remediation** | Rate of target errors resolved and verified within defined deadlines. | Checks accountability and resilience. |
| **Direct-grant visibility** | Percentage of critical apps/permissions where IAM can detect direct grants. | Evaluates visibility into rights outside group mappings. |

An organization can record 99% group updates completed and still face major risk if **the remaining 1% is production admin access**. Evaluation should be tiered by risk, especially sensitive permissions and those exercised through independent sessions/tokens.

## 15. Checklist and Practice Scenarios

### 15.1. Pre-Closure Checklist for a Mover Event

- [ ] Event comes from an authoritative source; identity/employee/assignment binding verified.
- [ ] Old role, new role, effective timestamp, and other active duties are clear.
- [ ] IAM computed **new desired access**, identifying **keep / remove / grant** per target.
- [ ] Permissions needing approval are approved; SoD and privileged access handled.
- [ ] Exceptions/handovers have owner, justification, scope, and expiration time.
- [ ] IdP/Directory, SCIM/API apps, direct grants, and critical access paths updated.
- [ ] Privileged access, sessions, tokens, API keys, and local accounts evaluated per policy.
- [ ] Ownership of relevant service accounts/workloads handed over if needed.
- [ ] Reconciliation/readback verified actual access matches policy, with no unhandled residual access.
- [ ] Audit evidence, owner, and remediation results saved; unresolved failures are not marked complete.

### 15.2. Scenario A — Overlapping Financial Roles

An employee previously had permission to **create payment orders** and now transitions to **approve payments**. HR requires the new role effective today, but the legacy application takes one day to revoke the order-creation permission. Identify the SoD risk and propose a remove/grant order or compensating control that still respects the effective timestamp.

### 15.3. Scenario B — SSO Updated but Git Retains Permissions

A Mover was removed from the IdP group `ops-admins`. However, inside Git there is a **direct role assignment** and an active personal access token. Identify three separate states to inspect: **group membership**, **application entitlement**, and **token/session**; define evidence to conclude actual permissions were revoked.

### 15.4. Scenario C — Two Concurrent Duties

An employee simultaneously transfers to Data Analytics while continuing to support a 30-day Operations project. Design how to represent the **primary business role**, **temporary assignment**, **time-bound entitlement**, owner, and review schedule; avoid deleting valid permissions or keeping permissions forever.

### 15.5. Scenario D — Service Account Owner Changes

An engineer transferring out of the platform team is the owner of `batch-reconciliation`. The workload still runs and serves critical systems. Distinguish personal permissions to remove, ownership to transfer, credentials to review, and actual criteria for deprovisioning the service account.

**Key takeaway:** Role change in the Mover lifecycle is the process of **recalculating permissions based on current responsibilities**, not merely updating a job title in HRIS or adding a new group. IAM must know **which permissions to keep, grant, and revoke**, control SoD and privileges, handle effective timestamps, synchronize properly via IdP/SCIM/APIs, inspect sessions/tokens where relevant, and **reconcile actual states** to reduce residual access. A Mover event can only be considered complete when mandatory changes have appropriate execution and verification evidence.
