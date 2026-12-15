# Detecting Entitlement Drift in IAM Account Reconciliation

**Entitlement drift detection** is the process of identifying discrepancies between the **access permissions an identity is allowed to have under current policies** and the **permissions assigned or actually effective at target systems**. This is a core task of **account reconciliation**: reconciling accounts, groups, roles, and permissions across multiple systems to pinpoint where actual state no longer aligns with desired state.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, this lesson belongs to the **Account reconciliation** chapter and situates entitlement drift detection within the **Joiner–Mover–Leaver (JML)** lifecycle. HR data, IdP identities, SSO sessions, SCIM/API provisioning, RBAC/ABAC, direct grants, and service accounts can all contribute to legitimate access or residual access. The goal of reconciliation is **evidence-backed detection, accurate root-cause classification, and routing discrepancies to appropriate handling**, not merely counting differing permissions.

After this lesson, you can distinguish desired entitlement state from observed and effective access; identify excess, missing, out-of-scope, or ownerless discrepancies; design comparisons accounting for multiple grant sources, timing, and asynchronous syncing; and build alerting, re-reconciliation, and auditing workflows.

## 1. Why Can Entitlements Drift?

Consider an employee transferring from customer support to auditing. HRIS updated the new department and IAM granted a read-only role in the reporting system, yet customer-record editing rights in CRM persist because an administrator granted them directly earlier. If you only check that **the new role was granted**, the Mover process looks complete. Comparing **all authorized permissions** against **actual permissions in CRM** exposes the discrepancy.

Permissions can drift for several reasons:

- **Lifecycle changes:** Joiner under-provisioned, Mover retaining old access, Leaver incompletely revoked.
- **Out-of-band grants outside IAM:** administrators adding users to groups or assigning roles directly in apps.
- **Integration errors:** SCIM/API failures, rate limits, incomplete pagination, faulty retries, disconnected connectors.
- **Latency and caching:** IdP updated yet app has not applied it, stale group caches, unexpired sessions or tokens.
- **Outdated role mappings:** permissions inside a role changed without updating the business-role-to-app-permission map.
- **Identity mismatches:** changed or reused emails causing an account to be reconciled against the wrong person.
- **Non-expiring exceptions:** project rights or temporary privileges granted without a revocation mechanism.
- **Unmanaged machine identities:** service accounts or API keys retaining access after the app is retired or the owner leaves.

**Not every difference is a security violation.** A valid permission not yet provisioned is a **missing grant** affecting productivity; a lingering unjustified permission is an **excess grant** creating risk; a difference while a connector syncs may be a time-bound transitional state. Systems must differentiate these before acting.

## 2. Three State Layers: Desired, Observed, and Effective

Entitlement reconciliation must answer three distinct questions:

| Layer | Definition | Data sources | Example |
| --- | --- | --- | --- |
| **Desired state** — expected access | Set of accounts and entitlements the subject is *allowed* to hold at inspection time | HRIS, identity state, role catalog, RBAC/ABAC, approvals, unexpired exceptions | User is only allowed `crm.customer.read` |
| **Observed state** — assigned/recorded access | Accounts, groups, roles, or ACLs reported by target systems as existing | Read APIs from IdP, SCIM, SaaS apps, directories, PAM, internal systems | CRM still records `crm.customer.update` |
| **Effective access** — enforceable access | Actions the subject can actually perform after inherited rights, policies, sessions, tokens, scope, and denies | Authorization engines, API checks, group expansion, session signals, resource configs | API still allows editing customers via old session or direct grant |

The gap between **observed** and **effective** is especially critical:

- Group removed from IdP while app session still uses old claims: observed at IdP is right, effective at the app may still be wrong.
- Role remains in app database while an ABAC policy denies all actions: observed still shows the assigned grant, though effective access is blocked. That leftover role still needs cleanup to prevent unintended reactivation later.
- A user has both an `allow` permission and a `deny` rule: actual capability cannot be found simply by unioning role names; each platform's precedence rules must be evaluated.

