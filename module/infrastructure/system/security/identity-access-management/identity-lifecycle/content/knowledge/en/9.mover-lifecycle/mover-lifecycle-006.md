# Privilege-Level Changes in the IAM Mover Lifecycle

> **Chapter:** Mover lifecycle  
> **Lesson:** Privilege-level changes  
> **Module:** `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE`  
> **Context:** Managing identity lifecycles under **Joiner–Mover–Leaver (JML)**, connecting Identity Provider (IdP), SSO, SCIM, RBAC/ABAC, service accounts, auditing, and reducing residual access.

## 1. Why Is Privilege-Level Change a Distinct Problem?

An employee does not need to switch departments for a **Mover** event to occur. Access permissions may need to increase, decrease, or change scope within the very same position: an employee is authorized to approve larger expenses, a team lead finishes their term, an engineer receives temporary administrative rights to resolve an incident, or a specialist is no longer permitted to export customer data.

For example, An's account currently holds permissions to:

- Read sales reports for Branch A.
- Edit orders within an assigned limit.
- Have no rights to export all data or administer accounts.

When An becomes a team lead, the organization wants to allow approving certain orders. If the system simply adds the `sales-manager` group without reviewing old permissions, a conflict between **creating orders** and **approving orders** can emerge. When An steps down as team lead, if approval permissions are not revoked, An retains **residual access**. This is a risk even while the account remains active, the user authenticates properly with MFA, and no termination event occurs.

**Privilege-level change** is the process of controlling the difference between **currently held permissions** and **permissions allowed after a change event**, then granting, adjusting, revoking, and verifying the actual state across relevant systems.

This problem has three independent dimensions:

1. **Privilege level:** read, modify, approve, export data, configure, administer systems.
2. **Scope:** resources, branches, tenants, dev/staging/prod environments, accessible data.
3. **Conditions and duration:** only when on-call, from a trusted device, within an approved time window, or after a separate approval step.

Therefore, "higher privilege level" is not merely a larger integer. Moving from financial approval rights to infrastructure administration rights is a **change in capability type and risk**, which cannot be ordered along a single hierarchical axis.

## 2. Identifying Access Changes: Elevation, Downgrade, Lateral, and Temporary

| Change Type | Scenario | Key Governance Requirement |
|---|---|---|
| **Elevation** | Employee granted additional record approval rights | Assess purpose, scope, SoD, and sensitive access approvals |
| **Downgrade** | Team lead finishes term | Revoke management rights; handle groups/roles and active tokens |
| **Scope change** | Now oversees only Branch B instead of A | Remove Branch A access, grant B; do not merge both scopes indefinitely |
| **Lateral role transition** | Moving from operations to development | Compare the two entitlement sets; address unjustified old permissions |
| **Time-bound elevation (JIT)** | Engineer needs admin rights for 45 minutes | Require justification, time limit, controlled session, and auto-revocation |
| **Emergency elevation (break-glass)** | Incident handling when normal approval mechanisms are disrupted | Constrain accounts/credentials, monitor, alert, and post-audit |
| **Technical ownership change** | Bot changes owning team or promotes to production | Review service principal, API scopes, secrets, trust, and owner |

Common thread: the organization must know **which permissions are valid before the event, which are valid after the event**, and who is accountable for verifying the transition.

### 2.1. User Permissions Do Not Live in a Single Role

Effective permissions can stem from multiple sources:

- Roles directly assigned inside applications.
- Groups in the IdP, including nested groups.
- HR or project attributes evaluated dynamically by ABAC.
- Permissions granted directly by data owners.
- Temporary/JIT permissions granted by Privileged Access Management (PAM).
- Permissions inside SaaS apps not synced with the IdP.
- Valid API keys, certificates, sessions/tokens.
- Folder shares, data shares, cloud policies, or local accounts.

Consequently, looking at a single `role` column in the IdP may fail to reflect **the permissions target systems actually accept**.

## 3. Modeling Permissions That Need to Change

Each permission should be described clearly enough to compute deltas and audit.

