# Access Review Rate in IAM: Measuring Access Review Completion

**Access review rate** (*access review completion rate*) indicates **how many in-scope access items requiring review have been examined by an authorized reviewer with a valid decision recorded** within a period. This is an **IAM metrics** indicator commonly used to evaluate an *access certification* or *access recertification* program: whether existing permissions remain necessary, assigned to the right person, aligned with the right role, and compliant with policy.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, access reviews connect directly to the **Joiner–Mover–Leaver (JML)** identity lifecycle. Identity and account data may come from the **Identity Provider (IdP)**, **Single Sign-On (SSO)**, HR sources, target applications, and **SCIM** provisioning flows. Review criteria rely on resource owners, **RBAC/ABAC** models, privileged permissions, and risk levels. The review process uncovers excessive access, but a revocation decision only genuinely reduces risk when **executed and verified** at the target system.

This lesson focuses on designing the KPI, accurately defining numerators and denominators, measuring timeliness and decision quality, building dashboards, handling common scenarios, and avoiding reporting 100% review completion while residual access still remains.

## 1. What is an access review?

An **access review** is the process in which an accountable person inspects permissions granted to a digital subject and decides whether those permissions are **retained, modified, revoked, or handled under an approved exception**. Evaluations must be grounded in job need, current role, subject attributes, policy, and risk level.

A review item may correspond to **an application account**, **a role**, **a specific entitlement**, or **an identity–resource–permission tuple**. The program must choose one **consistent counting unit** before launching a campaign. For instance, if the goal is reviewing fine-grained effective permissions, the unit may be an identity–entitlement pair on a system; if the goal is certifying an entire role bundle, the unit may be a role assignment.

Distinguishing closely related concepts:

| Concept | Core question | Expected outcome |
|---|---|---|
| **Access review** | Are currently existing permissions still appropriate? | Authorized decision, with evidence and deadline |
| **Provisioning** | Were requested permissions granted accurately and completely? | New account/permissions appear in target system |
| **Deprovisioning** | Were permissions no longer valid actually removed? | Verified revocation or disablement of permissions/accounts/tokens |
| **Access monitoring** | Who actually logged in and performed which actions? | Authentication events, resource usage, alerts |
| **Privileged access review** | Are administrative/sensitive permissions still needed? | Certification, privilege reduction, or revocation of privileged access |

**Review completion does not mean permissions have been revoked.** For example, a manager selects "Revoke" on time, but the SCIM task fails. The review item has a decision, yet handling the residual access is not finished. Therefore, the dashboard should separate at least **completion rate** and **remediation rate**.

## 2. Review scope and entities to include

A *review campaign* may run monthly, quarterly, upon role-change events, or by risk tier. Scope criteria to publish include:

- **Subjects:** employees, contractors, external users, privileged identities, service accounts, bots, and workload identities.
- **Resources:** applications, databases, directory groups, cloud roles, repositories, sensitive data stores, API keys, and direct/indirect permissions.
- **Permission types:** RBAC roles, ABAC policies, group memberships, application entitlements, admin rights, temporary access, and delegations.
- **Cycle:** snapshot of permissions at cutoff (*scope cutoff*), campaign open date, review deadline, and remediation deadline for revocation decisions.
- **Approvers:** manager, application owner, data owner, or policy-compliant delegate; prevent self-approval of one's own permissions where conflicts of interest exist.

There are multiple ways permissions are granted to a person. For example, a data-read entitlement is granted both directly and via nested groups. **Do not automatically add two grant paths into two effective-permission items** if the campaign defines the unit as one unique effective permission; conversely, if the goal is cleaning up individual grant paths, two separate *grant-path review items* can be created. Both approaches are valid when counting units, deduplication keys, and governance goals are consistent.

A review item should have a persistent key, for example:

```text
review_item_id = campaign_id + canonical_identity_id
                 + target_system_id + entitlement_id + grant_path_id
```

This is an example of a **logical key** for a campaign counting per grant path. If the campaign counts per effective permission, drop or normalize `grant_path_id` to avoid double counting. Email, display name, and username should not serve as unique keys because they can change or be reused.