**Assignment reconciliation** and **effective-access verification** are complementary controls. When a target system cannot query full effective access, explicitly document the evidence limitation and use suitable verification methods rather than claiming all access is proven blocked.

### Comparison Units Must Be Scoped

`read` in CRM does not mean `read` in the reporting warehouse; `order.update` at branch A differs from `order.update` at branch B. A normalized entitlement record should capture enough to describe:

```text
(identityId, targetSystem, targetAccountId,
 resourceType, resourceScope, action, grantSource,
 validFrom, validUntil, policyVersion)
```

Not every system returns all these fields; this is an **illustrative comparison model**. At minimum, you need **who**, **at which target**, **can do what**, **on which scope**, and **from which grant source**. If critical information is missing, mark **unknown/insufficient data** rather than defaulting to "no permission."

## 3. Discrepancy Types to Detect

| Discrepancy type | Observed condition | Primary concern | Example |
| --- | --- | --- | --- |
| **Excess grant** | Present in observed yet absent from desired with no valid exception | Security, least privilege | Employee retains admin role from a previous project |
| **Missing grant** | Present in desired yet not yet appearing in observed | Joiner experience, business continuity | Employee cannot open a required day-one app |
| **Scope mismatch** | Same action yet scope too broad or too narrow | Data exposure or disruption | Allowed to read all regions instead of only assigned region |
| **SoD conflict** | Combination of permissions prohibited concurrently | Fraud, unchecked actions | One person can both create and approve the same sensitive transaction |
| **Orphan account** | Account exists yet cannot link to a valid identity or owner | Hard to revoke, unclear accountability | Old SaaS account lacking corresponding `identityId` |
| **Expired unrevoked access** | `validUntil` passed yet target permission remains active | Temporary access becomes permanent | JIT admin keeps role after shift ends |
| **Account status mismatch** | Desired is disabled/deprovisioned yet target reports active | Residual access after Leaver | VPN account not locked yet |
| **Active session/token** | Account or role revoked yet access path still works | Access blocking lag | SaaS retains old session after IdP lock |
| **Unknown data** | Unable to read full source or target | Risk of wrong conclusions | API returned truncated pages due to pagination |

Types can overlap: an orphan account may hold both excess access and long-lived credentials. Accurate classification determines **who handles it**, **priority**, and **what evidence closes the issue**.

## 4. Generating Desired State from Authoritative Sources

You cannot detect entitlement drift without first establishing **which permissions are allowed to exist**. Expected access must be computed at a specific point in time from layered conditions:

1. **Identity state:** is the user active, start/end dates, and relationship type (employee, contractor, partner) from authoritative sources.
2. **Business roles:** department, job function, projects, and active role assignments.
3. **Role → entitlement mapping:** groups, roles, licenses, or permissions in each app per approved catalog version.
4. **RBAC/ABAC bounds:** allowed branches, organizations, resources, actions, data classifications, and contexts.
5. **Approvals and exceptions:** approved additional access, bounded emergency access, and end dates.
6. **SoD conflicts and denies:** combinations or conditions forcing denial even if normal roles request them.

For example, an employee with role `finance-analyst` may receive a FinanceApp account with `report.read`; `allowedCostCenters` restricts data scope. If that role expires due to Mover, desired state must drop the old right. If an approved report-reading exception remains valid until tomorrow, it belongs in desired state **for its approved scope and duration**, not as excess access.

### Permissions Requested by Multiple Roles

Suppose `role-A` grants `{P1, P2}` and `role-B` grants `{P2, P3}`. While both roles are valid, expected permissions are `{P1, P2, P3}`. If `role-A` ends while `role-B` stays active, desired state becomes `{P2, P3}`; **only `P1` loses justification**. Removing all permissions of `role-A` without checking other roles can mistakenly revoke `P2`.

Systems should keep **grant provenance** to explain why each entitlement exists. When a discrepancy appears, trace which role, approval, or rule generated it and whether that rule remains valid.

**Note:** never simply sum all roles into allowed permissions if denies/SoD exist. Desired-state calculation must respect organizational precedence and policies.

