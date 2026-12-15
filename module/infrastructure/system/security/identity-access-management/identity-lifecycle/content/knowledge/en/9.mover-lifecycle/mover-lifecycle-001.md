# What Is Mover in the IAM Identity Lifecycle?

## 1. The Mover Concept

**Mover** is the stage in which an existing identity **changes its position, role, organizational unit, project, working relationship, or resource usage conditions**, creating a need to **re-evaluate access**. In the **Joiner–Mover–Leaver (JML)** model of Identity and Access Management (IAM), Mover keeps a user's permissions aligned with their **current** duties when their job changes.

For example, an employee moves from the Sales department to Finance. That person's account and identity continue to exist, but access to view Sales customer data may no longer be necessary; access to financial reports should only be granted according to the corresponding policies and approvals. If the system only adds new permissions without addressing old permissions, the user will accumulate access (*privilege accumulation*).

Therefore, Mover comprises two simultaneous tasks:

1. **Grant or adjust** permissions required for the new job, with valid conditions and approvals.
2. **Revoke or restrict** permissions that are no longer appropriate for the previous role, including exceptions, direct entitlements, sessions, and related credentials.

The key point is that **Mover does not mean creating a new identity**. The goal is usually to maintain a single managed identity, updating attributes and the permission set associated with active working relationships. Cases involving a legal entity transfer, an identity source change, or a contract change may require a more complex account linking workflow.

### 1.1. How Does Mover Differ from Joiner and Leaver?

| Stage | Typical Events | Primary Objective | Common Mistakes |
|---|---|---|---|
| **Joiner** | Onboarding, starting a contract, joining a project | Verify, create/link accounts, grant initial access | Granting broader access than needed or activating too early |
| **Mover** | Team transfer, role change, project change, promotion, manager change | Recalculate the permission set and revoke invalid deltas | Only adding new permissions while leaving old privileges intact |
| **Leaver** | Resignation, contract expiration, end of engagement | Block login and revoke all invalid permissions | Lingering sessions, local accounts, or residual tokens |

An individual may go through Mover multiple times; each time requires re-evaluating **effective access**, not just a single organizational attribute.

### 1.2. What Objects Does Mover Affect?

- **Identity:** the identifier linking a person to HR data and accounts; usually kept stable.
- **Identity attributes:** department, position, manager, project, location, contract type, job level.
- **Accounts:** status or attributes at the IdP and applications, including internal accounts and linked accounts.
- **Entitlements:** groups, roles, read/write permissions, approval permissions, API permissions, administrative permissions, project-scoped permissions.
- **Sessions and credentials:** application sessions, refresh tokens, personal access tokens, SSH keys, or independent credentials that may carry old permissions.
- **Approvals and ownership:** resource owners, managers, approvers, or persons accountable for service accounts.

Not every profile change requires changing permissions. Updating the spelling of a display name may only require attribute synchronization, whereas a small change in a **transaction approval role** may require immediate privilege revocation.

## 2. Events That Trigger Mover

Mover usually begins with an **authoritative business event**. For employees, the primary source may be **HRIS/HCM**; for contractors or partners, the source may be a contract management system, partner management system, or internal sponsor.

| Event | Example | Potential Impact on Access |
|---|---|---|
| **Department transfer** | Sales → Finance | Revoke Sales permissions, grant Finance permissions per policy |
| **Title/role change** | Analyst → Team Lead | Add approved management permissions, review old permissions |
| **Project change** | Project A → Project B | Remove access to Project A resources, grant corresponding access in Project B |
| **Manager change** | Reporting to a new manager | Change approval routing, review exceptions and delegations |
| **Legal entity or tenant change** | Subsidiary X → Y | Review trust boundaries, accounts, and data policies |
| **Contract type change** | Contractor → employee | Review identity source, effective date, and worker-type permissions |
| **Secondment or temporary rotation** | Working for another team for three months | Time-bound overlapping access, automatic revocation |
| **Long-term leave/suspension** | Temporarily halting duty execution | May temporarily restrict or lock access per policy |
| **Organizational restructuring** | Changing unit codes, merging departments | Control bulk impact, avoid erroneous grants/revocations |