### Scope must have a cutoff

At campaign launch, freeze or version the **list of items to review**. If an employee leaves or has permissions removed mid-cycle, the initial item must not vanish from history without a decision or evidenced exclusion rule. Conversely, permissions newly granted after the cutoff can go into another campaign or an event-driven review flow; they should not be silently added to an already published period denominator.

Valid exclusions—such as permissions revoked prior to cutoff, duplicate entitlements from import, or resources outside campaign scope—must have **reason, confirmer, and timestamp**. Do not exclude hard-to-review items just because an approver has not yet been identified; that is usually a governance gap that should be measured separately.

## 3. Defining the baseline access review rate

Suppose a campaign has established the set \(S\) of **in-scope eligible review items** at cutoff. An item is considered **completed** when it has a valid final decision, an authorized reviewer, a decision timestamp, and accompanying evidence.

Common decisions:

| Decision | Business meaning | When counted as review complete? |
|---|---|---|
| **Retain / Approve** | Keep permission because legitimate need remains | When confirmed by authorized reviewer with evidence |
| **Revoke** | Remove permission no longer needed | When revocation decision is validly recorded; revocation execution is measured separately |
| **Modify** | Reduce/adjust permission scope | When modification decision is clear enough to implement, with reason and reviewer |
| **Approved exception** | Temporarily retain risky permission under exception | Only when exception is properly authorized, with scope, expiration, and required compensating controls |
| **Pending / In review** | No final decision yet | Not counted complete |
| **Delegated / Escalated** | Transferred to another handler | Not counted complete until a valid decision exists |
| **System auto-closed** | System closed automatically per configuration | Counted only if policy explicitly allows it and valid decision evidence exists; do not assume certification by default |

Notation:

- \(N_{\text{scope}}\): number of eligible items in \(S\).
- \(N_{\text{completed}}(t)\): number of items with a valid final decision on or before reporting time \(t\).

Then:

\[
\boxed{\text{Access review completion rate}(t)=
\frac{N_{\text{completed}}(t)}{N_{\text{scope}}}\times100\%}
\]

**If the denominator is 0**, report **N/A** and note there are no in-scope items; do not default to 100% completion.

Example: a campaign has 200 eligible items. By reporting time:

| Outcome | Items | Counted complete? |
|---|---:|---|
| Approved Retain | 118 | Yes |
| Decided Revoke | 42 | Yes |
| Decided Modify | 18 | Yes |
| Validly approved exception | 2 | Yes |
| Pending review / in progress | 20 | No |
| **Total** | **200** | **180 completed** |

\[
\text{Completion rate}=
\frac{118+42+18+2}{200}\times100\%=90\%.
\]

The 90% figure reflects **review decision progress**. It **does not mean 90% of permissions are safe**, does not guarantee the 42 permissions marked for revocation have actually disappeared, and does not mean the 20 open items carry equal risk.

## 4. KPI variants that must be kept distinct

From review data, organizations often calculate other metrics. Do not use the same label "access review rate" for all of them.

| KPI | Numerator | Denominator | Interpretation |
|---|---|---|---|
| **Completion rate** | Items with valid decision at cutoff | All in-scope campaign items | Review completion progress |
| **On-time review rate** | Items with valid decision **on or before deadline** | In-scope items **already due** | Review deadline compliance |
| **Coverage rate** | Identities/accounts/entitlements included in at least one appropriate review | Total entities **required** to be reviewed per policy | Is the program missing scope? |
| **Revocation / modification decision rate** | Items decided revoke/modify | Items with valid decision, or all items if report specifies | Rate of items found needing adjustment |
| **Remediation completion rate** | Revocation/modification actions **executed and verified** | Actions generated from review decisions requiring execution | Execution level of decisions |
| **Overdue review rate** | Items past deadline without a decision | In-scope items already due | Overdue review backlog |

### 4.1. On time differs from complete

Suppose of the 200 items in the example above, the review deadline has passed and:

- 166 items had valid decisions on or before the deadline.
- 14 items were decided only after the deadline.
- 20 items still had no decision at cutoff time.

