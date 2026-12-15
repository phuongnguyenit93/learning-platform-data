# Manual Drift Remediation in Account Reconciliation

**Manual drift remediation** (*manual reconciliation remediation*) is the process where an authorized operator investigates and resolves discrepancies between **desired account and access state** (*desired state*) and **actual state** (*observed state*) at target systems when automated workflows cannot handle them safely or completely.

In **Identity and Access Management (IAM)**, comparing accounts and permissions is essential for verifying the **Joiner–Mover–Leaver (JML)** lifecycle. A new hire might lack a role after provisioning; a transferee might retain access from a previous position; a departed employee might still hold an active account or session in a legacy app. These discrepancies must not be ignored merely because the **IdP**, **SCIM**, or sync tools report success.

Manual remediation is **not** ad-hoc privilege granting or a permanent substitute for automation. It is a controlled exception process: verify justification, approve actions, protect systems, execute within scope, read back results, and store evidence.

## 1. When Is Manual Drift Remediation Needed?

Some systems can be reconciled yet provide no API to edit permissions, or a connector supports updating accounts without revoking internal roles. In other situations, automation must pause to avoid corrupting data or breaking services.

| Scenario | Observed discrepancy | Why manual handling is needed |
| --- | --- | --- |
| Legacy app lacks full SCIM/API | Account remains active after Leaver | Only the admin UI allows disabling |
| Role assigned directly in app | Mover lost IdP group yet keeps `billing-admin` | Connector does not manage local entitlements |
| Uncertain identity link | Two target accounts may belong to one person | Auto-merging or deleting risks affecting the wrong subject |
| Connector returns error or timeout | Unknown whether permission was added/removed | Blind retries risk side effects or duplicate grants |
| Service account lacks an owner | Service account holds admin rights | Immediate deletion risks breaking workloads |
| Expired temporary access | Entitlement remains active | Must verify approvals, dependencies, and revocation steps |
| SoD-conflicting permissions | User can both initiate and approve transactions | Must confirm justification and prioritize security |

Not every discrepancy calls for immediate edits on the account. **Source data errors, mapping bugs, and validly approved special access** must be triaged first; editing the wrong thing at the target may be overwritten by the next sync or leave inconsistent states.

## 2. Confirming the Right Desired State Before Fixing

Account reconciliation cross-checks multiple data sources with distinct responsibilities:

- **HRIS/HCM or contract system:** does the subject still hold a valid relationship, which department, which effective date?
- **IAM/IGA:** baseline access sets, exception requests/approvals, currently authorized roles and entitlements.
- **IdP/directory:** sign-in status, identity attributes, groups, and linked accounts.
- **Target application:** account status, ACLs, local roles, resource permissions.
- **Workload catalog:** which owner owns the service account, which environment it runs in, whether credentials are still needed?

For example, an employee transferred from Finance to Analytics. HR confirms the relationship stays `active` while the new department is Analytics; IAM computes that `invoice-approver` must be revoked and `analytics-reader` granted. The finance app still holds `invoice-approver`: this is an **excess entitlement** requiring remediation.

Conversely, if the employee is approved to keep handover access for two days, that access may be a valid exception belonging to desired state. Never delete it arbitrarily before reviewing the decision and expiration.

## 3. Classifying and Prioritizing Discrepancies

| Discrepancy type | How to recognize | Priority handling direction |
| --- | --- | --- |
| **Unexpected account** | Target account lacks basis within allowed scope | Verify identity/owner; lock per policy if high risk |
| **Orphan account** | Cannot identify a valid subject or owner | Investigate dependencies and permissions; do not blind-delete |
| **Missing account / grant** | Eligible person lacks required account/access | Verify policy then provision exact scope |
| **Excess entitlement** | Target access exceeds desired access | Prioritize revocation, especially privileged access |
| **Attribute mismatch** | Department, tenant, expiry, or groups differ | Identify which field is the source of truth |
| **Account status mismatch** | Leaver needs locking yet account remains active | Handle per urgency of Leaver policy |
| **Session/credential residual** | Account locked yet sessions or API keys still work | Revoke credentials/sessions and verify at enforcement points |
| **Ambiguous mapping** | Unsure which person owns the account | Halt potentially harmful edits, route to identity reconciliation |

Assess priority by **resource sensitivity, existing privileges, lifecycle state, exploitability, and blast radius of a wrong edit**. A departed employee's admin account generally needs faster security action than a slowly updated display name field.

## 4. Controlled Manual Remediation Workflow

```mermaid
flowchart TD
    A[Detect desired / observed mismatch] --> B[Create ticket and store initial evidence]
    B --> C[Verify identity, source of truth, target access]
    C --> D{Safe to fix with sufficient authority?}
    D -->|Not yet| E[Escalate, investigate further, or apply compensating controls]
    E --> C
    D -->|Yes| F[Approve operation per risk]
    F --> G[Capture snapshot and recovery plan]
    G --> H[Execute minimal edit at target system]
    H --> I[Readback and test permissions]
    I --> J{Matches desired state?}
    J -->|Not yet| K[Investigate, adjust fix, or controlled rollback]
    K --> I
    J -->|Yes| L[Close ticket, save audit, fix root cause]
```