The data source only tells you **what changed**. Deciding **which permissions need to change** belongs to IAM/IGA policy, business units, and resource owners.

It is necessary to distinguish:

- **Event occurrence date:** when HR records the decision.
- **Effective date:** when the new permissions or relationship begin to apply.
- **Execution date:** when the IdP and applications actually change state.
- **Verification date:** when the system confirms that permissions at the target match requirements.

If HR records a department transfer decision two weeks in advance, IAM must process it at the right effective milestone according to policy; it should not assume new permissions are granted immediately upon receiving the message.

## 3. Why Is Mover Prone to Leaving Residual Access?

During Joiner, the system typically provisions access from a defined baseline permission set. Across multiple Mover events, a user may be granted additional roles, groups, exceptions, and privileges for different assignments. If old permissions are not revoked, **actual permissions grow over time while job requirements do not increase proportionally**.

Suppose a user successively holds:

1. **Sales Analyst:** allowed to view customer profiles and sales forecasts.
2. **Finance Analyst:** allowed to view financial reports, without needing detailed customer profiles.
3. **Finance Lead:** allowed to approve certain reports and coordinate the team.

If after each transition IAM only adds new permissions, the user may end up holding Sales, Finance Analyst, and Finance Lead permissions simultaneously. This violates **least privilege**, can create **Separation of Duties (SoD)** conflicts, and increases the blast radius if the account is compromised.

Common sources of residual access include:

- Old groups in the IdP or identity directory that were not removed.
- Permissions assigned **directly inside the application**, invisible when inspecting IdP groups alone.
- Roles inherited from nested groups or other roles.
- Exception permissions granted by an old project without an expiration date.
- Separate credentials such as API tokens, SSH keys, certificates, or local accounts.
- Active application sessions that may retain claims or permissions already loaded into the session.
- Delegation permissions or the ability to approve on someone else's behalf.
- Permissions to create or manage a **service account** belonging to the previous team.

**Removing a group in the IdP is one step**, but it is not proof that every access path has ceased to be valid.

## 4. Sources Involved in the Mover Process

An effective Mover flow requires coordinating multiple systems, each with its own responsibilities.

| Component | Role in Mover | Limitations to Remember |
|---|---|---|
| **HRIS/HCM** | Announces personnel changes, positions, and effective dates | Does not decide all business entitlements |
| **Project/contract source** | Confirms assignments, sponsors, non-HR allocations | Does not replace authoritative HR personnel facts |
| **IAM/IGA** | Orchestrates, computes desired access, approves, audits, reconciles | Must connect to enforcement systems to take effect |
| **IdP / directory** | Updates attributes, groups, status, and sign-in policies | Does not see all local permissions or independent tokens |
| **SSO / Federation** | Transmits authentication information and claims across trust domains | Active tokens/sessions may not yet reflect changes |
| **SCIM / API provisioning** | Updates accounts or groups in supported applications | Applications may not sync all roles/permissions |
| **RBAC/ABAC policy** | Decides access based on roles, attributes, and context | Attributes require accurate and timely sources |
| **Resource owner** | Approves new permissions, exceptions, access conditions | Should not self-approve sensitive access against policy |
| **Audit / monitoring** | Tracks events, execution, drift, and revocation latency | A "command sent" log does not prove permissions were lost |

```mermaid
flowchart TD
    A["HRIS / project system / sponsor"] -->|"Role change event, effective_at"| B["IAM / Mover orchestrator"]
    B -->|"Resolve identity and source state"| C["Identity / assignment store"]
    B -->|"Compute new access, check SoD"| D["IGA / RBAC / ABAC"]
    D -->|"Approve sensitive access"| E["Resource owner"]
    E -->|"Approval result"| D
    D -->|"Target entitlement set"| B
    B -->|"Update attributes, groups, and policy"| F["IdP / directory"]
    B -->|"SCIM / API grant or revoke"| G["Target applications"]
    F -->|"SSO / federation"| G
    B -->|"Request revocation of sessions, tokens/credentials"| G
    G -->|"Read back actual access"| H["Reconciliation / audit"]
    F -->|"IdP state"| H
    H -->|"Drift, retry, exception handling"| B
```