**Current completion rate:** \(180/200=90\%\).

**On-time review rate:** \(166/200=83\%\).

Thus, the organization can raise completion from 83% to 90% by processing the 14 late items, yet the **historical on-time rate remains 83%**. Never modify deadline dates or backdate review timestamps to alter SLA conclusions.

If a report is cut off **before the deadline**, distinguish items **not yet due** from **overdue** items, or compute on-time only on the cohort of items already due at cutoff. An incomplete item not yet past its deadline is **not** overdue.

### 4.2. Coverage differs from completion

An application has 1,000 permissions subject to mandatory review, yet extraction brings only 800 permissions into the campaign. If all 800 are reviewed, the completion rate can reach **100%**, but **coverage is only 80%** under the permission-unit criterion. This is why IdP/application inventories must be reconciled against campaign scope.

The **coverage denominator** must be the entire set of entities required to be reviewed under policy at a point in time. The system must not use the list of 800 collected items as the coverage denominator and self-report 100%.

### 4.3. A Revoke decision is not yet remediation

If 42 items have a "Revoke" decision and 18 items "Modify", the system has **60 actions to execute** (in this example, one decision generates one action). Suppose 47 actions are verified on time, 7 are verified late, and 6 remain open:

\[
\text{Remediation completion rate}=
\frac{47+7}{60}\times100\%=90\%.
\]

\[
\text{On-time remediation rate}=
\frac{47}{60}\times100\%\approx78.33\%.
\]

Those actions must have **separate execution deadlines**; do not use the review deadline for the revocation deadline if the two commitments differ. One decision may generate multiple target-system tasks; choose an independent action unit and ensure grouping and deduplication before calculating.

## 5. Where does access review sit in Joiner–Mover–Leaver?

### Joiner: checking initial permissions and exceptions

After HR verification, the IdP can create an identity, SSO enables login, and SCIM/APIs provision accounts to applications. RBAC/ABAC policies determine roles or entitlements by job function. Initial grant data should be retained for periodic or risk-based reviews.

For exceptions, administrative permissions, or temporary onboarding grants, an earlier review than the normal cycle may be required. Reviewers must evaluate whether the permission fits actual job duties, expiration, and the **least privilege** principle.

**Example:** A new joiner in Accounting receives the standard role plus export permission for all customer data due to a misconfiguration. Provisioning may have run "successfully"; access review must identify the inappropriate extra permission, require revocation, and verify completion.

### Mover: reviewing old and new permissions

When an employee transfers roles, the objective is ensuring **new permissions suffice for the job** and **old permissions no longer needed are removed**. Event-driven Mover access reviews can prioritize overlapping permissions between the two roles, administrative rights, sensitive data access, and **Segregation of Duties (SoD)** conflicts.

**Example:** A user moves from Procurement to Payment Control. The new role allows reviewing transactions, while vendor-creation permission from the old role must be revoked to avoid conflicting duties. If the review only confirms new permissions while ignoring old ones, the completion rate may be high while SoD risk persists.

### Leaver: reviews aid gap detection, never replace urgent revocation

When a user leaves or a partner contract ends, the system must proactively disable the identity and revoke accounts/permissions/tokens within deadlines. **Never wait until the next access review cycle to handle a Leaver.**

Reviews can catch local accounts, third-party connections, old roles, or delegated rights that still exist even though the IdP disabled the identity. These cases must be routed to **deprovisioning** with an accountable owner and verification evidence. Review metrics measure **detection/decision**; deprovisioning KPIs measure **timely revocation**.

### Service and workload identities

Service accounts, bots, API clients, and workload identities often lack a direct human operator yet hold long-lived or broad permissions. Reviews must record **technical owner**, **business owner**, dependent applications, active credentials, expiration, and necessity of each permission.

For non-human identities (*non-human identity — NHI*), "no human login observed" does not prove a permission is unused, as services can authenticate with tokens, certificates, or workload federation. Decisions must rely on dependencies, appropriate usage logs, and access architecture. An NHI without an identifiable owner must be **escalated and controlled** rather than automatically marked "Retain."

## 6. Designing an auditable review workflow

