# Verifying Mover Completion in the IAM Identity Lifecycle

In **Identity and Access Management (IAM)**, **Mover** is the process of updating identities, accounts, and access permissions when a person changes position, department, duties, or scope of responsibility while maintaining an ongoing relationship with the organization. **Verifying Mover completion** is the step of proving that changes were accurately executed across relevant systems: necessary new access was granted, inappropriate old access was revoked, related sessions or credentials were handled, and zero drift remains outside approved exceptions.

In the **Joiner–Mover–Leaver (JML)** model, Mover is often harder to confirm than Joiner because the identity already exists across many applications. Changing a department in HRIS or swapping groups in an **Identity Provider (IdP)** does not mean all applications updated permissions. In particular, **SSO** enables login yet does not automatically ensure local permissions, tokens, old sessions, or privileged accounts were addressed. Therefore, concluding Mover must rely on **evidence at target systems**, rather than solely on a "successful" workflow status.

## 1. When Is a Mover Considered Complete?

A Mover should be closed only when policy-defined conditions are met:

1. **Business source confirmed:** the change event carries accurate identity, effective date, new position/scope, and approver or authoritative source.
2. **Target access determined:** the new permission set is known based on duties and **RBAC/ABAC** policies; never just "cloning a peer's permissions."
3. **Revocable access handled:** groups, entitlements, privileged accounts, and exception rights from the old role that are no longer needed have ceased to be effective.
4. **Retained or newly granted access works:** the user can execute valid tasks in the new scope without excessive privileges.
5. **Target systems reconciled:** relevant applications reflect the desired state, including applications lacking automated provisioning.
6. **Sessions, tokens, and credentials evaluated:** access paths remaining valid under the old role are blocked, revoked, or governed by approved compensating controls.
7. **Evidence and exceptions recorded:** requests, outcomes, remaining errors, accountable owners, and remediation deadlines are traceable.

**Workflow completion** and **actual permission revocation completion** are two distinct concepts. If SCIM returns success while the application retains a local role, status must continue being tracked rather than closing Mover as successful.

## 2. Verification Scope

| Verification Layer | Desired State | Suggested Evidence |
| --- | --- | --- |
| HRIS / authoritative source | Accurate new title, department, manager, effective date | Personnel event and record version |
| IAM / IGA | Target permissions and revocable permissions computed per policy | Before/after entitlement comparison, approvals |
| IdP / directory | Groups, attributes, and account state reflect new role | Readback from IdP or directory |
| Target applications | New access works and old access loses effect | Query actual roles/ACLs, authorization checks |
| SCIM / connectors | Update/revocation operations processed by target systems | Transaction logs, sync status, and reconciliation |
| SSO, sessions, tokens | Old rights can no longer be exercised via unsuitable sessions or tokens | Authorized-scenario access tests, policy logs |
| Privileged accounts | Old admin rights, emergency rights, and secondary accounts handled | PAM inventory, expiration, and revocation evidence |
| Audit / tickets | Decisions and outcomes are traceable | Correlation ID, timestamps, approvers, reports |

Not every system supports reading permissions or revoking tokens instantaneously. When no readback API exists, use another approved verification method, such as querying administrative data, inspecting in-app policies, or obtaining independent confirmation from the system owner. Clearly document the reliability and limitations of each piece of evidence.

## 3. Mover Completion Verification Flow

```mermaid
flowchart TD
    A[Receive Mover event with effective date] --> B[Confirm identity and change scope]
    B --> C[Compute target access and revocable access]
    C --> D[Provision / deprovision systems]
    D --> E[Read back accounts, groups, roles, entitlements]
    E --> F{Matches desired state?}
    F -->|No| G[Classify drift and remediate]
    G --> D
    F -->|Yes| H[Check runtime permissions and old sessions]
    H --> I{Residual access exists?}
    I -->|Yes| J[Revoke or govern exception]
    J --> H
    I -->|No| K[Record evidence, close Mover]
```

### Step 1 — Match the Event to the Source Identity

Confirm the change request belongs to the right individual, from an authoritative source, and on the right effective date. Use a stable identity identifier such as `personId`; do not rely solely on name or email. If one person holds multiple accounts, the checklist must cover every account linked to that identity.

For instance, an employee changing email when switching departments does not necessarily mean creating a new identity. If the old account stops linking to the root identity, the workflow may overlook lingering residual permissions.