| Attribute | Question | Example |
|---|---|---|
| Subject / principal | Which identity receives the permission? | `user-214`, `svc-reporting-prod` |
| Resource | Which resource is affected? | `invoice-api`, `tenant-west` |
| Action | What can be performed? | `invoice.approve` |
| Scope | Where does it apply? | Western division, limit under 100 million |
| Conditions | What conditions must hold? | Active employment status; compliant device |
| Entitlement source | Through which path was access granted? | IAM role, group, local grant, PAM session |
| Approval | Who approved the permission? | Accounting data owner |
| Effective interval | From when to when is it valid? | 09:00 to 18:00 on the approved date |
| Provenance | Which request or event is it tied to? | Change request and event ID |
| Target state | Has the target system confirmed the state? | `CONFIRMED_GRANTED` / `CONFIRMED_REVOKED` |

**Note:** placing a "permission value" in a catalog table is only a reference model. Cloud platforms, databases, operating systems, and SaaS represent permissions with differing semantics and syntaxes. IAM must map to concrete actions and resources to avoid discrepancies.

### 3.1. Desired Access and Actual Access

Let:

- \( E_\text{before} \): effective permission set permitted before the event.
- \( E_\text{after} \): permission set permitted after the change.
- \( A_\text{observed} \): permission set currently observed at target systems.

The two foundational operation sets are:

\[
\text{Grant} = E_\text{after} \setminus E_\text{before}
\]

\[
\text{Revoke} = E_\text{before} \setminus E_\text{after}
\]

In real environments, `E_after` must also be compared against **all permissions actually present** to uncover manually granted permissions absent from `E_before`. If a permission is removed from a group yet persists via a direct grant, effective access may remain unchanged.

The desired outcome is **actual permissions satisfying post-change policy**, which is not always expressible via simple string comparison. For instance, wildcard permissions, inherited roles, and deny policies must be resolved before drawing conclusions.

### 3.2. Example Permission Matrix

Employee Binh moves from `support-agent` to `support-supervisor`.

| Resource / Action | Before Mover | Approved After Mover | Action |
|---|---:|---:|---|
| View team tickets | Yes | Yes | Keep |
| Update assigned tickets | Yes | Yes | Keep |
| View team-wide quality reports | No | Yes | Grant |
| Approve refunds up to set limit | No | Yes | Grant after checking conditions |
| Administer employee accounts | No | No | Do not grant |
| Export all customer data | No | No | Do not grant |

If Binh returns to `support-agent`, the two supervisor permissions must be revoked at the effective time. If Binh previously held `customer.export-all` directly assigned by an old project, detect and review that permission separately rather than concluding "supervisor role deleted, therefore complete."

## 4. Mover Triggers and Grounds for Increasing/Reducing Access

An access change request should never stem merely from a message saying "please add admin for me." Before execution, identify **the authoritative event and accountable owner**.

Common sources:

1. **HRIS/organizational records:** changes in title, department, manager, position, or contract status.
2. **Project management systems:** joining/leaving a project, changing role within a workspace.
3. **Application/data owners:** approving sensitive permissions or adjusting access scope.
4. **PAM/JIT systems:** short-lived elevation requests with justification and task scope.
5. **Security events:** device becomes non-compliant, account is at risk, or privileges must pause.
6. **Workload changes:** a service account takes on new duties, switches environments, or retires an API.

Each source carries different authority. HRIS can confirm an employee switched departments, yet **is not automatically authorized to approve production administrative privileges**. Sensitive permissions may require additional data owner or resource owner approval.

### 4.1. Access Change Event Contract

An event sufficient for orchestration typically includes:

- Event ID for reconciliation and deduplication.
- Stable identity ID; not relying solely on mutable names or emails.
- Change type and old/new values.
- Business effective timestamp and authenticated source.
- Authorized approving person or system.
- List of target systems to evaluate or reference to the access calculation policy.
- Correlation ID linking the request to execution results.

**Illustrative** JSON example, not a mandatory schema:

~~~json
{
  "eventId": "mover-2026-0045",
  "subjectId": "user-214",
  "eventType": "ROLE_CHANGED",
  "source": "trusted-hris",
  "previousRole": "support-agent",
  "newRole": "support-supervisor",
  "effectiveAt": "2026-11-24T08:00:00+07:00",
  "approvalReference": "APR-9205",
  "correlationId": "IAM-CHG-4118"
}
~~~

In real systems, do not trust `source`, `newRole`, or `approvalReference` fields merely because they appear inside a JSON payload; they must originate from controlled channels and workflows.

## 5. Standard Workflow: Decide → Change → Verify

An elevation/downgrade workflow should close the loop from event to actual state:

~~~mermaid
flowchart TD
    A[Receive Mover event from authoritative source] --> B[Verify identity and effective timestamp]
    B --> C[Compute new permissions per RBAC/ABAC policy]
    C --> D[Collect actual permissions at target systems]
    D --> E[Compare old, new, and existing permissions]
    E --> F{Sensitive rights / SoD / exception?}
    F -- Yes --> G[Review and approve]
    F -- No --> H[Build Grant and Revoke plan]
    G --> H
    H --> I[Execute in safe order and at effective time]
    I --> J[Readback and reconcile each system]
    J --> K{Actual access matches policy?}
    K -- Not yet --> L[Ticket, alert, controlled retry]
    L --> J
    K -- Yes --> M[Close event, store audit evidence]
~~~

### Step 1. Verify Identity and Event

Confirm the subject is active, IDs are not duplicated, the event source is authoritative, and the effective date is valid. Do not use email as the sole key if email can change after Mover.

### Step 2. Compute **Expected Access** for the New Role

Apply the role catalog and valid attributes; consider permissions by department, project, tenant, data tier, working conditions, and duration. If configuration needs an exception, record justification and approver.

### Step 3. Survey **Actual Existing Access**

Aggregate permissions at the IdP and target systems, including direct/indirect groups, local grants, cloud roles, file shares, sessions/tokens, and unexpired JIT access.

### Step 4. Check SoD, Privileges, and Scope

Determine which actions must be blocked or approved—for example, **vendor creator** must not simultaneously **self-approve payments** if policy mandates Segregation of Duties (SoD).

### Step 5. Build the Change Plan

Each grant and revoke requires:

- Target system, entitlement ID, and resource scope.
- Effective time, completion deadline, and risk priority.
- Executor (connector/SCIM/API, PAM, or manual ticket).
- Execution verification method and error handling plan.
- Transition plan when cutting off old access could disrupt business operations.

### Step 6. Execute Under Control

No single order fits all Mover types. For dangerous permissions, **revoking first or simultaneously** may prioritize security; for permissions supporting service continuity, a narrow, approved overlap window with a TTL may be needed. Every exception must have an owner and an end time.

### Step 7. Readback and Close the Event

Successfully dispatching commands is not enough. Confirm effective permissions at each target, resolve failed steps, and store evidence. If only 4/5 systems succeeded, the workflow must show **PARTIAL**, never asserting Mover is finished.

## 6. Elevation: How Must New Privileges Be Controlled?

Elevating access raises the impact if an account is compromised or misused. When granting a permission, evaluate at least four questions:

1. **Purpose:** what function does the user/workload need?
2. **Scope:** strictly which resources, which data, which environment?
3. **Duration:** needed long-term or only for a single task?
4. **Conflicts:** does it create an SoD conflict or exceed owner approval authority?

For example, an engineer needs to fix a production configuration for 30 minutes. Instead of assigning permanent `cloud-admin`:

- Open a work request with reason/ticket.
- Approve according to sensitivity or published safety mechanisms.
- Grant a role scoped to the specific resource/namespace needing changes if possible.
- Require MFA or step-up authentication where appropriate.
- Log the event, operations, and privileged session.
- Auto-revoke after expiration, then verify no privileged role/session remains.

This is the principle of **just-in-time (JIT) privileged access**. JIT reduces the lifetime of strong permissions; it does not replace scope controls, identity proofing, or auditing.