A typical review cycle:

```mermaid
flowchart TD
    A[HRIS / IdP / applications / service inventory] --> B[Normalize identity-account-entitlement]
    B --> C[Reconcile scope and lock review items]
    C --> D[Assign reviewer and deadline]
    D --> E{Reviewer evaluates}
    E -->|Retain| F[Record valid decision]
    E -->|Revoke / Modify| G[Create remediation task]
    E -->|Needs exception| H[Approve time-bound exception]
    E -->|Missing data| I[Escalate / update owner]
    I --> E
    H --> F
    G --> J[SCIM / API / IAM / target application]
    J --> K[Reconcile actual permissions and save evidence]
    K --> F
    C --> L[(Snapshot and audit event store)]
    D --> L
    F --> L
    G --> L
    K --> L
    L --> M[Completion / on-time / coverage / remediation dashboard]
```

The diagram shows that **review decisions** and **remediation verification** can be tracked separately. In a real system, a "Revoke" decision can be recorded as complete at the evaluation step before the target system task completes; there is no need to wait for K before counting the item as having a review decision. If an organization defines *campaign closed* only after remediation, name and publish a distinct KPI definition.

Minimum dataset:

| Field | Role |
|---|---|
| `campaign_id`, `review_item_id` | Identify campaign and review item, prevent double counting |
| `canonical_identity_id`, `identity_type` | Link user, contractor, or NHI to canonical subject source |
| `account_id`, `target_system_id`, `entitlement_id` | Pinpoint exact permission and application |
| `grant_path`, `privilege_level`, `risk_level` | Trace direct/indirect grants, sensitivity, and priority |
| `reviewer_id`, `reviewer_role` | Authorized decision maker; control self-approval |
| `scope_cutoff_at`, `assigned_at`, `due_at` | Define campaign scope, assignment time, and deadline |
| `decision`, `decided_at`, `decision_reason` | Final decision, timestamp, and rationale |
| `exception_id`, `exception_expires_at` | Trace time-bound exceptions; do not turn exceptions into permanent access |
| `remediation_task_id`, `remediation_due_at`, `verified_at` | Link permission revocation/modification and completion evidence |
| `snapshot_at`, `source_system`, `correlation_id` | Reproduce reports, data sources, and audit event chains |

To keep data reliable, every decision should be logged as an **audit event** containing reviewer identity, permission state/scope at review time, timestamp, rationale, and evidence source. If a reviewer changes a decision, preserve prior history rather than silently overwriting it.

### Who should be the reviewer?

- **Line manager** confirms job need and role changes.
- **Application/data owner** understands the impact of access to specific resources.
- **Security/IAM** defines policies, risk tiers, SoD, and independent checks.
- **Service owner** confirms dependencies and NHI permissions.

Not every permission is suitable for a line manager to approve alone: privileged rights, production environments, or sensitive data may require specialized owners or multi-tier approvals. If a reviewer is absent, an audited delegation and escalation mechanism is needed; forwarding a task **is not** a completed decision.

## 7. SQL example for completion and on-time review

Suppose the platform has a PostgreSQL snapshot table `iam_access_review_item_snapshot`. Each row is **one unique `review_item_id` for a given `campaign_id` and `snapshot_at`**, containing fields:

- `in_scope`: determined by scope rules and authorized exclusions.
- `review_status`: `completed` only when a valid, authorized, evidenced final decision exists.
- `decided_at`: timestamp of the valid decision; NULL if incomplete.
- `due_at`: deadline computed per policy and versioned.
- `identity_type`: `human` or `non_human`.

The query below computes the **completion rate at cutoff** and **on-time rate on due items** for a campaign. Dates and campaign codes are illustrative data only:

```sql
WITH scoped_items AS (
    SELECT
        campaign_id,
        review_item_id,
        identity_type,
        due_at,
        review_status,
        decided_at
    FROM iam_access_review_item_snapshot
    WHERE campaign_id = 'IAM-Q4-2026'
      AND snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
      AND in_scope = TRUE
),
metrics AS (
    SELECT
        identity_type,
        COUNT(*) AS scoped_count,
        COUNT(*) FILTER (
            WHERE review_status = 'completed'
              AND decided_at IS NOT NULL
              AND decided_at <= TIMESTAMPTZ '2026-11-23 14:00:00+07'
        ) AS completed_count,
        COUNT(*) FILTER (
            WHERE due_at <= TIMESTAMPTZ '2026-11-23 14:00:00+07'
        ) AS due_count,
        COUNT(*) FILTER (
            WHERE due_at <= TIMESTAMPTZ '2026-11-23 14:00:00+07'
              AND review_status = 'completed'
              AND decided_at IS NOT NULL
              AND decided_at <= due_at
        ) AS completed_on_time_count,
        COUNT(*) FILTER (
            WHERE due_at < TIMESTAMPTZ '2026-11-23 14:00:00+07'
              AND (
                  review_status <> 'completed'
                  OR decided_at IS NULL
                  OR decided_at > TIMESTAMPTZ '2026-11-23 14:00:00+07'
              )
        ) AS overdue_open_count
    FROM scoped_items
    GROUP BY identity_type
)
SELECT
    identity_type,
    scoped_count,
    completed_count,
    ROUND(100.0 * completed_count / NULLIF(scoped_count, 0), 2)
        AS completion_rate_pct,
    due_count,
    completed_on_time_count,
    ROUND(100.0 * completed_on_time_count / NULLIF(due_count, 0), 2)
        AS on_time_review_rate_pct,
    overdue_open_count
FROM metrics
ORDER BY identity_type;
```

**Applicability conditions:** snapshots must store **the exact state at the cutoff timestamp**; reading only a current-state table can distort historical recalculation when items are decided late or deadlines are updated. For items with multiple decisions, identify the **valid decision used to certify completion** per workflow, preserve change history, and include only one row per item in the snapshot.

The query also assumes `due_at` is non-NULL for SLA-assigned items; items missing deadlines must be treated as **data quality errors** rather than excluded from the denominator to embellish the on-time rate. A column counting `due_at IS NULL` can be added to report separately. Completing right at the deadline timestamp uses `decided_at <= due_at` to count as on time. When the denominator is 0, `NULLIF` yields NULL, displayed as **N/A** on the dashboard.

To calculate **coverage**, you must also query the broader inventory of permissions subject to mandatory review policy; the campaign item table alone **is insufficient** to prove scope covered everything.

## 8. Common pitfalls when interpreting metrics

A high review rate indicates execution of **only one part** of the control program. The following factors can make KPIs look good on paper while real risk remains high.

| Signal | Underlying issue | Additional control |
|---|---|---|
| 100% review completed, 75% coverage | 25% of mandatory permissions omitted from campaign | Reconcile IAM with application and NHI inventories |
| 100% review completed, many Revoke decisions still pending | Residual access not yet remediated | Track remediation through verified revocation |
| All items auto-receive "Retain" before deadline | Rubber-stamping, lack of evaluation | Require rationale, quality audit sampling, and escalation |
| Reviewer self-approves own admin rights | Conflict of interest | Segregation of duties and assign independent reviewers |
| "Exception" items lack expiration dates | Sensitive permissions held indefinitely | Exceptions have owner, expiration, scope, and reassessment |
| Review rate increases as scope drops sharply | Omitted applications/tenants/entitlements | Freeze snapshots, monitor scope fluctuations |
| Reviewer evaluates using stale role info | Mover/Leaver data not updated | Link HRIS, IdP, and current owner records |
| Accounts exist outside SSO or in legacy apps | Permissions invisible in IdP data | Target application inventory and reconciliation |
| NHI lacks owner yet marked completed | Decision lacks accountability | Establish owner or escalate to control queue |

"On-time" performance can conflict with decision quality if reviewers are incentivized to bulk-approve to finish quickly. To mitigate this, track post-QA decision reversal rates, SoD instances, privileged permissions retained without rationale, and overdue exceptions. Never use a single metric as an absolute measure of IAM security.

### How are data and evidence governed?