## 5. Collecting Observed State at IdP and Target Applications

Observed sources may include account lists, active statuses, direct/nested group memberships, application roles, entitlements, ACLs, cloud IAM permissions, PAM/JIT rights, and resource policies. Each connector has unique capabilities and limits.

| System | What can be read? | Common blind spots |
| --- | --- | --- |
| **IdP / directory** | User state, groups, directory roles, provisioning results | Direct app permissions outside the IdP |
| **SCIM provider** | `User`, `active`, `Groups`, or supported attributes | SCIM does not guarantee listing all business rights or sessions |
| **SaaS / custom REST API** | Application roles, accounts, direct grants | Pagination, rate limits, incomplete read permissions, caching |
| **Databases / business ACLs** | Record/resource-level rights, data-tier authorization | Inheritance graphs, dynamic conditions, deny impacts |
| **Cloud / PAM / JIT** | Role assignments, privileges, elevation sessions | Temporary rights, open sessions, org/resource scopes |
| **Gateway / session service** | Issued sessions/tokens, platform revocation capability | Not every self-contained token can be inspected/revoked immediately |

**Do not arbitrarily infer permissions from group names.** A group named `crm-admin` might map differently inside the app than assumed, or policy may have changed. Rely on actual integration configuration and the entitlement catalog confirmed by the application owner.

### Identity Mapping Is a Prerequisite

Before comparing, correlate stable `identityId` to `idpUserId`, `externalId`, or target account IDs. Emails and usernames can change or be reused; never auto-merge two accounts just because names match. If a unique match fails, transition the result to `UNMATCHED_IDENTITY` for human verification prior to remediation.

### Know Whether Data Is Complete

A snapshot is **sufficient for comparison** only when the connector has fetched all required pages, filter scopes/states are known, no query permission errors occurred, and observation timestamps are clear. **Not seeing an account in truncated pagination does not prove deletion.** For systems with **eventual consistency**, attach snapshot timestamps and account for permitted lag.

## 6. End-to-End Entitlement Drift Detection Workflow

```mermaid
flowchart TD
    A[HRIS and identity status] --> D[Compute desired state]
    B[Role catalog, RBAC/ABAC, SoD] --> D
    C[Approvals and unexpired exceptions] --> D
    E[IdP, SCIM, SaaS, PAM, internal apps] --> F[Collect observed state]
    F --> G[Check completeness, freshness, and identity mapping]
    D --> H[Normalize entitlements and versions]
    G --> H
    H --> I[Compare by account, action, resource, and scope]
    I --> J{Discrepancy?}
    J -- No --> K[Record clean reconciliation with evidence]
    J -- Yes --> L[Classify excess/missing/wrong scope/unknown]
    L --> M[Assess risk, lag, and grant source]
    M --> N[Ticket/alert or approved remediation]
    N --> O[Read back target and verify outcome]
    O --> P[Audit, metrics, next review schedule]
```

**Step 1 — Set comparison baseline.** Choose timestamp `asOf` and policy version. For Movers, know whether old or new roles apply at this point. Do not compare today's HR data with last week's app snapshot and call every difference an error.

**Step 2 — Generate expected access.** Compute from roles, attributes, approvals, scopes, and expirations. Store provenance for every right, including permissions justified by multiple roles.

**Step 3 — Collect observed access.** Read accounts, entitlements, and groups from relevant targets. Record result versions, completeness status, collection timestamp, connector errors, and the connector's own read permissions.

**Step 4 — Normalize and bind to the right subject.** Translate source and target permission notations into a common comparison model, preserving `tenant`, resource, action, and scope. Do not merge two permissions solely because display names look alike.

**Step 5 — Compute and classify diffs.** Identify excess, missing, wrong-scope, expired access, mismatched account states, or insufficient-data cases. Distinguish assignment drift from effective access capability.

**Step 6 — Prioritize and handle.** Base on sensitivity, JML state, resources, duration, and exploitability. Active admin rights after Leaver demand faster action than a standard license not yet granted to a Joiner.

