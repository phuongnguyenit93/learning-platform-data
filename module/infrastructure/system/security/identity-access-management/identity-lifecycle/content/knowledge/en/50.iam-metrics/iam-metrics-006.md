# Excessive Permission Count in IAM: Identifying, Measuring, and Reducing Residual Access

**Excessive permission count** is the number of access permissions **currently effective yet lacking a valid business or policy basis for the subject to continue holding them**, within a defined scope and measurement point in time. This metric helps detect *overprivilege* (being granted more permissions than needed), **privilege creep** (accumulation of permissions over time), and **residual access** (permissions that should have been revoked yet remain).

Within the **IAM metrics** topic of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, measurement must tie to the **Joiner–Mover–Leaver (JML)** identity lifecycle: permissions granted on onboarding, changed on role transfer, and revoked when no longer valid. Data sources involve HR systems, the **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **SCIM**, **RBAC/ABAC** policies, service accounts, audits, and target application reconciliation.

Counting excessive permissions is not merely finding accounts that have not logged in for a long time. A person may use an account regularly while still holding administrative permissions beyond need; conversely, a permission not used recently may still be necessary for a valid emergency on-call rotation. Therefore, it is necessary to **verify effective permissions, reconcile against approved needs, and retain assessment evidence**.

## 1. Distinguishing assigned grants, effective permissions, and excessive permissions

In IAM, an **identity** is a managed subject; an **account** is a record in an application; a **role/group/policy** is a mechanism to represent or grant access; and an **entitlement/permission** is the capability to perform an action on a resource under specific conditions.

For example, identity `H-120` has an account in the reporting system, belongs to the `analyst` group, and is permitted to read dashboards. If the `analyst` group is accidentally assigned `delete_report`, that permission can become an excessive permission for `H-120`.

Key distinctions:

| Concept | Meaning | Example |
|---|---|---|
| **Assigned grant** | A direct or indirect permission grant path | User belongs to the `analyst` group |
| **Effective permission** | Actual access capability after evaluating roles, inheritance, policies, and conditions | Can call `DELETE /reports/{id}` within a scope |
| **Required/authorized permission** | Permission needed and allowed per role, duties, approvals, and exceptions | `read_report` on project A |
| **Excessive permission** | Effective permission confirmed to exceed the allowed/needed set | `delete_report` outside the user's responsibilities |
| **Unused permission** | Permission with no observed usage activity during the measurement window | No logged `delete_report` calls over 90 days |

**Unused permissions are a signal for review, not automatically excessive permissions.** The observation window may not cover period-end closings, on-call shifts, backup procedures, or APIs without complete logging.

Similarly, **many roles do not automatically mean many excessive permissions**. One role may contain permissions overlapping with another role; one permission may be granted via multiple paths. Measurement must agree on whether it counts **actual access capabilities** or **grant paths needing removal**, because the two numbers serve different purposes.

## 2. Defining scope and counting unit

An excessive-permission dashboard is meaningful only if it answers:

1. **Which subjects are counted?** Employees, contractors, partners, admins, service accounts, workload identities, bots, or all?
2. **Which resources are counted?** SaaS apps, cloud, databases, directories, APIs, secrets, repositories, or production resources?
3. **Which permission types are counted?** Read/write/delete permissions, admin privileges, roles, group memberships, cloud policies, privileged actions, or temporary access?
4. **By which unit?** One effective permission on a resource for an identity, or one direct/indirect grant record?
5. **At what cutoff time?** Date, time, time zone, role/policy version, and active exception status at that moment.

For the **primary excessive permission count**, start with the unit of **one tuple of (identity, resource/scope, action or effective entitlement)**. Each tuple is counted at most **once per snapshot**, regardless of how many groups or roles jointly produce that permission.

For example, an employee has `export_customer` permission through two different groups. If this effective permission is invalid, **excessive permission count by access capability increases by 1**. Complete revocation may require addressing **2 grant paths**; that belongs to a separate *redundant/excessive grant paths* metric.

For conditional permissions, the counter must capture sufficient context: `read:data` in project A is not equivalent to `read:data` organization-wide; `delete` in a test environment differs from `delete` in production. Do not sum contextless permission name strings and draw conclusions.

An illustrative logical key can be used:

```text
effective_permission_key =
  canonical_identity_id
  + target_system_id
  + resource_scope
  + action
  + environment
  + relevant_policy_context
```

This is a **reference key model**, not a mandatory schema. `relevant_policy_context` only needs conditions affecting the outcome, such as tenant, data label, validity window, or device attributes. With dynamic ABAC, reporting may have to be framed by **evaluated access scenarios** rather than claiming an identity always holds a permission in every context.

### Three states to distinguish during assessment

| Classification | Condition | How included in KPI |
|---|---|---|
| **Confirmed excessive** | Permission is effective, fully reconciled against policy/need, and confirmed invalid | Included in excessive permission count |
| **Candidate / pending review** | Anomaly signs present, yet insufficient evidence or lacks an authorized reviewer | Reported separately; do not claim as confirmed excessive |
| **Authorized / valid exception** | Permission has valid basis, or timely, properly scoped approved exception | Not counted as excessive while valid |

An exception must not be an indefinite label. It must have an **approver, rationale, permission scope, expiration time, and compensating controls** when policy requires. Permissions under **expired** exceptions must be reassessed; if still effective without valid approval, they may transition to confirmed excessive.

## 3. Excessive permission count formula

At time \(t\), let:

- \(E(t)\): set of **unique effective permission tuples** in measurement scope.
- \(A(t)\): set of permissions with **valid business/policy basis** at the same time and context, including valid exceptions meeting conditions.
- \(X(t)\): set of permissions **verified** to belong to \(E(t)\) but not to \(A(t)\).

Under complete assessment and uniform permission granularity:

\[
X(t)=E(t)\setminus A(t)
\]

\[
\boxed{N_{\text{excess}}(t)=|X(t)|}
\]

This is an **absolute excessive permission count**, not a percentage. To compare across periods of differing scale, you can additionally use:

\[
R_{\text{excess}}(t)=
\frac{N_{\text{excess}}(t)}{N_{\text{assessed effective permissions}}(t)}
\times100\%
\]

In practice, not every permission has been assessed yet. Thus, the set difference \(E\setminus A\) yields **confirmed** findings only when set \(A\) is complete and reliable. If permissions lack verified valid basis, **do not default them to excessive simply due to missing data**; assign `pending_review`.

Also report:

\[
R_{\text{assessment coverage}}=
\frac{N_{\text{effective permissions assessed}}}
     {N_{\text{effective permissions in scope}}}
\times100\%
\]

For the excessive rate **within the assessed set**, the denominator contains only validly classified permissions; the dashboard must state this clearly to avoid misleading readers into thinking the figure represents the entire system. When the denominator is 0, display **N/A** instead of 0% or 100%.

### Calculation example: 4 identities, 9 effective permissions

An enterprise inventories at the same point in time and has authorized reviewers confirm all permissions below:

| Identity | Effective permissions on respective resources | Permissions with valid basis | Excessive count |
|---|---|---|---:|
| **An** — support staff | `read_ticket`, `edit_ticket`, `export_customer` | `read_ticket`, `edit_ticket` | **1** |
| **Bình** — reporting staff | `read_report`, `admin_user` | `read_report` | **1** |
| **svc-monitor** — service account | `read_metrics`, `write_logs`, `delete_backup` | `read_metrics`, `write_logs` | **1** |
| **Chi** — support staff | `read_ticket` | `read_ticket` | **0** |
| **Total** | **9 effective permission tuples** | **6 valid permission tuples** | **3** |

Assume each permission in the table is a normalized effective permission tuple containing the corresponding action and scope; there are no duplicates across grant paths, no active exceptions, and all have been assessed.

Results:

- **Excessive permission count = 3**: An's `export_customer`, Bình's `admin_user`, and `svc-monitor`'s `delete_backup`.
- **Excessive rate among assessed permissions = 3/9 × 100% ≈ 33.33%**.
- **Identities with at least one excessive permission = 3/4**.
- **Affected identity rate = 3/4 × 100% = 75%**.

The three excessive permissions **do not necessarily carry equal risk**. A service account's `delete_backup` permission could enable deleting critical backups; `admin_user` permits privileged operations. The 33.33% rate measures permission volume, not incident probability or damage severity.

## 4. Why do excessive permissions arise in the JML lifecycle?