Summary reports can display figures by group and risk tier; detailed lists must be restricted to reviewer and auditor permissions. Avoid distributing sensitive identity or access data in emails or unmanaged temporary files. When the system writes logs, retain decision history, reviewer changes, remediation results, and evidence proving verification at the target system.

Administrative permissions may be evaluated with deeper checks, yet this is a **risk-based rule** defined by the organization, not a single percentage threshold applicable to every enterprise.

## 9. Dashboard design and operational targets

A usable dashboard should include:

1. **Scope:** count of in-scope items, covered identities, systems, and entitlements; coverage rate against mandatory catalog.
2. **Progress:** completed, pending, delegated, escalated, and items approaching deadline.
3. **Timeliness:** completed on time, completed late, overdue open, nearest deadline, and cutoff timestamp.
4. **Decision distribution:** retain, revoke, modify, exception approved; sliced by reviewer, application, and risk tier.
5. **Remediation:** requiring action, verified, still open, overdue; with links to evidence.
6. **Risk:** privileged access, SoD conflicts, NHIs missing owners, permissions attached to departed identities, and items missing data.

An example Service Level Objective (*SLO*) might be set as "at least 95% of eligible review items due in the quarter are decided on time." **95% is only an example** and must be based on campaign cadence, risk tier, resources, and organizational commitments. For privileged access, a single item not decided on time may require immediate escalation even if the overall rate remains above threshold.

When completion rates drop, do not just send bulk reminders. Investigate root causes: reviewer departed, wrong reviewer assignment, overly cryptic permission descriptions, incomplete inventory, accumulating approval queues, missing SLAs, or connectors not updating state. Based on those findings, choose automated reminders, richer context for reviewers, better data mapping, or adjusted escalation paths.

## 10. Self-check questions

**Question 1.** A campaign has 150 eligible items; 120 items have authorized final decisions, 20 are awaiting reviewers, and 10 were escalated without a decision yet. What is the completion rate?

**Answer:** \(120/150\times100\%=80\%\). Escalated items without decisions remain in the incomplete bucket.

**Question 2.** Out of 150 in-scope items, 105 were decided on time, 15 were decided late, and 30 remain incomplete past the deadline. What is the on-time rate? What is the current completion rate?

**Answer:** On-time \(=105/150=70\%\); current completion \(=(105+15)/150=80\%\). Late completion cannot alter historical on-time rates.

**Question 3.** The dashboard shows 100% review completed across 800 entitlements, yet inventory shows 1,000 entitlements subject to mandatory review policy. What additional metric must be reported?

**Answer:** **Coverage rate = 800/1,000 = 80%**. Completion of items brought into the campaign does not reflect coverage of mandatory permissions.

**Question 4.** A reviewer selects "Revoke" for an admin role, but SCIM reports an error and the application still holds the permission. Is the review item complete? Has the permission been revoked?

**Answer:** The review item **may be complete** if a valid decision was recorded; remediation is **incomplete** because there is no evidence of actual revocation. Both metrics must be tracked separately.

**Question 5.** An employee transfers departments, receives new permissions via RBAC, yet retains old permissions in a legacy application. What should the access review do?

**Answer:** Review old permissions against the new role's needs, identify permissions no longer appropriate, record a revocation decision, generate a deprovisioning task, and verify the target application actually removed the permissions.

**Question 6.** A service account has no owner but used an API 90 days ago. Should it default to Retain so the campaign reaches 100% on time?

**Answer:** **No.** Verify dependencies and owner, escalate to an authorized party, evaluate permission scope by risk, and then decide. A missing owner is a governance issue that must be surfaced on the dashboard.

## Key takeaways

**Access review rate** typically refers to the **proportion of in-scope review items with a valid final decision**, measured against a consistent snapshot and counting unit. To interpret properly, publish **completion, on-time, coverage, and remediation** under distinct names; handle pending items and exceptions transparently; verify reviewer authority; and retain decision and revocation execution evidence. Access review connects **Joiner–Mover–Leaver** with IdP, SSO, SCIM, RBAC/ABAC, service accounts, and audit workflows to help reduce **residual access**, though a review decision by itself is not yet proof that permissions were removed in the target application.