### 6.1. "Administrative" Rights Are Not a Manager's Default Privilege Level

Becoming a sales team lead may change order approval permissions in CRM, but does not require `super-admin` in the IdP or database administration. **Organizational roles** and **per-system technical roles** must be mapped with clear owners; never convert a job title straight into a high-privilege role.

### 6.2. Privileged Access Management (PAM)

PAM can augment the workflow with:

- Strong authentication for privileged actions.
- Approvals or conditions to receive access.
- Session/privilege provisioning only when needed.
- Protecting, managing, and rotating privileged credentials.
- Recording sessions, commands, or logs commensurate with risk level.
- Reconciled expiration and revocation.

Do not treat a user exiting the PAM interface as proof that privileges or sessions at the target system ended, if that underlying technology permits the session to continue.

### 6.3. Duty-Based Permissions and Temporary Provisioning

An engineer who only needs to read logs for an investigation should not automatically receive configuration modification rights. If the system offers a `log-reader` role, grant read access scoped to the relevant log area; for sensitive incidents, temporary rights can be constrained by time window, environment, and approver.

## 7. Downgrade: The Hardest Part Is Verifying Real Revocation

Reducing permissions is often viewed as "unchecking" a role. In reality, permissions may persist across many places:

| Grant Path | Why Access Persists | Verification Measure |
|---|---|---|
| IdP Group | Nested groups or attributes automatically re-add | Compute effective membership and inspect assignment rules |
| Local role in SaaS | Permissions granted manually outside connector | Read role/entitlement list directly in SaaS |
| SCIM/API | Connector failed or revocation support incomplete | Inspect detailed responses and read target state |
| Cloud IAM | Roles attached via groups, inherited policies, or other resource scopes | Calculate effective permissions via cloud mechanisms |
| Database / file share | Direct grants or old owner not transferred | Reconcile ACLs and users/roles inside DB/file system |
| Tokens, sessions | Issued access tokens remain valid, session caches | Revoke or bound lifetimes per system capabilities |
| PAM/JIT | Privileged session still running or TTL unexpired | Inspect session, permission, and credential states |
| API keys/service accounts | Credentials independent of user groups | Manage credentials and ownership in a separate lifecycle |

### 7.1. Removing One Grant Source May Not Remove Effective Access

Suppose Binh receives `reports.export` from both the `analyst` group and a direct grant. After removing Binh from the group, the direct grant remains. Therefore:

- **Action performed:** remove group membership.
- **State to prove:** Binh cannot export reports against policy.
- **Evidence:** query entitlements at the target system or check effective access via API mechanisms, accounting for session/token lifetimes.

This is critical when users change roles repeatedly and permissions accumulate over years.

### 7.2. Tokens and Sessions After Privilege Reduction

In some implementations, self-contained access tokens carry permission claims at issuance time. After removing a role, old tokens may still be accepted by APIs until expiration or until revocation/state checks intervene. Instantaneousness of revocation depends on architecture.

Distinguish:

- **Entitlement updated at the source**.
- **No new tokens/sessions issued with old permissions**.
- **Old tokens or sessions expired/invalidated**.
- **Target resource actually denies actions no longer allowed**.

For high-risk permissions, organizations can use short-lived tokens, revocation/invalidation mechanisms, API-level policy checks, or other platform-compatible measures.

### 7.3. Reducing Permissions Does Not Mean Locking the Entire Account

An employee loses approval rights yet continues working in another department. Mover's objective is revoking **permissions no longer valid** while maintaining permissions still needed per policy; deleting the account outright can disrupt normal operations.

## 8. How Do RBAC and ABAC Support Privilege-Level Changes?

### 8.1. RBAC: Mapping Roles to Permission Sets

RBAC typically manages job roles or technical roles:

~~~text
support-agent:
  - tickets.read.assigned
  - tickets.update.assigned

support-supervisor:
  - tickets.read.team
  - tickets.update.team
  - quality-report.read
  - refunds.approve.limited
~~~