### Step 1 — Document the Discrepancy Accurately

Tickets must include **correlation ID**, target system, stable account ID, related identity/owner, desired state, observed state, timestamps, and detection source. Attach redacted configuration captures or query outputs. Avoid vague descriptions like "wrong permissions."

Example:

```json
{
  "ticketId": "IAM-REC-2407",
  "identityId": "EMP-2091",
  "targetSystem": "finance-erp",
  "targetAccountId": "erp-user-781",
  "discrepancyType": "EXCESS_ENTITLEMENT",
  "entitlement": "invoice-approver",
  "desired": false,
  "observed": true,
  "observedAt": "2026-11-23T03:15:00Z",
  "sourceEvent": "MOVER-183",
  "status": "PENDING_REVIEW"
}
```

This is an illustrative schema, not a mandatory format. If observation data is incomplete or lagged, explicitly state the confidence level before acting.

### Step 2 — Verify Justification and Identity

Cross-reference the source identifier against the target account via governed linking tables, `externalId`, or other technical keys. **Never infer whose account it is solely from email**, as emails can change or be reused. For federation, subjects must be evaluated within their issuer context; never arbitrarily merge accounts across sources.

Verify JML event effective dates and approved exceptions. Movers may have valid handover periods for old rights; Leavers must rely on authoritative termination times. If justification is insufficient, place the ticket in investigation and apply suitable risk-mitigation measures rather than granting extra permissions.

### Step 3 — Approvals and Separation of Duties

**Adding** and **removing** access may follow different approval policies. Granting sensitive access requires manager, application owner, or data owner sign-off based on risk. Revoking out-of-policy access—especially post-Leaver—usually needs timely execution under pre-defined authority; do not wait for standard access-grant approval chains that prolong residual access.

For privileged access, enforce **Segregation of Duties (SoD)**: the operator executing the change should not simultaneously self-approve and self-verify completion when policy requires independent review. Admin privileges used for manual remediation should themselves be temporary, scoped, and properly monitored.

### Step 4 — Prepare Change Scope and Recovery Plan

Before editing, save the **observed state** and clearly pinpoint what needs changing. Check whether access is group-inherited or directly assigned; removing a shared group by mistake can impact many people. Identify rollback feasibility if the edit removes needed rights, yet **never use rollback to restore invalid access after Leaver**.

For systems with scheduled syncs, determine whether the next run will overwrite manual fixes. If IAM mappings are wrong, fix or open a ticket to repair the **policy/connector source**; otherwise, the discrepancy may reappear.

### Step 5 — Execute Minimal Changes

Operators act through admin UIs, official APIs, or approved runbooks. Edit only the confirmed account, role, or scope; avoid granting broad admin rights merely for convenience when tweaking a single minor role.

For example, on an account holding `invoice-approver` post-Mover, the admin removes the **direct role in ERP** if that is the drift source; do not lock the entire account when the user still needs shared rights and other systems.

For active Leaver accounts, block access per policy and handle related sessions/tokens. For service accounts with departed owners, verify workloads and transfer ownership before rotating secrets or removing rights, avoiding unnecessary service outages.

### Step 6 — Readback and Verify Both Allowed and Denied Access

After the edit, **read back directly from the target system** rather than trusting a "Saved successfully" banner. Verify the new account status, actual groups/roles/ACLs, and effective timestamp.

Include two verification checks:

- **Negative verification:** actions violating the new permissions must be denied, e.g., a transferred employee can no longer approve invoices.
- **Positive verification:** still-authorized work functions continue operating, preventing fixes that break unrelated access.

Testing should use test accounts, control policies, or approved evidence—never attempt unauthorized access to real data. If access tokens or sessions still cache old rights, determine the residual window and suitable revocation mechanisms.

### Step 7 — Close Ticket and Address Root Cause

Log the operator, approver, timestamps, modified target, before/after state, readback results, access checks, and exceptions. If full verification is impossible, never mark "fixed": document limitations, owner, resolution deadline, and compensating controls.

Manual remediation is sustainable only when root causes are fixed too: wrong mappings, missing Mover/Leaver events, connectors losing update permissions, incomplete API pagination, or apps holding local roles untracked by IGA.

## 5. Connecting to IdP, SSO, SCIM, and RBAC/ABAC

| Component | Role in discrepancy handling | Limitations to remember |
| --- | --- | --- |
| HRIS/relationship source | Confirms effective events and attributes | Does not directly prove target permissions |
| **IdP** | Manages login identity, groups, and attributes | Does not cover all local application roles |
| **SSO** | Enables federated sign-in | App sessions may persist after IdP groups change |
| **SCIM/connector** | Syncs users/groups and some attributes | Not all entitlements have standard APIs or schemas |
| **RBAC** | Models business roles and permission sets | Does not automatically bound all data within a role |
| **ABAC** | Scopes access by subject, resource, environment attributes | Requires fresh attributes enforced at the app |
| **IGA/audit** | Manages exceptions, approvals, audits, reconciliation | Cannot replace checking actual access |