The success of Mover is confirmed by the **final state**, including both the permissions that are present and the permissions that are no longer allowed.

## 5. Core Principle: Recalculating the Permission Set

Instead of the **"when an event arrives, add a group"** model, Mover should start by determining **the permission set the user needs after the change**.

Let:

- `D` (*desired access*): the desired permission set based on the **new** role/relationship, plus active approved exceptions.
- `A` (*actual effective access*): the permission set currently in effect across the systems, sessions, and granting mechanisms to be checked.
- `G = D \ A`: permissions that need to be newly granted.
- `R = A \ D`: permissions that need to be revoked.

Illustrative pseudocode:

```text
current = discover_effective_access(identity, connected_targets)
desired = evaluate_policy(
    identity = identity,
    active_assignments = current_authoritative_assignments(),
    approved_exceptions = active_time_limited_exceptions(),
    policy_version = current_policy_version()
)

to_grant  = desired - current
to_revoke = current - desired

validate_separation_of_duties(desired)
approve_sensitive_grants(to_grant)
apply_revoke(to_revoke, according_to_risk_and_effective_time())
apply_grant(to_grant, only_when_approved_and_eligible())
verify_effective_access_against_policy()
```

This is **conceptual pseudocode**, not an actual product API. Effective access levels can come from multiple sources that cannot be immediately reduced to a simple set: nested groups, deny policies, dynamic attribute-based permissions, application roles, tokens, or delegations.

### 5.1. Four Decision Types for an Entitlement

| Access Before Mover | Access After Mover | Decision |
|---|---|---|
| Present | Still needed | **Keep** and verify continuing conditions |
| Absent | Needed | **Grant** after sufficient approvals |
| Present | No longer needed | **Revoke** and verify |
| Absent | Not needed | **Do not grant** |

Beyond these four cases, there is also **changing permission conditions**: the user may still view reports, but only in `department=FIN` or `project=P2` instead of the previous scope. Policies/attributes must be updated and the data they can actually access must be verified, rather than merely keeping the role label unchanged.

### 5.2. Why Reconcile Effective Access?

If an application has a `project-viewer` group and a directly assigned `exporter` role, removing the user from the group may only revoke project viewing while data export remains active. Therefore, Mover requires a sufficiently granular **permission inventory** to detect grant channels outside standard group lists.

When permissions in an application cannot be fully read, the **observability level** and a manual verification procedure must be clearly documented. "Revocation complete" cannot be concluded solely from a successful IdP update.

## 6. The Mover Workflow from Event to Completion

### Step 1 — Receive and Validate the Change Event

The event arrives from the HRIS, project system, or another authoritative source. IAM checks:

- Source identity and message validity.
- Worker ID, employment/assignment ID, or a stable linking key.
- Change type, old/new records, and effective timestamp.
- Version or deduplication mechanism.
- That the relationship condition still exists and has not been canceled or superseded by another update.

Do not rely solely on email, display name, or a user-supplied claim to identify which personnel member is changing roles.

### Step 2 — Determine Impact and Access Scope

IAM resolves the correct identity and reconciles existing assignments and accounts. Relevant target systems may include the IdP, old project applications, new applications, administrative privileges, local accounts, delegation rights, and independent credentials.

A `department_id` change event may only affect a few roles; an `employment_type` or `legal_entity` change may entail broader access conditions and tenant boundaries.

### Step 3 — Compute Target Access and Check Conflicts

IAM/IGA uses RBAC, ABAC, entitlement rules, and active exceptions to calculate the new permission set. Especially sensitive permissions or roles that cause SoD conflicts must be addressed before granting.

For example, a user who creates payment requests may **not self-approve** the same transaction. If Mover gives that person both permissions, the workflow must reject the invalid combination or require handling per SoD policy.

### Step 4 — Approve and Schedule

The new resource owner confirms the permissions to be granted. The previous manager or previous group owner may be notified to confirm handover, depending on the workflow.