### Joiner: overly broad default permissions

When a new person joins, HRIS or a verified identity source triggers identity creation in the IdP. SSO connects authentication and SCIM/APIs provision accounts to applications. If **RBAC** binds overly broad default roles, new joiners may receive permissions not yet needed for their position.

For example, every Analytics team member is assigned `analytics_admin` due to legacy configuration instead of `analytics_reader`. Successful provisioning says nothing about **least privilege**. Actual entitlements must be reconciled against job-title, project, data-tier, and approval policies.

### Mover: retaining old permissions after role changes

This is a common source of *privilege creep*. When a person transfers from Customer Support to Finance, the system grants new roles yet forgets to remove the old team's customer-data export permission. The old permission remains effective in the target application even though HR attributes changed.

In **ABAC**, attributes such as department, project, employment status, and location can alter dynamic access decisions; however, if the target application stores local roles or accounts and fails to resync, old permissions persist.

A complete Mover workflow requires both sides: **granting sufficient new permissions** and **verifying revocation of old permissions**. The excessive permission count helps identify permissions accumulated after each role change.

### Leaver: permissions still alive after termination

When a person leaves, the goal is usually terminating access capability by the effective timestamp. The IdP may have set the identity to `disabled`, yet a legacy application still holds a local account or independent token; these must be reconciled against HR sources and target account lists.

**Permissions of departed personnel remaining effective** are a severe risk indicator. Depending on policy and reporting goals, these permissions can be included in excessive permissions or tracked in a dedicated **residual access after Leaver** group so urgent remediation cases are not obscured. Maintain consistent scope across reporting periods.

### Non-human identities: service accounts and workload identities

Service accounts, bots, and workload identities rarely change owners on paper, yet permissions can persist long-term. For example, a log-reading service holds a cloud role with storage-delete rights, or a decommissioned workload retains an API key.

Bind a **business owner / technical owner**, intended purpose, dependent resources, expiration, and credential rotation policy. Excessive permission counts should break out NHIs because permission density, authentication methods, and usage patterns differ from human accounts. Do not conclude a service account has excessive permissions simply because it lacks a human-style `last_login`.

## 5. Determining effective permissions across IdP, SSO, SCIM, RBAC, and ABAC

An IAM team cannot fully count excessive permissions merely by pulling IdP role lists. You must construct **the picture of effective permissions at target resources**.

```mermaid
flowchart TD
    A[HRIS / HR and partner sources] --> D[Canonical identity store and JML state]
    B[IdP / groups / roles / SSO] --> E[Resolve grant paths and effective permissions]
    C[Service inventory / workload owner] --> D
    F[SCIM / API / target app accounts] --> E
    G[RBAC / ABAC / policies / conditions] --> E
    D --> H[Reconcile permissions against need and approvals]
    E --> H
    I[Role baseline / exceptions / access reviews] --> H
    H --> J{Assessment result}
    J -->|Valid| K[Authorized]
    J -->|Insufficient evidence| L[Pending review]
    J -->|Confirmed excessive| M[Confirmed excessive]
    M --> N[Revoke / reduce permissions / re-reconcile]
    N --> O[KPI snapshot and audit evidence]
    K --> O
    L --> O
```

**RBAC:** compute inherited permissions from roles, nested groups, and associated policies. When a permission appears through multiple grant paths, distinguish **counting effective permissions** from **counting paths to remove**.

**ABAC:** consider conditions and attributes when policies execute. `read_document` only when `department == Finance` is not equivalent to reading all documents. To assess, fix a **context** or represent permissions along with their conditions/scopes. Do not conclude from action strings alone while ignoring conditions.

**SSO:** shows authentication channels or identity federation, yet does not prove all internal permissions in target applications. **SCIM** assists granting and removing accounts/groups; latency and sync errors can cause effective permissions to diverge from IdP intent.

**Target applications:** essential reconciliation sources for local accounts, direct permissions, tokens/API keys, cloud IAM, database grants, and out-of-IdP exceptions. If an application lacks an API to list permissions, periodic exports or verified manual audits may be needed.

## 6. Assessing excessive permissions with evidence

A permission should transition to **confirmed excessive** only after verifying required factors. This can be organized as a workflow:

1. **Snapshot effective permissions:** record timestamp, source, account, entitlement, role/grant path, plus scope and context information.
2. **Reconcile canonical subject:** link accounts to identities or service owners; classify orphan accounts or ownerless identities for investigation.
3. **Check baseline and policies:** job role, current duties, project scope, data tier, SoD, least privilege.
4. **Check approvals/exceptions:** who approved, when, permission level, rationale, deadline, and expiration conditions.
5. **Treat usage as a supplemental signal:** logs, observation window, business cycle frequency, backup duties; avoid inferring `unused = excessive`.
6. **Authorized reviewer confirmation:** line manager, application owner, data owner, or security reviewer appropriate for the permission type.
7. **Create remediation task:** remove entitlement, downgrade role, rotate credential, or terminate account, with deadline and accountable owner.
8. **Post-remediation reconciliation:** read back target system state to ensure the permission is genuinely no longer effective, and retain evidence.

For privileged permissions, a single reviewer may not suffice; policy may require independent reconciliation, segregation of duties, or multi-tier approval. **Do not use KPIs to automatically strip permissions immediately upon detecting signals** without assessing business impact and operational safety, except in pre-approved emergency disablement runbooks.

The table below illustrates the difference between **suspicion** and **conclusion**:

| Signal | What might it suggest? | What else is needed before concluding? |
|---|---|---|
| Entitlement unused for 90 days | Permission may be unnecessary | Business cycles, log completeness, on-call shifts, owner confirmation |
| Admin rights despite `viewer` role | Baseline or config error | Check tasks, approvals, valid exceptions, and actual effective permissions |
| User transferred departments yet keeps old role | Privilege creep | Determine whether role is still needed for approved transition duties |
| Identity disabled yet target account active | Incomplete deprovisioning | Login/token usability, Leaver policy, and account reconciliation |
| Service account lacks owner | Governance and accountability gap | Verify dependent systems, account origin, and actual permissions |
| Role has wildcard `*` | Very broad potential scope | Examine resource scope, explicit denies, policy boundaries, and execution conditions |

## 7. SQL: counting confirmed excessive permissions and assessment coverage

Suppose the organization has built a PostgreSQL snapshot table `iam_permission_assessment_snapshot`. **Each row represents one unique effective permission tuple at a given `snapshot_at`** and contains:

- `effective_permission_key`: normalized permission key (identity, resource, action, scope, context).
- `identity_id`, `identity_type`, `target_system`.
- `snapshot_at`, `in_scope`, `effective`.
- `assessment_status` in `authorized`, `approved_exception`, `confirmed_excess`, or `pending_review`.

Assume the pipeline has verified effectiveness, checked **unexpired exceptions** at the snapshot, and deduplicated grant paths. If evidence is insufficient to confirm, the field must be `pending_review`, never forced to `confirmed_excess` by an unkeyed join.

Example taking a snapshot at 14:00 on November 23, 2026, Vietnam time:

```sql
WITH effective_scoped AS (
    SELECT
        effective_permission_key,
        identity_id,
        identity_type,
        assessment_status
    FROM iam_permission_assessment_snapshot
    WHERE snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
      AND in_scope = TRUE
      AND effective = TRUE
),
counts AS (
    SELECT
        identity_type,
        COUNT(*) AS effective_permission_count,
        COUNT(*) FILTER (
            WHERE assessment_status IN (
                'authorized', 'approved_exception', 'confirmed_excess'
            )
        ) AS assessed_permission_count,
        COUNT(*) FILTER (
            WHERE assessment_status = 'confirmed_excess'
        ) AS confirmed_excess_count,
        COUNT(*) FILTER (
            WHERE assessment_status = 'pending_review'
        ) AS pending_review_count,
        COUNT(DISTINCT identity_id) AS identities_in_scope,
        COUNT(DISTINCT identity_id) FILTER (
            WHERE assessment_status = 'confirmed_excess'
        ) AS identities_with_excess
    FROM effective_scoped
    GROUP BY identity_type
)
SELECT
    identity_type,
    effective_permission_count,
    assessed_permission_count,
    confirmed_excess_count,
    pending_review_count,
    identities_in_scope,
    identities_with_excess,
    ROUND(
        100.0 * assessed_permission_count
        / NULLIF(effective_permission_count, 0), 2
    ) AS assessment_coverage_pct,
    ROUND(
        100.0 * confirmed_excess_count
        / NULLIF(assessed_permission_count, 0), 2
    ) AS confirmed_excess_rate_among_assessed_pct
FROM counts
ORDER BY identity_type;
```