**Step 7 — Verify post-remediation.** Read back target state, check sessions/tokens where needed, retain evidence, and close the ticket once desired state is reached or a time-bounded approved exception exists.

## 7. An Implementable Comparison Model

Suppose IAM collects permissions at the `(target, resource, action, scope)` level. Permissions may come through roles, nested groups, or direct grants; each path carries a `grantSource`. Illustrative snapshot example:

```yaml
identityId: iam-user-1042
asOf: "2026-11-23T02:00:00Z"
identityStatus: ACTIVE
desired:
  - target: crm
    resource: customers
    action: read
    scope: branch-south
  - target: reports
    resource: audit-reports
    action: read
    scope: department-audit
observed:
  - target: crm
    resource: customers
    action: read
    scope: branch-south
    grantSource: group:crm-readers
  - target: crm
    resource: customers
    action: update
    scope: all-branches
    grantSource: direct:app-admin
  - target: reports
    resource: audit-reports
    action: read
    scope: department-audit
    grantSource: role:audit-viewer
```

In this example, the two read grants match; `crm/customers/update/all-branches` is **excess access** requiring investigation and revocation if unjustified. However, if the CRM account is `DISABLED` with zero effective access paths remaining, record both the lingering assigned grant **and** the currently blocked access state, avoiding falsely reporting that the user can definitely edit data.

### Reconciliation Pseudocode

```text
reconcile(identityId, target, asOf):
    identity = loadTrustedIdentity(identityId, asOf)
    desired = computeApprovedGrants(identity, roleCatalog, policies, asOf)
    observedResult = readAllTargetGrants(target, identityId)

    if observedResult.isIncomplete or observedResult.isStaleBeyondPolicy:
        recordFinding("UNKNOWN_SOURCE_STATE", target)
        scheduleRetryOrEscalation()
        return

    observed = normalizeWithScopeAndProvenance(observedResult.grants)
    expected = normalizeWithScopeAndProvenance(desired[target])

    extra = observed.assignments - expected.assignments
    missing = expected.assignments - observed.assignments
    wrongScope = detectScopeMismatch(expected, observed)
    conflicts = evaluateSoDAndDeny(identity, observed, policies)

    findings = classify(extra, missing, wrongScope, conflicts)
    findings = assessEffectiveAccessAndFreshness(findings, target, asOf)
    persistFindingsWithEvidence(findings)
    dispatchToApprovedRemediationWorkflow(findings)
```

This pseudocode is **not a complete library**. Real implementations must distinguish permissions by grant source (role, group, direct), handle inheritance, deny precedence, account states, caches, effective timestamps, and in-flight sync events. Set subtraction is valid only after both sides are **semantically normalized**; never subtract raw permission strings from disparate systems directly.

### What Happens When One Entitlement Has Multiple Grant Sources?

If `portal.read` comes from both role A and role B, removing role A does not make that permission excess while role B remains valid. Conversely, if role A expired yet the app still records a **direct grant** for the same permission, that direct grant must still be evaluated for justification even if effective access functionally stays the same. **Grant provenance** distinguishes validly multi-sourced permissions from orphaned or unapproved grant paths.

## 8. How Does In-Flight Sync Drift Differ from True Residual Access?

IAM systems commonly process asynchronously. HRIS updates at 09:00, IdP modifies groups at 09:01, SCIM connector finishes at 09:03, and the app may refresh its cache later. Reconciling right at 09:01 may show mismatches that are not permanent errors.

Designs should use **effective time** (`effectiveAt`), **event ID** (`eventId`), **source/policy version**, provisioning task status, **observation timestamp**, and **risk-based SLA** to classify:

| Scenario | Recommended classification | Action |
| --- | --- | --- |
| Joiner eligible at 09:00; task retrying yet role not granted | Missing access in progress; monitor SLA | Check connector, prioritize fix if blocking work |
| Mover's old access expired; connector reported success yet target retains role past allowed limit | Excess access needing remediation | Inspect direct grant paths, caches, retries/owner |
| Urgent Leaver valid; privileged account still active | High-risk discrepancy | Prioritize blocking at target, urgent alert, verify |
| Permission read API rate-limited, incomplete pagination | Insufficient data | Do not treat absent rights as revoked; fix query and re-read |
| New role granted yet ABAC limits actions to allowed scope | Possibly no effective drift; check mapping | Compare both assigned grants and enforcement conditions |