It should be clearly specified:

- Which permissions are **revoked immediately** and which are revoked when the event takes effect.
- Whether **temporary overlapping access** is permitted for handover.
- Who approves overlapping exceptions and until when they are bounded.
- Whether step-up authentication or identity re-verification is needed for high-risk permissions.

### Step 5 — Execute Changes at the IdP and Target Systems

Depending on policy and dependency order, the workflow will:

1. Update department, role, manager, or project attributes at the target sources.
2. Revoke old permissions that are no longer needed.
3. Grant new approved permissions.
4. Terminate or refresh sessions/tokens carrying old permissions where the system supports it.
5. Update local accounts, application roles, credentials, and other special permissions.
6. Track the result of each operation without hiding grant/revocation failures behind an aggregate success status.

**The order of grant and revocation is not fixed for all scenarios.** For sensitive permissions or SoD, conflicting permissions may need to be revoked before granting new ones. For work requiring continuous handover, an approved, self-expiring overlap window may be allowed. Do not default to "grant first, revoke later" for every case.

### Step 6 — Reconcile, Record Results, and Handle Drift

After operations finish, IAM reads back actual permissions at the targets. Results should distinguish:

- `REQUESTED`: request has been created.
- `APPROVED`: business-approved.
- `SENT`: command sent to the connector.
- `APPLIED`: target system reported the change was applied.
- `VERIFIED`: actual state has been confirmed.
- `FAILED` / `PARTIALLY_APPLIED`: error occurred or only partially completed.

These states are only **workflow design examples**. An application returning `200 OK` or a job succeeding does not guarantee permissions have been invalidated across all layers; verification according to target capabilities is still required.

```mermaid
sequenceDiagram
    autonumber
    participant HR as HRIS / Project Source
    participant IAM as IAM / IGA
    participant Owner as Resource Owner
    participant IdP as IdP
    participant App as Target Apps
    HR->>IAM: Worker role change + effective_at
    IAM->>IAM: Resolve identity, compute D/A, SoD
    IAM->>Owner: Request approval for sensitive new access
    Owner-->>IAM: Approve or reject
    IAM->>IdP: Update attributes and groups
    IAM->>App: Revoke old permissions
    IAM->>App: Grant approved new permissions
    IAM->>App: Revoke/refresh sessions, tokens if needed
    App-->>IAM: Execution result
    IAM->>App: Query effective access
    App-->>IAM: Actual state
    IAM->>IAM: Record VERIFIED or open failure exception
```

## 7. RBAC and ABAC When Users Change Roles

**RBAC (Role-Based Access Control)** maps roles or groups to entitlements. **ABAC (Attribute-Based Access Control)** allows decisions based on user, resource, and context attributes.

### 7.1. When Using RBAC

Example:

| Role | Baseline Permissions That May Be Granted |
|---|---|
| `sales_analyst` | View aggregated sales reports |
| `finance_analyst` | View assigned financial reports |
| `finance_lead` | View team reports, exercise approved management permissions |

When transitioning from `sales_analyst` to `finance_analyst`, IAM does not merely add `finance_analyst`; it must evaluate and revoke permissions tied solely to `sales_analyst`. If common permissions belong to multiple roles, the operation must not accidentally revoke permissions that still have a valid basis.

**One person holding multiple valid roles** can happen, but each role must be tied to an appropriate duty, source, owner, and duration.

### 7.2. When Using ABAC

Conceptual policy example:

```text
allow(user, "read", report) when
    user.identity_status == "ACTIVE"
    and user.department_id == report.department_id
    and user.assigned_projects contains report.project_id
    and report.classification != "restricted"
```

If `department_id` changes from `SALES` to `FIN`, ABAC can alter effective access **without removing a role name**. However, the system must ensure attributes in the policy engine, tokens, caches, and applications are updated promptly. **Claims inside an already-issued access token do not change automatically** just because HRIS updates the department.

### 7.3. Combining Roles and Attributes

A common design: RBAC provides basic action permissions, while ABAC limits the object scope. For example, the `report_reader` role allows reading reports, but policy restricts reading to reports belonging to projects the user is currently assigned to.