During Mover, IAM must recalculate role assignments and entitlements rather than keeping every role ever held. Role names are just labels; internal permissions must be maintained and checked for consistency across policy versions.

### 8.2. ABAC: Changing Privilege Levels via Attributes

ABAC decides based on attributes of **subject, resource, action, and environment**. For example, someone allowed to approve refunds needs:

- `user.employmentStatus == "active"`.
- `user.role == "support-supervisor"`.
- `refund.region == user.region`.
- `refund.amount <= user.approvalLimit`.
- Authentication, session, or device conditions per policy.

When a user switches branches, updating `user.region` can alter effective access immediately if the API evaluates fresh attributes on every request. However, if applications **cache attributes inside tokens** or replicate them locally, refresh/sync mechanisms are needed so old access does not linger.

### 8.3. Example Pseudo-Policy Combining RBAC and ABAC

~~~text
function canApproveRefund(principal, refund, session):
    if principal.status != ACTIVE:
        return DENY

    if not principal.hasRole("support-supervisor"):
        return DENY

    if refund.region != principal.region:
        return DENY

    if refund.amount > principal.approvalLimit:
        return DENY

    if session.authStrength < policy.requiredAuthStrength:
        return STEP_UP_OR_DENY

    return ALLOW
~~~

This is pseudocode. Real platforms must verify attributes from trusted sources; APIs must never take `role`, `region`, or `approvalLimit` from an unverified self-declared request.

## 9. IdP, SSO, SCIM, and Target Systems During Elevation/Downgrade

A Mover workflow may traverse multiple components:

~~~mermaid
sequenceDiagram
    participant HR as HR / change source
    participant IAM as IAM Lifecycle Workflow
    participant Owner as Owner / approver
    participant IdP as IdP / Groups & Roles
    participant SaaS as Target SaaS / API
    participant Audit as Audit log
    HR->>IAM: Role changed, effectiveAt
    IAM->>IAM: Compute entitlement diff and check SoD
    IAM->>Owner: Request approval for sensitive access if needed
    Owner-->>IAM: Decision with evidence
    IAM->>IdP: Remove old role / assign new role per policy
    IAM->>SaaS: SCIM / API / manual task
    SaaS-->>IAM: Execution result
    IAM->>SaaS: Readback actual entitlements
    SaaS-->>IAM: Effective access / target state
    IAM->>Audit: Final status and evidence
~~~

**IdP:** stores/orchestrates identities, groups, roles, attributes, and authentication configuration depending on the product. Updating the IdP does not guarantee all systems received the change.

**SSO:** enables users to log into multiple applications. Successful SSO login does not prove the user can perform every action inside an app. Nor does SSO automatically handle all local roles, API keys, or issued sessions.

**SCIM:** supports provisioning and syncing Users/Groups/attributes to compatible apps. The extent to which **app roles, SaaS-specific permissions, or API keys** sync depends on the connector and product; never assume everything updates automatically.

**RBAC/ABAC at target systems:** where access decisions on operations and data are enforced. IAM must reconcile state there.

For example, an employee leaves the `finance-approver` role:

1. HRIS records the effective change.
2. IAM updates groups/roles in the IdP.
3. The connector updates groups and roles in the finance SaaS if supported by the integration.
4. The finance system may still retain direct grants or issued sessions.
5. The workflow verifies `payment.approve` is actually blocked, resolves any exceptions, and logs evidence.

Never treat a `200 OK` response from one API as proof that all permissions across all systems are right.

## 10. Sequencing Changes and Handling Errors Across Asynchronous Systems

IAM, SaaS, cloud, and database platforms typically do not share an atomic transaction. A permission change can succeed in system A yet fail in B.

### 10.1. Choosing Order by Risk and Continuity

For instance, moving from payments to auditing may require:

- Revoking **payment approval** rights before granting **transaction auditing** rights, if SoD policy forbids both concurrently.
- Granting new data viewing permissions on the effective date so work is uninterrupted.
- When temporary handover is required, defining an approved, narrowly scoped overlap window with an expiration time.