### Step 2 — Build the Target Access State

IAM compares current permissions against post-Mover needed permissions. **RBAC** describes permissions by role; **ABAC** restricts permissions by attributes such as department, project, territory, data sensitivity, and work status.

Permission sets can be represented as:

```text
current = permissions currently held at target systems
target  = permissions permitted under new role and approved exceptions

to_grant  = target - current
to_revoke = current - target
to_keep   = current ∩ target
```

The comparison above is only a **logical model**. In practice, separate direct permissions, group-inherited permissions, ABAC conditions, temporary rights, and app-managed permissions. Some old permissions may remain during a valid handover window; these must carry clear deadlines, owners, and approvals.

### Step 3 — Execute Updates and Record Outcomes

IAM can update groups in the IdP, use **SCIM** or connectors to sync to apps, and call custom APIs to alter entitlements. Each action needs a transaction ID, status, timestamp, applied policy, and safe retry mechanism.

Never assume a successfully dispatched event means the target system applied it completely. Some apps maintain caches, internal groups, or independent authorization layers; therefore outcomes must be reconciled separately.

### Step 4 — Read Back State and Test Permissions

Verify **actual** lists of groups, roles, ACLs, project rights, and privileged accounts. Then validate both ways:

- **Positive test:** valid actions for the new position succeed.
- **Negative test:** actions belonging to old access or outside the new scope are denied.

Testing must use test accounts or controlled verification procedures, avoiding unnecessary access to real production data. For sensitive systems, use evidence from policy engines or supervised authorization check outputs.

### Step 5 — Check Old Sessions and Tokens

An employee may log in via SSO prior to the transfer date and hold an application session or access token with stale claims. Updating IdP groups may not invalidate that session immediately.

Depending on architecture, measures can include revoking sessions/refresh tokens, using short-lived tokens, updating policies checked per request, or requiring re-authentication. Some self-contained tokens may still be accepted until expiration if the app lacks instant revocation. **Completion evaluation must rely on actual access behavior and documented limitations.**

### Step 6 — Close the Request and Store Evidence

Close successfully only when verification criteria pass or when approved exceptions align with closure policy. Evidence should include source event version, identity, target permissions, target systems, effective timestamps, reconciliation checks, access tests, and exception states.

If a system has not yet revoked access, Mover should normally stay **incomplete** or **complete with approved exceptions**, depending on risk governance; never report all access was revoked without evidence.

## 4. Real-World Example: Transferring from Finance to Data Analytics

Suppose Ha is an accountant transferring to Data Analytics. Before Mover, Ha holds `invoice-preparer` in the accounting system and access to summary reports.

| Item | Before Mover | Target State | Verification |
| --- | --- | --- | --- |
| Department | Finance | Data Analytics | Read back from HRIS and IdP |
| Accounting role | `invoice-preparer` | Revoke | Verify roles in accounting app |
| Analytics role | None | `analytics-reader` | Verify newly granted role |
| Data | Accounting vouchers in old scope | Approved analytics report set | Verify ABAC/data-level permissions |
| Accounting app session | May still exist | Old access unusable | Check sessions and access decisions |
| Special access | Period-end support rights if any | Expired or handover-approved window | Check exceptions and deadlines |

A common failure mode: the IdP dropped the `finance` group, yet the accounting app still stores `invoice-preparer` independently. If Ha accesses the system using an old session, old privileges may still work. **Mover has not achieved its revocation goal** even though the group-change workflow is marked complete.

Another scenario: accounting access was fully revoked, yet new report-reading rights remain ungranted. Security-wise no surplus access exists, yet **Mover remains incomplete regarding operational readiness**. Both missing access and excess access must be checked.

## 5. Acceptance Criteria and Minimum Evidence

An operational acceptance table may include:

| Code | Criterion | Expected Outcome |
| --- | --- | --- |
| M1 | Accurate identity and effective date verified | Personnel ID and source event match |
| M2 | Complete target account inventory | No linked in-scope apps/accounts missed |
| M3 | Inappropriate old access revoked | No valid entitlements remain at target |
| M4 | New access provisioned accurately | Approved actions work within new scope |
| M5 | RBAC/ABAC and SoD compliant | No conflicting rights or out-of-scope access |
| M6 | Sessions, tokens, and privileges evaluated | Residual access risk handled per policy |
| M7 | Target systems reconciled | Confirmation evidence exists, not just request success |
| M8 | Complete exceptions and audit | Clear owners, deadlines, and approval decisions |