During Mover, both the **role** and the **data scope** need re-evaluation; if only the role changes while all old project IDs remain, the user may still access data that no longer serves their work.

## 8. Effective Timing, Overlapping Access, and Handover

A Mover event may be known in advance, take effect immediately, or be corrected retroactively. Time design is a crucial factor in reducing incorrect permissions.

### 8.1. Future-Dated Role Transfers

If HR records on 23/11 that an employee will transfer on 01/12:

- IAM can **plan** and request approvals for new permissions ahead of time.
- Pre-creating accounts or pre-configuring must be separated from permissions **actually taking effect**.
- At the policy-defined milestone, the system executes grants/revocations and re-verifies.
- If HR cancels or postpones the transfer date, unexecuted schedules and prepared permissions must be handled accordingly.

### 8.2. Handover Requiring Overlapping Access

An employee may need to view data from both the old and new teams for handover. If the organization permits this:

- Clearly record the **reason, resource scope, and approver**.
- Set an **end date/time** for the overlapping access.
- Do not retain highly sensitive permissions or SoD conflicts if prohibited by policy.
- Automatically revoke upon expiration and reconcile the result.

**Justified overlapping access** differs from unmanaged residual access. Risk arises when there is no expiration and no clear accountability.

### 8.3. Emergency or Retroactive Transfers

If a user is immediately reassigned away from sensitive duties, IAM may need to revoke permissions ahead of any handover steps. If HR corrects an effective date in the past, the system should not simply replay all events in arrival order; it should compute the **current authoritative state**, identify permissions that should already have been revoked, and open a review if a period of excessive access occurred.

## 9. IdP, SSO, SCIM, and Access That Persists After Mover

The IdP and applications may store multiple copies of attributes/groups. Source changes do not necessarily propagate instantaneously.

| Layer | What Mover Typically Performs | Risk If Missed |
|---|---|---|
| **HRIS / project source** | Updates role, project, effective date | IAM computes from stale data |
| **IdP / directory** | Updates attributes and groups | SSO continues issuing old or incorrect claims |
| **SSO / federation** | Passes authentication/claims at sign-in | Existing sessions and old tokens may remain un-updated |
| **SCIM / provisioning** | Updates users, groups in SaaS | Apps have internal roles not governed by SCIM |
| **Business applications** | Revokes/grants entitlements, local permissions, delegations | Directly granted permissions remain active |
| **VPN / SSH / API** | Checks technical access and credentials | Independent credentials continue granting access |
| **IGA / audit** | Approves, stores change rationale, reconciles | Unknown why permissions remain or disappeared |

**Blocking new logins or changing claims at the IdP does not guarantee active sessions are revoked.** Applications may maintain separate session cookies; refresh tokens and access tokens have different lifecycles and revocation mechanisms. It is necessary to manage TTLs, logout/revocation/introspection mechanisms if supported by the system, and policies for emergency access.

For an application using **federated identity**, an external IdP may update roles, yet the application remains responsible for checking permissions against its own data. Receiving group claims from partners must have mapping rules and trust boundaries, never automatically letting an external party grant application admin rights.

## 10. Direct Permissions, Exceptions, and Separation of Duties (SoD)

The hardest permissions to detect during Mover are often outside standard role configurations:

- Permissions assigned directly to the user by an application administrator.
- Exceptions approved for an old project without an end date.
- Temporary roles used during incident response that were never revoked.
- Delegation permissions to approve on behalf of others.
- Administrative roles granted through a separate privileged account.
- Access to auxiliary systems or tenants not directly mapped by the HRIS source.

Each notable permission should be recorded with its **granting source**, **business justification**, **owner**, **approver**, **expiration**, and **revocation condition**.

### 10.1. SoD During Role Changes

For example, an employee previously had permission to **create payment requests**. After Mover, the new role allows **approving payments**. If that person retains both permissions for the same transaction scope, it may violate separation of duties policy.

The workflow must check permission combinations **before granting new ones**. Depending on policy, it may revoke the request-creation permission first, restrict approval scope, or route for exception handling with approved compensating controls.