There is no fixed rule to always "grant first, revoke later" or vice versa for every app. Workflows must explicitly encode specific constraints and control ordering.

### 10.2. Idempotency and Duplicate Event Handling

Event systems may replay a request, or connectors may retry after timeouts. A safe workflow strives for **idempotency**: re-running the same valid event produces no surplus permissions or off-target changes.

Techniques include:

- Event IDs and identity state versions to skip already-processed events.
- "Set target state" operations rather than uncontrolled "append permission."
- Target reconciliation before/after retries.
- Policies for out-of-order events, e.g., an old Mover arriving after Leaver.
- Correlation IDs for every command and result.

### 10.3. Do Not Roll Back by Arbitrarily Re-Granting Dangerous Permissions

If granting new permissions fails after old permissions were revoked, "rolling back" by re-granting all old permissions can create SoD risks or break new policies. Pre-define **safe fallback states**, remediation plans, and authorized decision-makers for exceptions.

When old access was revoked for security reasons, never restore it automatically just to achieve operational "all-or-nothing."

### 10.4. Job Statuses Must Express Reality Accurately

A workflow can separately track:

| Status | Meaning |
|---|---|
| REQUESTED | Request/event received |
| VALIDATED | Identity, source, and input policy verified |
| APPROVAL_PENDING | Awaiting authorized approver |
| APPLYING | Executing at target systems |
| PARTIAL | One or more systems have not reached target state |
| VERIFIED | Actual permissions verified against target |
| FAILED / ESCALATED | Error requiring remediation or exception decision |

The state model is only an example. Most important is distinguishing **command dispatched**, **operation result received**, and **effective access verified**.

## 11. Special Case: Service Accounts and Applications Changing Privilege Levels

Service accounts, application principals, and workload identities also experience Mover: promoting a pipeline from dev to production, changing target APIs, enabling write permissions for a formerly read-only job, or transferring bot ownership between teams.

For example, `billing-exporter` currently reads aggregated invoice data. When a new feature needs to write processed files to a storage repository:

- Grant write rights strictly to the required new bucket/path, never wildcard administrator.
- Maintain separation between production and staging principals across trust boundaries.
- Identify technical/business owners, workload source, and trust relationships (issuer, subject, audience).
- If using secrets/certificates, assess rotation or issuing new credentials upon environment changes.
- Revoke old API grants/trusts once no longer used by the workload.
- Record which app did what, on which resource, and during what timeframe.

**Do not run long-lived workloads under an employee's personal account.** When that person changes roles or leaves, adjusting personal access can inadvertently break services, or the organization leaves a high-privilege personal account active to keep jobs running.

A service principal may not exist in HRIS; its Mover workflow should originate from **application catalogs, deployment changes, or service owner approvals**, then be orchestrated by IAM under the same principles of least privilege, time bounds, and readback.

## 12. Practice Example: Privilege-Level Change for a Finance Officer

### 12.1. Context

Hoa is an accounting specialist who can enter payment requests but cannot approve them. For two weeks, Hoa is assigned to cover for the team lead and must approve small amounts. After two weeks, she returns to her previous duties.

**Illustrative policy:**

- `payment.request.create`: create requests.
- `payment.approve.limited`: approve within department limits.
- SoD: the creator of an item must not self-approve that exact item.
- `payment.approve.limited` is valid only during the delegated period and within the exact scope.

### 12.2. Desired Input

~~~yaml
eventId: mover-fin-2026-011
principal: user-hoa
type: TEMPORARY_PRIVILEGE_ELEVATION
request:
  permission: payment.approve.limited
  resource: finance-system
  scope:
    businessUnit: north
    maxAmount: 50000000
  effectiveFrom: "2026-11-23T09:00:00+07:00"
  effectiveUntil: "2026-12-07T18:00:00+07:00"
  approvalId: "FIN-APP-902"
controls:
  enforceSeparationOfDuties: true
  requireStrongAuthentication: true
  revokeOnExpiry: true
~~~