For low-risk access, an approved **sync grace window** can reduce false alerts. Never apply a long, fixed wait to **urgent Leavers or sensitive privileges** just to make alert dashboards look cleaner. Distinguish **waiting for data stability to diagnose root cause** from **delaying access blocking**.

### Preventing False Positives and False Negatives

**False positives (flagging non-issues):** target data missed a page, permission became valid via a new exception, or observed and desired were captured at different timestamps. **False negatives (missing real drift):** checking only IdP groups without reading direct grants; seeing a disabled account while ignoring old sessions; or flawed normalization making overly broad permissions look valid.

Key safeguards are **stable identifiers, complete grant sources, explicit timestamps and versions, inherited group expansion, resource-scope comparison, and verifying actual access paths where possible**.

## 9. Prioritizing and Safe Remediation

Detection does not mean auto-deleting every differing permission. Systems must evaluate grant provenance, operational impact, and modification authority.

| Finding | Relative priority | Appropriate handling workflow |
| --- | --- | --- |
| Leaver with active admin account or valid privileged session | Very high | Emergency block per policy, verify, investigate, log evidence |
| Mover retaining edit rights on sensitive data from old team | High | Inspect grant source, SoD, and revoke unjustified access |
| Ownerless service account holding broad API permissions | High depending on impact | Identify dependencies, owner, restrict/rotate/revoke by risk |
| Joiner missing baseline role in work tools | Operational priority | Fix mapping/provisioning, verify accurate grant |
| Account holding extra license with no sensitive data rights | Generally lower | Review and reclaim license per policy and cost |
| Incomplete snapshot, unable to reconcile account | Inconclusive | Fix connector, clarify identity mapping, re-run before deciding |

**Automated remediation** fits only cases with clear policies, authorized edit scopes, and verification/rollback or compensating mechanisms. Sensitive roles, data conflicts, or permissions from sources outside connector ownership require approvals or application owner involvement per rules.

**Never create new permissions just to make observed match a miscomputed desired state.** If the role catalog is flawed, blind synchronization can propagate excessive rights across many users. Govern role mapping changes, assess blast radius before bulk runs, and place guardrails on anomalous change spikes.

### Remediation Tasks Must Be Idempotent and Reconcilable

If a connector times out after issuing a revoke command, retrying must not restore revoked access or spawn duplicate accounts. Attach event IDs, identity IDs, target IDs, and policy versions; track per-target status. After fixing, **read back observed state** and, where supported, test effective access to verify.

If a bug impacts thousands of accounts (e.g., incomplete pagination), **halt bulk actions that risk erroneous lockouts** and investigate input data; never treat thousands of suddenly "excess" permissions as self-sufficient proof for instant revocation. For confirmed urgent block directives targeting specific accounts, maintain a separate path independent of failed batch runs.

## 10. Detecting Entitlement Drift Across Joiner, Mover, and Leaver

### Joiner — Detecting Initial Under- and Over-Provisioning

On day one, an employee needs baseline roles for email, operational apps, and scoped data. If access is missing because SCIM failed to sync groups, the user cannot work. Conversely, if a role map mistakenly grants admin rights, the account creates risk the moment it activates.

**Joiner reconciliation** must confirm the right identity, effective date, IdP account, application accounts, and entitlements matching approved roles. Never treat account creation alone as success; verify **the exact right permissions** were granted with zero excess.

### Mover — Detecting Privilege Creep

Employees transferring departments normally need **old rights removed and new rights added**. A common failure is adding the new department's groups while leaving behind old groups/roles, direct grants, or expired project exceptions. If the two roles form an SoD conflict, retaining old rights during transition is especially dangerous.