### 10.2. Privileged Access Management (PAM)

For production or infrastructure administrative permissions, **time-bound permissions** and on-demand provisioning (*Just-in-Time privileged access*) should be preferred over standing privileges. When moving to a role that no longer requires administration, privileged roles, dedicated accounts, sessions, and credentials must be revoked and verified at the target.

Processing Mover on a regular user account **does not automatically update** all secondary privileged accounts if they are not properly linked to the identity.

## 11. Example Mover Event and Delta Calculation

Suppose an HRIS records employee `W-4119` transferring from Sales to Finance.

```json
{
  "event_id": "hr-transfer-2026-0152",
  "event_type": "WORKER_TRANSFERRED",
  "source_system": "HRIS-PRIMARY",
  "record_version": 152,
  "occurred_at": "2026-11-23T02:00:00Z",
  "effective_at": "2026-12-01T09:00:00+07:00",
  "subject": {
    "worker_id": "W-4119",
    "employment_id": "EMP-8301",
    "employment_status": "ACTIVE"
  },
  "previous_assignment": {
    "department_id": "SALES",
    "job_code": "SALES-ANALYST",
    "manager_id": "W-1008"
  },
  "new_assignment": {
    "department_id": "FIN",
    "job_code": "FIN-ANALYST",
    "manager_id": "W-1099"
  }
}
```

This is only an **illustrative schema**. In a real system, you might only receive a "worker changed" signal and then query the latest snapshot from the authoritative source. Every event must be authenticated, deduplicated, and processed according to version/effective time.

Application entitlements before and after might be:

| Entitlement | Before Mover | After Mover | Execution |
|---|---|---|---|
| `employee_portal.login` | Present | Present | Keep |
| `sales.report.read` | Present | Absent | Revoke |
| `sales.customer_export` | Present, exception until 30/11 | Absent | Revoke and check related tokens |
| `finance.report.read` | Absent | Present if policy allows | Grant |
| `finance.payment_approve` | Absent | Not yet approved | Do not grant |
| `project_p1.read` | Present | Only if P1 assignment remains valid | Check project conditions |
| `mfa_required` | Present | Present | Keep or strengthen policy per risk |

Changes in the table must be **verified against the actual permission source**. A `sales.customer_export` permission removed from an IdP group that remains in the application or an API token represents an **incomplete** Mover result.

## 12. End-to-End Example: Role Transition Across Three Stages

Suppose **Mai** is a Sales Analyst preparing to move to Finance and later promoted to Team Lead.

### Stage 1 — Before the Transfer

Mai has permission to read sales reports, access Customer A's project, and baseline employee access. All originate from the Sales role and a time-bound project permission. HRIS records the transfer to Finance effective 01/12/2026.

IAM reconciles the current permission list and discovers a customer data export permission granted directly without an expiration date. This permission is added to the cleanup list alongside the Sales group.

### Stage 2 — Transfer to Finance

The manager and data owner approve financial report read access. IAM:

1. Prepares the change plan and checks SoD.
2. Revokes Sales permissions no longer needed, including the data export exception.
3. Updates department and group attributes in the IdP.
4. Provisions the approved Finance role via connector or application API.
5. Checks old tokens/sessions and local permissions related to Sales resources.
6. Reconciles effective access and records status for each system.

If Mai needs access to Customer A's project for two extra days for handover, IAM retains this permission only with an approved, self-expiring exception.

### Stage 3 — Promotion

Six months later, Mai becomes Finance Team Lead. HRIS emits a new Mover event. IAM evaluates `finance_lead` permissions, especially transaction approval rights. If the new role conflicts with payment creation permissions Mai currently holds, the workflow must resolve the conflict **before granting approval permissions**.

This example shows that **Mover is a recurring activity**. If the first transfer left behind Sales permissions, the second promotion could produce a far riskier permission combination.

## 13. Special Mover Scenarios

### 13.1. One Person with Multiple Valid Assignments