The query answers: how many effective permissions were assessed, **how many were confirmed excessive**, how many identities are affected, and the percentage within the assessed set. Two points to note:

- **Uniqueness constraint:** `(snapshot_at, effective_permission_key)` must have no duplicates. If there are multiple event records, multiple sources, or multiple grant paths, normalize **before** running `COUNT(*)`.
- **Coverage:** when `pending_review` is large, the excessive rate among assessed permissions does not represent the entire set. Display `assessment_coverage_pct` alongside the KPI so viewers do not misinterpret it.

SQL does not by itself prove which permissions are truly excessive; it only aggregates **evidenced assessment conclusions**. Cases where ABAC, inherited permissions, cloud scopes, or out-of-IdP accounts cannot be fully resolved must go into a reconciliation queue.

### Tracking backlog and history

To know whether an excessive-permission reduction program is progressing, store the same definition across snapshots. When a permission is revoked, store a **remediation event** with `requested_at`, `due_at`, `verified_at`, and target-system evidence. This event enables measuring revocation time and overdue backlog.

Do not completely delete excessive-permission history when a permission is removed: retain audit evidence per policy. A sharply dropping KPI chart may be a good result, or it may stem from a lost connector, scope change, bad account filter, or turning unassessed permissions into "none." Therefore, reports need to include coverage, scanned system count, and classification rule changes.

## 8. Prioritizing excessive permission remediation by risk

Not all excessive permissions have equal consequences. When they cannot be handled simultaneously, sort by:

| Factor | High-priority indicators |
|---|---|
| **Resource sensitivity** | Personal data, financial data, secrets, production, backups |
| **Action level** | User administration, onward privilege granting, data deletion, policy changes |
| **Exposure level** | Internet-facing access, long-lived keys, missing MFA or access conditions |
| **Subject status** | Departed employee, expired contractor, ownerless NHI |
| **Privilege escalation / lateral spread** | One permission can create new grants or reach many systems |
| **Redundancy / grant paths** | Multiple roles/groups granting the same permission, so removing one path is insufficient |
| **Abuse signals or SoD violations** | Anomalous usage, conflicting-duty permissions, incident investigations |

An internal risk score can be constructed from these factors, yet **do not assign arbitrary weights or claim universal thresholds** without an approved model. Excessive permission count is a scale KPI; risk score is a prioritization tool; both should be published separately.

**Example:** The three excessive permissions in section 3 include customer-data export, account admin, and a service account's backup deletion. Although the count is only three, operations may prioritize checking backup deletion and admin permissions because of high potential impact, while ensuring privilege reduction does not disrupt essential services.

## 9. Tracking remediation and evaluating effectiveness

For each confirmed excessive permission, create a remediation item containing identity/owner info, target system, entitlement, grant path, deadline, risk tier, planned change, and verification criteria. Typical flow:

```text
Confirmed excessive
  -> assigned remediation owner
  -> change approved / scheduled
  -> revoke or reduce access
  -> verify effective permission at target
  -> close with evidence
```

If the permission still appears through a nested group or secondary policy, remediation cannot be closed even though one grant was removed. If the permission is an emergency privilege needed for contingency scenarios, transition it to an appropriate control model (e.g., time-bound activation requests, monitoring, and approval) rather than leaving standing privileges open-ended.

Supporting metrics to pair with `N_excess`:

| Metric | Question answered |
|---|---|
| **Assessment coverage** | How many in-scope effective permissions have been assessed with sufficient evidence? |
| **Affected identity count** | How many identities hold at least one excessive permission? |
| **Privileged excessive count** | How many excessive permissions are administrative/privileged? |
| **Confirmed excess by target** | Which application or tenant has the most excessive permissions? |
| **Remediation completion rate** | How many privilege-reduction actions have been verified complete? |
| **On-time remediation rate** | How many actions were processed on or before the deadline? |
| **Overdue excess count / age** | How many confirmed excessive permissions remain effective and past due? |
| **Residual access after Leaver** | How many permissions remain effective past mandatory revocation milestones for departed users? |
| **SoD conflict count** | How many effective permission combinations violate segregation-of-duties rules? |