This is **illustrative** YAML, not configuration directly importable into an IAM system. Amounts, timestamps, and conditions serve educational illustration only.

### 12.3. Proper Execution

1. Verify the request from the manager/owner and the two-week coverage assignment.
2. Reconcile Hoa's account, current accounting permissions, and manually assigned rights.
3. Check SoD. If policy forbids one person from both creating and approving the same item, the API must enforce the constraint at the **transaction level**, even while that person temporarily holds both capabilities.
4. Approve the elevated permission with exact scope, monetary limit, and start/end times.
5. Provision the permission at the IdP/finance system per actual integration.
6. Test that Hoa can approve **valid** items, and is denied items exceeding the limit, outside the department, or self-created against policy.
7. Upon expiration, revoke the role, handle tokens/sessions, and reconcile directly inside the finance system.
8. Save the event, approval, timestamps, outcome, and any exceptions.

### 12.4. Incorrect Outcomes to Catch

| Symptom | Why It Is Wrong | Remediation |
|---|---|---|
| Granting approval role without an end date | Temporary access becomes permanent | Attach TTL, revocation schedule, and verification |
| Hoa can approve for every department | Scope exceeds assignment | Narrow resources and ABAC conditions |
| Hoa self-approves items she created | Duties conflict | Enforce SoD at transaction/API layer |
| IdP role removed yet local role remains | Residual access | Reconcile local entitlements and revoke directly |
| Old session keeps approving after expiry | Session/token ignores change | Control sessions, tokens, and APIs per system support |
| Worker logs `COMPLETE` when a connector fails | Loses evidence of unrevoked access | Mark PARTIAL, escalate, and retry under control |

## 13. Audit Trail and Proving Access Changed

For sensitive privileges, a log entry reading "updated group" rarely explains the risk adequately. Systems should correlate:

- **Event:** who/which source reported the change, and when does it take effect?
- **Decision:** before/after entitlements, which policy/SoD rules were evaluated, and who approved?
- **Execution:** which system received grant/revoke, when, and with what result?
- **Reconciliation:** are effective permissions and sessions/tokens at the target accurate?
- **Exceptions:** does overlapping access have justification, owner, and expiration date?
- **Conclusion:** is it VERIFIED or still PARTIAL/PENDING?

An illustrative audit record:

~~~json
{
  "eventId": "mover-2026-0045",
  "subjectId": "user-214",
  "changeType": "REVOKE",
  "permission": "refund.approve",
  "resource": "finance-api",
  "effectiveAt": "2026-11-24T08:00:00+07:00",
  "approvedBy": "finance-data-owner",
  "executor": "iam-provisioning",
  "executionStatus": "SUCCESS",
  "verificationStatus": "CONFIRMED_REVOKED",
  "correlationId": "IAM-CHG-4118"
}
~~~

Never record `CONFIRMED_REVOKED` merely because a connector returned `SUCCESS`. Verification status must rely on readback evidence or checks suitable for the target system.

### 13.1. Effectiveness Metrics

| Metric | Meaning | What Must Be Distinguished |
|---|---|---|
| Time to valid elevation | From request approval/eligibility until access is ready | Approval wait time vs. technical processing time |
| Time to downgrade | From when access ceases to be valid until revocation is verified | "Command sent" vs. "access invalidated" |
| Residual permissions after Mover | Entitlements persisting without remaining justification | Does it count direct grants, nested groups, and tokens? |
| End-to-end Mover completion rate | VERIFIED workflows divided by due workflows | Do not count PARTIAL as complete |
| Timely JIT expiration rate | Temporary rights revoked and verified on schedule | Overdue transition permissions |
| Resolved SoD conflicts | Conflicting permissions blocked or validly mitigated | Do not count unhandled alerts |

Define denominators, reporting periods, and application risk tiers. Avoid setting identical SLAs for viewing public information and administering production databases.

## 14. Common Misconceptions

**"Promotion means keeping all old permissions and adding new ones."** Incorrect. Old permissions no longer serving duties must be reviewed, even when moving up in rank.