An individual may simultaneously manage Project A and participate in Project B. Ending A does not mean the entire identity is invalid. Permissions should be linked to **specific assignments or relationships**; only revoke entitlements that no longer have any valid basis.

### 13.2. Contractor Switching Projects or Changing Sponsors

The Mover source may be a **Vendor Management System (VMS)** or project system rather than HRIS. Sponsor, contract, tenant, and project-scoped permissions must be updated. Specifically avoid letting a partner account retain access to an old project simply because the partner IdP still authenticates that account.

### 13.3. Legal Entity Transfer or IdP Change

Someone moving between two subsidiaries may require a different application, tenant, or IdP. IAM must **verify identity linkage**, transfer necessary permissions, and revoke permissions in the old domain. Do not automatically merge accounts based on matching email alone; use stable identity keys/relationships and a controlled linking workflow.

### 13.4. Bulk Changes After Restructuring

When an organization merges departments and changes organization codes, a single mapping rule can affect thousands of identities. It is necessary to determine scope, estimate grants/revocations, validate policies before applying, roll out in batches if appropriate, and be ready to remediate drift.

### 13.5. Leave of Absence or Suspension

A person still has an employment relationship but is not permitted access for a period of time. This can be handled as a Mover variant or a separate state flow; distinguish **temporary lock**, **contract termination**, and **return to work**. Do not automatically restore highly sensitive privileges without checking current conditions.

### 13.6. Changing a Service Account Owner

When the owner of a **service account**, bot, or workload identity changes teams, the service account may still need to keep running. IAM must trigger an **ownership transfer**, review associated permissions, credentials, repositories, and operating environments; key rotation or approver replacement may be required.

Do not automatically delete a critical workload simply because the owning employee changes roles. At the same time, do not keep a service account indefinitely without a valid owner. Workload lifecycles must rely on a service catalog, CMDB, or authoritative technical source.

## 14. Fault-Tolerant Operations and Handling Inconsistent States

### 14.1. Duplicate or Out-of-Order Events

HRIS webhooks may send the same `event_id` multiple times or deliver an older record version after a newer one has already been applied. The workflow needs to:

- Store event IDs and record versions for **idempotency**.
- Check the current snapshot if the event lacks sufficient information or is suspected of being stale.
- Not grant/revoke based on stale, unreconciled events.
- Detect canceled HR decisions or changed effective times.
- Record history of permission calculations and policy versions.

A retried revocation operation must be safe if the permission has already been revoked; retrying a grant must not create duplicate accounts or duplicate grants.

### 14.2. Only Some Applications Update Successfully

If the IdP updates successfully but a SaaS app returns an error when removing an old role, Mover still leaves **residual access**. IAM should store per-target results and handle retries per policy. High-risk permissions or SoD-prohibited permissions should be prioritized, applying compensating controls according to system capabilities.

Do not transition the entire workflow to `COMPLETED` when only less critical steps succeeded.

### 14.3. Compensating Actions and Rollback

If new permissions cannot be granted on time, the organization may have temporary support procedures. However, **do not automatically restore revoked old permissions**, as doing so may violate security policy or create SoD conflicts. Any remediation must be based on current business justification and risk, with approval and a time limit.

### 14.4. Periodic Reconciliation

Event-driven workflows enable fast reactions but do not guarantee every event is received. Periodic **reconciliation** compares HRIS/assignments and desired access against actual states in the IdP and applications; it detects orphaned accounts, stale groups, expired exceptions, and drift from manual administrative changes.

## 15. Audit Evidence and Mover Metrics

A solid Mover record makes it possible to explain **why access changed, who approved it, what actions were executed, and whether they were verified**.

| Evidence Group | Example Fields | Meaning |
|---|---|---|
| Identity | `identity_id`, `worker_id`, `employment_id` | Identifies the correct subject and relationship |
| Source event | `event_id`, `source_system`, `record_version` | Traces source and prevents duplicate processing |
| Timestamps | `occurred_at`, `effective_at`, `executed_at`, `verified_at` | Measures latency and when permissions actually changed |
| Access | `desired_entitlements`, `observed_entitlements` | Compares desired vs. actual permissions |
| Approval | `request_id`, `approver`, `justification`, `valid_until` | Records basis for grants and exceptions |
| Policy | `role_mapping_version`, `sod_check_result` | Explains the applied logic |
| Execution | `target_system`, `operation_id`, `result` | Tracks changes per system |
| Exceptions | `failure_reason`, `owner`, `remediation_status` | Manages errors so residual access is not missed |