Avoid directly comparing **absolute excessive counts** between two units with different sizes and coverage. You can additionally analyze the excessive rate within assessed permissions, risk-tier composition, remediation velocity, and trends following major Mover/Leaver waves.

## 10. Common mistakes

1. **Counting all permissions unused in 30/90 days as excessive:** ignores context, periodic duties, and incomplete logs.
2. **Counting roles/grants instead of effective permissions:** easily double-counts inherited rights or omits scopes and conditions.
3. **Looking only at the IdP:** misses local accounts, app-level permissions, cloud policies, and standalone tokens.
4. **Treating ABAC like static roles:** ignores attributes, conditions, time validity, and resource scope.
5. **Treating unclassified permissions as definitely excessive:** missing data or missing owners must be represented as `pending_review`.
6. **Ignoring Mover/Leaver permissions:** old permissions persist even though the current identity changed roles or is disabled.
7. **Omitting service/workload accounts:** secrets, API keys, certificates, and service principals can persist long-term.
8. **Failing to check multiple grant paths:** removing one group while the permission persists via another group.
9. **Closing tasks upon SCIM command success:** does not guarantee effective permissions at the target system were removed.
10. **KPI drops because scan scope shrank:** broken connectors or rule changes can artificially lower counts.
11. **Not retaining exception approval evidence:** sensitive permissions may be kept indefinitely.
12. **Tracking only counts while ignoring severity:** one excessive privileged permission can be more severe than many standard read permissions.

## 11. Self-check questions

**Question 1.** An employee has `delete_report` through two groups. That permission is confirmed inappropriate. If the KPI counts effective permissions by identity–resource–action, by how much does the excessive permission count increase?

**Answer:** Increases by **1** effective permission tuple, even though there are **2 grant paths** to inspect/revoke.

**Question 2.** A snapshot contains 100 effective permission tuples. 80 have been assessed, finding 12 confirmed excessive; 20 remain pending. Calculate assessment coverage and the excessive rate within the assessed set.

**Answer:** Assessment coverage = \(80/100=80\%\). Excessive rate among assessed = \(12/80=15\%\). Do not assume the 20 pending tuples are all excessive or all valid.

**Question 3.** A service account has not logged in via username/password in 90 days, yet still calls APIs using a workload token. Can its permissions be concluded excessive?

**Answer:** **No.** Inspect API activity, dependencies, owner, and actual permission scope.

**Question 4.** An employee transferred from Support to Analytics. The old role's customer-data export permission remains effective with no transition approval. What category of issue does this permission fall into?

**Answer:** Sign of **Mover privilege creep / residual access**; after full reconciliation against the new role and policy, it can be confirmed as **excessive permission**, generating a revocation task and verification.

**Question 5.** SCIM reports deleting `admin` membership, yet the user still has admin rights via a direct policy. Is remediation complete?

**Answer:** **Not yet**, if the criterion is having no effective admin permission. All grant paths must be reconciled and actual blocking verified.

**Question 6.** Last month 40 excessive permissions were confirmed out of 1,000 assessed; this month 20 excessive permissions were confirmed out of 200 assessed because several connectors stopped working. Can we conclude things improved because 20 is smaller than 40?

**Answer:** **No.** Coverage dropped; the rates among assessed permissions are \(40/1000=4\%\) and \(20/200=10\%\) respectively. Restore scan coverage and compare on the same definition and coverage before concluding a trend.

## Key takeaways

**Excessive permission count** is the **number of effective permission tuples confirmed to exceed valid need or policy** within a clear snapshot and measurement scope. To measure accurately, normalize identity–account–permission, resolve permissions from roles/groups/RBAC/ABAC and target applications, prevent double counting, distinguish **confirmed excessive** from **pending review**, and reconcile approvals and active exceptions. Track the metric alongside **assessment coverage**, risk tiers, affected identity counts, and **verified remediation** status. Across the Joiner–Mover–Leaver lifecycle, measuring and reducing excessive permissions curbs privilege creep, removes residual access, and strengthens IAM auditability.