**Criteria must match real systems.** For example, you cannot claim "token revocation succeeded" if a product lacks token revocation; instead measure remaining lifetime, compensating controls, and in-app access outcomes.

## 6. Handling Drift and Exceptions

In practice, reconciliation can uncover:

- **Missing grant:** new access not yet granted; employee cannot perform work.
- **Residual access:** old access persists in the application; a priority risk to control.
- **Orphaned account:** old account no longer properly linked to an identity or owner.
- **Stale claim/session:** session or token still holds old role attributes.
- **Conflicting role:** new role combined with old access creates a **Segregation of Duties (SoD)** conflict.
- **Unmanaged exception:** temporary permission lacking an expiration or approver.

Each discrepancy needs affected system, priority, assignee, detection time, evidence, and remediation status. For privileged rights or sensitive data, immediate risk-reduction measures—such as locking app access or blocking resource access until reconciliation finishes—may be necessary.

Never solve a sync failure by granting broader permissions to the user. Fix root causes at mapping sources, connectors, caches, target applications, or policies.

## 7. Roles of IdP, SSO, SCIM, RBAC/ABAC, and Audit

| Component | Contribution to Mover Verification | Limitations to Remember |
| --- | --- | --- |
| HRIS / authoritative source | Confirms role change and effective date | HR state does not immediately reflect app permissions |
| **IdP** | Updates attributes and login groups | IdP groups do not cover all local entitlements |
| **SSO** | Provides federated authentication across apps | A valid SSO session does not mean permissions remain suitable |
| **SCIM/connectors** | Syncs accounts/groups and status | Transaction success does not replace actual-access readback |
| **RBAC/ABAC** | Computes and enforces access by role, attribute, context | Requires fresh data and trusted enforcement points |
| **IGA / audit** | Manages approvals, reviews, evidence, and exceptions | Never assert access is blocked without verification |

For **service accounts/workload identities**, changes in owner, duties, or environment are also a Mover-like lifecycle transition. Inspect API permissions, scopes, secrets/certificates, workload bindings, and new owners; service rights must not be forgotten simply because no direct employee rotation event occurred.

## 8. Measuring Mover Verification Effectiveness

Useful operational metrics include:

1. **Actual completion time:** from Mover effective time until all revocable target permissions are confirmed inactive.
2. **Reconciliation success rate:** percentage of target systems whose state matches target access.
3. **Residual permission count:** old entitlements remaining active past policy deadlines.
4. **Missing permission count:** new rights not yet operational, impacting work productivity.
5. **Overdue exception count:** handover or temporary permissions exceeding approved times.
6. **Complete-evidence Mover rate:** covering application state, sessions, access checks, and audit.

Metrics should be segmented by application, permission group, and risk level. Workflow completion time alone cannot replace the metric of when actual access ceased to be effective.

## 9. Self-Check Questions

**Scenario A:** HR updated the department and the IdP updated groups, yet a legacy app still holds a finance role. Can Mover close? **No.** Verify and revoke access in the target app or handle as a policy-aligned exception.

**Scenario B:** Old access was revoked, yet the employee lacks permissions for the new job. Is Mover complete? **Not yet.** Verify the full target permission set, not just revocations.

**Scenario C:** An old token remains valid for 20 minutes and the app lacks direct revocation. Can we claim old access stopped immediately? **No.** Document token limits, evaluate current permission enforcement, compensating controls, and expiration time.

**Scenario D:** An old admin permission is retained for two days for handover, with an approver and clear deadline. Is this drift? **It can be a valid exception if policy permits**, yet requires tracking and verifying timely revocation.

**Scenario E:** The connector reports update success, yet the app cannot return its role list. What should be done? **Use another approved verification method**, record evidence limitations, and avoid assuming permissions changed properly.

## Key Takeaways

**Verifying Mover completion** proves post-change access states match new policy: **granting necessary permissions, revoking inappropriate permissions, checking sessions/tokens, and reconciling each target application**. HR events, IdP groups, or SCIM success messages are vital inputs, yet insufficient alone to close the workflow. In IAM, coordinating **RBAC/ABAC, IdP, SSO, SCIM, service account governance, and auditing** detects residual access, curbs privilege accumulation, and preserves business continuity across **Joiner–Mover–Leaver**.