Full access tokens, authentication secrets, or sensitive HR records do not need to be placed in logs for auditability. Store sufficient metadata and secure references to support investigations.

### 15.1. Operational Metrics

- **Mover completion time:** from when the change takes effect until the permission set is verified to match.
- **Revocation latency:** delay in revoking old permissions across target systems, especially sensitive permissions.
- **Residual access count/rate:** number of permissions lacking a valid basis that remain effective.
- **Exception expiry compliance:** percentage of overlapping/exception permissions revoked on time.
- **SoD conflict rate:** number of role changes creating conflicts requiring resolution.
- **Reconciliation coverage:** percentage of applications whose effective access can be reconciled.
- **Provisioning failure rate:** grant or revocation operations that failed, were delayed, or required manual handling.
- **Orphan and privileged account findings:** accounts lacking owners or privileges still tied to old duties.

Specific SLAs must be based on sensitivity, business needs, and organizational regulations. Production administrative privileges generally require faster response than public data read access.

## 16. Testing Typical Mover Scenarios

| Test Scenario | Expected Outcome |
|---|---|
| Employee transfers Sales → Finance | Unnecessary Sales access revoked; approved Finance access granted |
| Common permission belongs to two valid roles | Retained if a valid basis remains |
| Mover to a role with an SoD conflict | Prohibited permission combination is not granted |
| Future-dated effective event | Prepared ahead of time but enforced at policy timing |
| HR cancels or postpones transfer date | Schedule updated; stale change is not applied at wrong time |
| Handover permission approved for two days | Time-bound overlap granted and auto-revoked on time |
| One person holds two assignments | Only permissions with no remaining valid source are revoked |
| Direct application-assigned permission | Detected and revoked if no longer justified |
| Old token or session carrying Sales permissions | Handled via supported mechanisms and checked for residual risk |
| SCIM reports success but app role remains | Not marked VERIFIED; drift recorded |
| Duplicate Mover event arrives | Does not create duplicate grants, accounts, or tasks |
| Older-version event arrives later | Does not overwrite newer state with old data |
| Contractor sponsor changes | Permissions/owner updated and access bounded by contract |
| Service account owner switches teams | Requires handover and credential/workload permission review |
| Legacy system lacks permission telemetry | Explicitly recorded as unverified, escalated rather than claiming success |
| Emergency Mover out of sensitive role | Prioritized revocation per SLA and verification of all access paths |

## 17. Key Principles to Remember

**Mover is the process of adjusting permissions as an identity and job change**, enabling a person to keep working without carrying along privileges that are no longer needed. To manage Mover effectively:

1. **Receive events from authoritative sources**, bound to stable identities and assignments.
2. **Distinguish recorded date, effective date, and completion date** to grant/revoke at the right time.
3. **Recalculate the desired permission set**, compare with effective access, and handle both grants and revocations.
4. **Apply RBAC/ABAC appropriately**, inspecting direct permissions, inherited roles, attributes, and data scope.
5. **Enforce approvals and SoD** before granting new permissions, especially privileged ones.
6. **Limit overlapping permissions**, with an owner, justification, and auto-revocation deadline if allowed.
7. **Coordinate IdP, SSO, SCIM, and target applications**, including sessions, tokens, credentials, and local accounts when needed.
8. **Do not overlook contractors and service accounts** when projects, sponsors, or owners change.
9. **Design fault-tolerant operations** with idempotency, retries, late-event handling, and periodic reconciliation.
10. **Record per-permission evidence**, concluding success only after verifying actual permissions within the control scope.

An IAM system that handles Mover well significantly reduces **residual access** as personnel, departments, and projects continually evolve, while establishing a clear foundation for subsequent **Leaver** steps.