Illustrative target policy pseudocode:

```text
ALLOW approve_invoice IF
    subject.lifecycle_status == "active"
    AND "invoice-approver" IN subject.roles
    AND resource.legal_entity IN subject.authorized_entities
    AND subject.sod_conflict == false
ELSE DENY
```

This is not standard syntax of any specific IAM system. Once `invoice-approver` is revoked, the application must block the corresponding action even if the user remains logged in via SSO or retains old session cookies.

## 6. Three Remediation Scenarios Across Joiner–Mover–Leaver

### Joiner: Missing Permissions After Account Creation

Employee Lan has a CRM account yet lacks the `ticket-reader` role. IAM confirms HR authorized the start date, the role is in the baseline set, and the connector threw an error assigning the group. After policy-compliant approval, the operator grants the exact role in CRM, reads back entitlements, and verifies Lan can read only assigned team tickets. The connector must also be fixed so future Joiners do not repeat the failure.

### Mover: Old Permissions Still Persist

Employee Ha transferred from Finance to Analytics. HR and IdP updated, yet ERP retained locally assigned `invoice-approver`. The ticket confirms the Mover event took effect with no handover exception. The admin removes the role, verifies invoice approval requests are denied, and confirms new analytics access works. This resolves **residual access** without locking the entire identity.

### Leaver: Old Account and Sessions Still Unblocked

A contractor's contract ended; the IdP disabled the account, yet a legacy app still accepts previously created sessions. The operator verifies owner and account, applies the lock or session-revocation mechanisms supported by the app, reads back status, and checks old actions are denied. If the app cannot revoke access tokens before expiry, document remaining validity duration, API/gateway blocking controls where feasible, and re-verification timing. **Never mark Leaver complete solely based on disabling the IdP.**

## 7. Special Case: Service Accounts and Workloads

A technical account may be a shared asset for a running service. Lacking a `personId` in HR does not make it unauthorized. Cross-reference with the workload catalog, deployment environment, and current owner.

If the creator of a service account departs, typical steps include transferring ownership, revoking the departed user's access to secrets, rotating potentially exposed credentials, and tightening workload API scopes if overly broad. Deprovision the entire service identity only when confirmed unused or replaced.

**Never handle secrets by pasting them into tickets or logs.** Credential changes must go through a secret manager, vault, or equivalent tool with proper access control and audit trails.

## 8. Risk Controls and Effectiveness Metrics

| Risk during manual remediation | Mitigation |
| --- | --- |
| Editing wrong similarly named account | Link via stable IDs, verify owner |
| Granting new unjustified access | Approvals, RBAC/ABAC, SoD checks |
| Removing essential access by mistake | Snapshots, dependency checks, positive verification |
| Deleting needed service account | Investigate workload and owner first |
| Manual fix overwritten by sync | Fix root cause in policy/connector |
| Leaving sessions/tokens unaddressed | Verify access capability at enforcement points |
| Lack of evidence | Tickets, audits, readback, independent verification |
| Excess access lingering during queues | Risk prioritization, SLAs, compensating controls |

Metrics to track include:

- **Manual remediation rate:** proportion of discrepancies needing manual fixes out of total discrepancies.
- **Mean time to remediate:** time from detection until actual access reaches target state.
- **Repeat discrepancy rate:** rate at which errors reappear after the next sync.
- **High-risk aging:** count of overdue sensitive-access discrepancies.
- **Readback verification coverage:** proportion of fixes backed by target readback evidence.
- **Approval/audit completeness:** proportion of actions with full justification, operator, required approvals, and history.

When computing metrics, segment by system and risk level. An active admin role post-Leaver is far riskier than an outdated display name.

## 9. Self-Check Questions

**Scenario A:** CRM lacks a Joiner's role, and the admin knows they need to work immediately. Should the admin grant `admin` to skip waiting? **No.** Verify justification, grant minimal required entitlements, and store proper approvals.

**Scenario B:** ERP retains a finance role after Mover, yet the account ID shares an email with someone else in HR. Can it be removed immediately? **Verify identity linking first**, unless risk-response policy permits controlled safety restrictions.

**Scenario C:** An operator removed the permission in the UI and saw a success message. Can the ticket be closed? **Not enough.** Read back entitlements and verify corresponding access behavior.

**Scenario D:** A role fix in the app succeeded, yet the overnight sync re-added the old permission. Where is the bug? **Likely in desired state, mapping, or connector**; fix the root cause instead of repeating manual edits.

**Scenario E:** An account lacks an HR owner yet runs backup jobs. Should it be deleted right away? **No.** Verify the workload identity, dependencies, and proper owner.

## Takeaways

**Manual drift remediation** in **Account reconciliation** means addressing mismatches between desired and actual permissions at target applications under controlled governance. A safe workflow must **verify identity and sources of truth, classify risk, approve per authority, execute minimal edits, read back, test access, and record audits**. Connecting **Joiner–Mover–Leaver** events with **IdP/SSO, SCIM, RBAC/ABAC**, and service identity management fixes discrepancies accurately, eliminates root causes, and curbs residual access.