**"Downgrading only requires removing a role in the IdP."** Insufficient. Applications may keep local grants, cloud roles, unexpired tokens, or permissions granted from elsewhere.

**"If SSO is enabled, SaaS apps definitely update permissions immediately."** SSO mainly handles authentication/sign-in; entitlement sync depends on SCIM/APIs, app architecture, and reconciliation.

**"Being allowed to approve payments means being able to self-approve items you created."** SoD can block the behavior at transaction level even if both features appear in the UI.

**"JIT access expiring in the UI means the admin session ended."** Depending on the system, old sessions/tokens may require separate termination or state checks.

**"When granting new access fails, just roll back by re-granting all old access."** Doing so can restore privileges revoked for security reasons. Handle failures per safe state and approved policies.

**"Service accounts don't have Mover."** Applications/workloads changing function, environment, APIs, or owners also change permission requirements and trust sources.

## 15. Self-Check Exercises

### Scenario A: Elevation with an SoD Conflict

Minh is newly appointed as a purchasing approver. Previously Minh had vendor creation rights, and policy forbids one person from both creating vendors and approving payments to the same vendor. Can the new manager role be granted as-is?

**Hint:** Analyze effective entitlements and transaction objects; grant only after resolving the conflict (revoking unneeded permissions, segregating duties, or approved compensating controls), not based purely on job title.

### Scenario B: Branch Transfer

An has permission to view Branch A customer data and transfers to Branch B. The system added `region=B`, yet current tokens still hold `region=A` and group A remains active.

**Hint:** Update the attribute source, remove permission A, refresh permission/token evaluation mechanisms, and verify Branch A data is no longer accessible unless policy allows.

### Scenario C: Temporary Elevation During an Incident

An engineer needs production configuration edit rights for 40 minutes to resolve an outage. The engineer proposes granting `global-admin` for three months so "next time is convenient."

**Hint:** Apply least privilege, resource-scoped rights, JIT/TTL, and audit. A 40-minute need does not justify standing three-month privileges.

### Scenario D: Permission Removed Yet Still Usable

The data owner confirms removing an account from the `invoice-approver` group. The employee can still approve invoices in the SaaS app.

**Hint:** Investigate local roles/direct grants, other groups, tokens/sessions, caches, and provisioning connectors; read back effective permissions before declaring completion.

### Scenario E: Service Account Changes Environments

Job `build-release` used a staging deployment role. When deploying to production, operations added the production role to the same principal and kept the old secret.

**Hint:** Assess separating principals per environment, scoped production rights, trust relationships and credentials, approval controls, and revoking old permissions if no longer needed.

## 16. Privilege-Level Change Implementation Checklist

Before closing a Mover event, verify:

1. **Identity:** are subject ID and change source authenticated?
2. **Timing:** immediate or future effective time; is there an end time?
3. **Expected access:** are actions, resources, scope, conditions, and new roles defined?
4. **Actual access:** were direct grants, nested groups, local roles, cloud policies, service accounts, and credentials checked?
5. **SoD/least privilege:** are there duties conflicts or overly broad rights requiring blocking/approval?
6. **Order:** does the grant/revoke plan ensure risk control and operational continuity?
7. **Temporary grants:** are JIT/TTL, scope bounds, and automatic revocation in place?
8. **Integrations:** are IdP, SCIM, target APIs, and manual steps completely addressed?
9. **Sessions/tokens:** were old permissions in tokens/sessions evaluated by risk level?
10. **Readback:** did target systems confirm effective permissions match policy?
11. **Errors:** are PARTIAL state, safe retries, escalations, and owners defined?
12. **Audit:** are event, approver, before/after, commands, timestamps, and outcomes traceable?

**Key takeaway:** In the Mover lifecycle, privilege-level change is the process of **recalculating valid permissions, removing unnecessary permissions, granting the right new permissions, and verifying target system states**. Combining RBAC/ABAC, risk-based approvals, SoD, PAM/JIT, IdP/SCIM, and auditing lets organizations meet new job demands without accumulating residual access.