**Mover reconciliation** must use effective roles and attributes, separate permissions still valid via other roles from unjustified residual rights, and reconcile per system. For temporary handover access, record approval and `validUntil` instead of silently treating old access as permanently valid.

### Leaver — Finding Every Remaining Access Path

When employment ends, desired state for accounts/permissions tied to that relationship is typically disabled or zero entitlements. **Disabling the IdP does not prove every app lost access**: local accounts, SaaS sessions, self-contained access tokens, VPN, and direct grants may persist.

**Leaver reconciliation** must check target states and distinguish blocking new authentication from terminating sessions/tokens. If a system cannot revoke tokens immediately, document remaining lifetime, compensating controls, and residual risk. Exceptions for data retention or work handover never mean allowing departed users to continue signing in.

## 11. Service Accounts and Application Identities Also Drift

Not every subject has an HR record. **Service accounts, workload identities, service principals, and API keys** can keep accessing resources even after their original creator left the team or the app stopped running.

To reconcile machine identities, include extra attributes: **owner**, consuming app/job, environment, allowed resources/APIs, scopes/roles, credential expiry, rotation info, and planned decommission date. Cases to detect include:

- A test-environment workload holding permissions on production data.
- A service account lacking an owner, or whose owner departed without handover.
- Old API keys still active after migrating to a managed identity or new credentials.
- Stopped jobs whose service principal and high privileges still exist.
- A machine identity holding broader permissions than APIs/actions the current task actually requires.

Do not immediately delete every service account with an unclear owner if it may power critical systems. **Assess dependencies, restrict/revoke by risk, identify an accountable owner, and plan credential replacement.** Still, missing an owner is no excuse for accepting indefinite residual access.

## 12. Auditing, Metrics, and Testing

### Traceability of an Auditable Finding

Each entitlement drift finding should record: finding ID, identity and target account, permission type, resource scope, **desired** and **observed**, grant provenance, HR/policy version, effective time, snapshot time, source completeness status, risk level, assignee, and post-remediation verification result.

Minimal illustrative representation:

```yaml
findingId: drift-2026-00071
identityId: iam-user-1042
target: crm
accountId: crm-541
type: EXCESS_GRANT
grant:
  action: customer.update
  scope: all-branches
  source: direct:app-admin
desired: absent
observed: present
observedAt: "2026-11-23T02:05:00Z"
evidenceCompleteness: complete
severity: high
owner: crm-access-owner
resolutionState: OPEN
```

This is an illustrative schema. Do not log passwords, access tokens, refresh tokens, API keys, or unnecessary HR data in findings/audits. Access to audit records must be restricted; investigators need evidence of access decisions, not copies of system secrets.

### Operational Metrics

| Metric | How to use |
| --- | --- |
| Open **excess grants** by risk level | Track excess-access risk, especially admin rights and sensitive data |
| Overdue Joiner **missing grants** | Measure operational impact and provisioning failures |
| Percentage of accounts/entitlements reconciled | Evaluate coverage and connector quality; avoid illusions of "zero drift" from unscanned gaps |
| Percentage of complete, fresh snapshots | Catch pagination, sync, or status-read API errors |
| Detection and remediation latency | Measure from when wrong access took effect to detection, fix, and verification |
| **Recurrence** rate | Reveals unaddressed root causes like faulty role mappings or repeated manual grants |
| Leavers retaining access past cutoff | Measure residual-access risk and access-blocking capability |
| Audited false-positive / false-negative rates | Improve comparison rules and evidence quality |

Do not look solely at **finding counts**: expanding application coverage can increase detected issues even as real security improves. Report by **risk level, coverage, data quality, finding age, completion rate, and recurrence**.

### Key Test Cases

1. **Eligible Joiner:** desired and observed match; zero excess/missing findings.
2. **Joiner missing role:** logs `MISSING_GRANT`; after granting and readback, finding closes.
3. **Mover retaining old access:** detects `EXCESS_GRANT`, including direct app-level grants.
4. **One permission granted by two roles:** removing one role must not report missing or wrongly revoke access still valid via the other role.
5. **SoD conflict:** detects forbidden permission combinations even when each individual grant appears valid.
6. **Leaver with active session:** disabled account with effective access remains marked unverified/incompletely blocked.
7. **Truncated pagination snapshot:** returns `UNKNOWN` or data error; never concludes mass account disappearance.
8. **Old Mover event arriving after new Leaver:** must not recompute access from stale events and reopen the account.
9. **Unexpired exception access:** not flagged as excess; once expired, must become a finding if still present at target.
10. **Orphan service account:** detects missing owner, classifies risk, and tracks handling decision.

## 13. Combined Scenario: Three Types of Entitlement Drift in One Reconciliation Run

Suppose an organization reconciles CRM, reporting, and VPN accounts at 10:00. Three cases emerge:

| Identity | Desired state per policy | Observed / effective state | Finding |
| --- | --- | --- | --- |
| **Employee A — Joiner** | Has `reports.read` from 09:00 | Lacks application role due to failed SCIM retry | `MISSING_GRANT`; handle provisioning lag |
| **Employee B — Mover** | Has `reports.read`, no `crm.update` | Still has directly granted `crm.update`; reports granted properly | `EXCESS_GRANT` in CRM; remove out-of-role grant |
| **Employee C — Leaver** | IdP and apps allow no access from 09:30 | IdP disabled, VPN active, CRM session still valid | Wrong VPN status and residual session; prioritize blocking |

**Per-person analysis:**

- For **A**, the cause is missing new access, not necessarily a security hole. Check provisioning tasks, SCIM state, and SLAs, then verify the user can actually use the app.
- For **B**, excess access was granted directly, so reading IdP groups alone misses it. Identify grant provenance, check unexpired exceptions, revoke the exact entitlement, and read back CRM.
- For **C**, the IdP account is disabled yet Leaver is incomplete. Handle VPN directly; for the CRM session, determine revocation capability or alternative blocks, measure remaining active duration, and store evidence.

If the VPN read failed or returned a partial snapshot, never assert "VPN is clean" merely because account C did not appear. Set data status to **insufficient evidence**, alert by risk level, and re-verify.

## 14. Self-Check Questions

**Question 1.** An employee was removed from the IdP admin group, yet the application still permits admin actions using an old session. Is IdP reconciliation enough?

**Answer:** No. Observed assignment at the IdP changed, yet effective access at the app may still exist. Check sessions/tokens, app permissions, and policy enforcement points.

**Question 2.** A read permission is granted by two business roles. A Mover loses only one role. Does the read permission automatically become an excess grant?

**Answer:** No, if the remaining role is still a valid justification. Desired state must be computed from all valid roles, ABAC conditions, approvals, and expirations.

**Question 3.** A target API returns an empty permission list after being rate-limited; can we conclude the account has no permissions left?

**Answer:** No. That is an incomplete or unreliable source state, not proof permissions were lost. Handle the error and re-collect the snapshot.

**Question 4.** When an extra role is discovered, should it be automatically removed in every system immediately?

**Answer:** Not always. Verify grant provenance, connector scope and authority, valid exceptions, SoD impact, risk level, and approved remediation workflow. For dangerous privileged Leavers, trigger the policy's emergency block path.

**Question 5.** Why can't we measure reconciliation quality solely by counting detected discrepancies?

**Answer:** Because detection counts also depend on coverage and data collection quality. Evaluate severity, dwell time, snapshot completeness, remediation speed, and recurrence.

## Conclusion

**Entitlement drift detection** is the capability to compare **desired permissions under IAM state and policy** against **observed permissions at target systems**, while evaluating **actual effective access** when required. Reliable reconciliation must match the right identity, track grant provenance, factor in roles/ABAC/SoD, separate unsynced data from true residual access, and never infer from partial snapshots. Combining HRIS, IdP/SSO, SCIM/APIs, applications, service accounts, and audit evidence exposes under-provisioning in Joiners, privilege creep in Movers, and unrevoked access paths in Leavers. Above all, a finding is truly resolved only when **the root cause is addressed and target state is re-verified**.
