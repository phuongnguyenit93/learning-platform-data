# On-Time Deprovisioning Rate in IAM

**On-time deprovisioning rate** measures the proportion of **access revocation or identity/account disablement** obligations executed and verified on or before the committed deadline. This is a critical metric in **IAM metrics**, because an account that is no longer authorized to access systems yet remains usable can become a source of security risk even when HR and account provisioning workflows are operating normally.

In the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, measuring this metric ties to the **Joiner–Mover–Leaver (JML)** lifecycle: during onboarding temporary access may need cancellation, upon role change old permissions must be revoked, and upon departure access must be blocked in line with the effective timestamp. Subjects also include contractors, partners, service accounts, and workload identities. Execution involves the **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **System for Cross-domain Identity Management (SCIM)**, **RBAC/ABAC** policies, audit logs, and residual access reconciliation.

After this lesson, learners can identify **what must be revoked**, **when an obligation becomes due**, **what evidence confirms revocation**, and **how to calculate the rate without omitting overdue open cases**.

## 1. What is deprovisioning?

**Deprovisioning** is the process of terminating or reducing access capabilities that are no longer authorized for a digital subject. Depending on the situation, the process may include:

- Disabling an identity in the IdP or suspending sign-in.
- Locking/deleting accounts at target applications via SCIM, APIs, administrative tasks, or verified manual procedures.
- Removing groups, roles, policies, and entitlements under **Role-Based Access Control (RBAC)** or **Attribute-Based Access Control (ABAC)**.
- Revoking active sessions, refresh tokens, credentials, API keys, certificates, or related secrets when policy requires.
- Canceling temporary access, privileged access, delegated permissions, and cross-system access links.
- Retaining evidence for auditing, target system reconciliation, and identifying remaining residual access.

**Do not equate deprovisioning with deleting user data.** Profiles, mailboxes, business data, or audit logs may need to be preserved under retention policies. The goal of deprovisioning is **terminating invalid permissions**; deleting identities or data is a separate lifecycle step governed by retention and privacy policies.

Nor should full revocation be concluded solely because of:

| Observed event | What may have happened | Why is it insufficient to conclude? |
|---|---|---|
| HRIS marks employee as departed | HR status changed | IdP and target applications may not have received the event yet |
| IdP switches identity to `disabled` | New logins via IdP are blocked per configuration | Existing sessions, local application accounts, or issued tokens may remain valid |
| SSO performs logout | Some login sessions ended | Other applications or tokens not checking centralized sessions may still work |
| SCIM/API returns `200`, `204`, or accepts job | Revocation command was accepted/executed at one layer | Target state, asynchronous processing, and actual usability must be checked |
| Ticket transitions to `Closed` | Administrative task was closed | Ticket closure time does not by itself prove the account/entitlement was revoked |
| Every mandatory target is verified to no longer hold in-scope permissions | Obligation met acceptance criteria | `verified_at` timestamp can be recorded as completion time |

The control principle is: **measure verified completion time against a predefined revocation scope**. An organization may have different revocation phases—for instance, locking urgent access first and cleaning up remaining records later; each phase may carry its own deadline.

## 2. Defining the counting unit: business case or revocation obligation?

Metrics will be wrong if you mix counting by employee and by application without publishing a convention. Two common units:

| Counting unit | On-time condition | Suitable for tracking |
|---|---|---|
| **JML case** (`case_id`) | All **mandatory** obligations of the case completed within the deadline applicable to each obligation | End-to-end handling quality of a departure/role-change case |
| **Revocation obligation** (`obligation_id`) | A specific revocation item verified on or before its `due_at` | SLA by target system, permission type, and urgency level |

Suppose a Leaver case requires locking the IdP, removing CRM permissions, and revoking an API key. The first two items are on time, while the API key is late. If all three obligations are eligible and fall in the period: **the obligation-level rate is 2/3**, while **the end-to-end Leaver case failed on-time completion** because one mandatory item was late. The measurement level must be clearly stated, and 2/3 must not be used to claim the departure case was safely completed.

In this article, the primary rate is calculated **per uniquely identified revocation obligation**. When presenting metrics at the JML case level, state a separate formula and do not mix its denominator with the obligation count.

### What constitutes an eligible obligation?

A deprovisioning obligation needs to specify:

1. **Subject:** `identity_id` of the user, contractor, service account, or workload.
2. **Resource:** application/account/group/role/token to be revoked; identifiable via `target_id` and `entitlement_id`.
3. **Required action:** disablement, group membership removal, credential revocation, or other measure.
4. **Cause:** Leaver, Mover, contract expiration, temporary access end, incident, or service owner change.
5. **Effective milestone and deadline:** when permissions cease to be valid and by when revocation must be verified at the latest.
6. **Acceptance criteria:** what evidence proves the permission is no longer usable per target system design.

Retries of the same obligation do not create new obligations. If one permission involves two sequential technical steps—for example, revoking sessions then disabling the account—it can be represented as one obligation with two mandatory conditions or two obligations with separate deadlines. The choice must be standardized **before** the measurement period begins.

## 3. SLA start milestones and deadlines

The deprovisioning **Service Level Agreement (SLA)** defines the revocation time limit. There is no single number of minutes/hours suitable for every system. For sensitive cases, an organization may require blocking access capability immediately when the event takes effect; for cleanup operations that do not affect access, the time limit may differ.

Store these milestones separately:

| Field | Meaning |
|---|---|
| `source_event_at` | Time the event was recorded at the authoritative source, e.g., HRIS |
| `effective_at` | Time the permission/departure change takes effect operationally |
| `received_at` | Time the IAM platform received the event; useful for measuring integration latency |
| `eligible_at` | Time the obligation had sufficient data to process, if the SLA defines this milestone |
| `sla_policy_id`, `sla_version` | Rules for generating deadlines and risk-tier classification at the time applied |
| `due_at` | Final deadline to complete the obligation, computed per SLA rules |
| `verified_at` | Actual revocation verification timestamp; blank when not yet completed |
| `snapshot_at` | Reporting cutoff timestamp for evaluating due and still-open obligations |

For a Leaver with a known departure date in advance, the system can **prepare** tasks before `effective_at` but should not disable work-required permissions before the authorized time. If policy requires blocking access at 18:00, `due_at = effective_at` can be set for core access-locking actions. For another operational tier with an allowed response window, the deadline can be calculated after `effective_at` per approved rules.

**Hypothetical example of a 15-minute SLA:** An employee departure takes effect at **18:00**; policy allows at most 15 minutes to verify access disablement across designated items, so `due_at = 18:15`. The IdP is verified locked at 18:03 and CRM at 18:11, but an application-specific token remains usable until 18:17. The token revocation obligation is **2 minutes late**, even though the ticket and the other two actions finished before 18:15.

Late emission of events by the HRIS source should not erase SLA breaches. Separate **detection/ingestion latency** from **processing latency**. If policy truly starts from `received_at`, state that explicitly in the SLA; if the commitment is to stop access when departure takes effect, you cannot unilaterally push the deadline out until the IAM system receives notification. Manage time zones, work calendars, and holiday calculation rules; for urgent revocation requests, standard business-hour calendars usually should not apply by default.

SLA clock pauses, legal holds/exceptions, or scope changes must have approved rules, timestamps, and evidence. Never alter `due_at` after discovering a breach just to improve metrics.

## 4. On-time deprovisioning rate formula

To ensure open and overdue obligations are not omitted, select a **due-date cohort** and cut off metrics at `snapshot_at`.

Let:

- **E**: set of eligible in-scope obligations whose `due_at` falls in the reporting period and are already due at `snapshot_at`.
- **T**: obligations in E verified complete with `verified_at <= due_at`.
- **L**: obligations in E verified **after** the deadline or still **unverified** past the deadline.

When E is completely and non-redundantly classified, we have:

\[
\boxed{\text{On-time deprovisioning rate} =
\frac{|T|}{|E|}\times100\%}
\]

\[
\text{Late rate} = \frac{|L|}{|E|}\times100\%
\]

If there are no eligible due obligations (`|E| = 0`), display **N/A**, do not default to 100%. An obligation that is both overdue and open remains in E and belongs to L. An obligation completed after the deadline **remains late** in historical classification.

### Transparent exclusions

An obligation can be excluded from the denominator if confirmed **no longer validly arising** before execution is required—for instance, a Mover request cancelled before its effective date or a duplicate item proven via linking keys. Exclusions must be based on policy, an approver, and an audit event. Failed cases, cases closed after already breaching, or cases awaiting manual processing cannot be arbitrarily excluded.

Obligations **not yet at their deadline** are not in the due cohort, even if completed early. A separate dashboard can be built to view upcoming projected progress.

### Calculation example

A tracking period has **125 obligations** examined at the cutoff time:

| Status | Obligations | Handling in calculation |
|---|---:|---|
| Completed and verified on time | 80 | In E and T |
| Completed after deadline | 20 | In E and L |
| Past deadline and still open | 10 | In E and L |
| Validly cancelled/excluded per rules with evidence | 5 | Not in E |
| Not yet due at cutoff time | 10 | Not yet in E |
| **Total** | **125** | **E = 110, T = 80** |

The on-time deprovisioning rate is:

\[
\frac{80}{80+20+10}\times100\% \approx 72.73\%.
\]

The corresponding late rate is **27.27%**. Counting only the 100 completed obligations would yield 80% and **hide the 10 overdue obligations that still carry residual access risk**.

To make reports easily verifiable, always display alongside the percentage the counts for **on time, completed late, overdue open, not yet due, and justified exclusions**.

## 5. Meaning across the Joiner–Mover–Leaver lifecycle

### Joiner: revoking initial or temporary permissions that expired

The Joiner phase focuses on provisioning, but sometimes onboarding accounts, temporary access, or unconfirmed invitations must be revoked when validity windows expire. These obligations should only be included in the deprovisioning KPI if scope is clearly defined.

### Mover: revoking old role permissions

When an employee transfers departments, **granting new permissions on time** and **revoking old permissions on time** are two separate commitments. RBAC/ABAC can recompute groups/roles by job title, unit, project, or data sensitivity.

For example, an employee leaves Customer Support to join Analytics. They may receive reporting permissions at 09:00 within the provisioning SLA; the old team's customer-data export permission must be removed per the deprovisioning SLA. If the old permission persists, the Mover workflow is not safe even if all new permissions were granted.

Distinguish **entitlement revocation** from **identity deletion**: the same person and canonical identifier continue to exist; only permissions no longer appropriate are removed.

### Leaver: terminating access when the relationship ends

A Leaver may be a departing employee, a contractor whose contract expired, or a partner ending collaboration. The authoritative source must send the effective timestamp and scope; IAM builds the revocation target list by application, account, and permission.

Items typically requiring reconciliation:

- Disabling the identity in the IdP and local access outside SSO.
- Terminating sessions/refresh tokens and still-accepted authentication mechanisms.
- Locking/deleting target accounts via SCIM/API or documented manual administration.
- Revoking privileged roles, delegated permissions, shared passwords exposed to the subject, API keys, and other in-scope credentials.
- Transferring ownership of business resources/data to a designated person, avoiding improper data deletion.

An incomplete target list makes the KPI **artificially high**: if you measure only three easy-to-integrate apps and omit legacy apps with local permissions, the rate can reach 100% while residual access persists. Scope determination must rely on **application inventory and identity–account mappings**.

### Service, bot, and workload identities

Deprovisioning also applies when a workload is decommissioned, a service is retired, a service account changes owner, or credentials are rotated. Beyond locking accounts, you may need to revoke service principals, tokens, certificates, API keys, secrets, and cloud roles under least privilege. Each non-human identity needs an accountable owner and an end-of-lifecycle process.

Ensure revoking old permissions does not break active services: verify dependencies, schedule safe credential cutovers, and apply risk-based deadlines. Do not use a service lacking an owner as an excuse to silently drop the obligation from the denominator.

## 6. Measurement workflow and completion evidence

An operational data flow can be described as follows:

```mermaid
flowchart TD
    A[HRIS / partner source / workload registry] --> B[Detect JML event or expiration]
    B --> C[Reconcile identity and account/permission inventory]
    C --> D[Create revocation obligation and versioned deadline]
    D --> E[IdP / RBAC-ABAC / SSO]
    E --> F[SCIM / API / target application handling]
    F --> G{All mandatory conditions verified?}
    G -->|No| H[Retry / escalation / residual investigation]
    H --> F
    G -->|Yes| I[Record verified_at and evidence]
    D --> J[(SLA event and snapshot store)]
    I --> J
    J --> K[On-time / overdue / audit dashboard]
```

In practice, **IdP locking**, **session/token revocation**, **entitlement removal**, and **application account locking** can occur in parallel. The diagram illustrates the business flow and does not force steps to run sequentially. The system should determine the required steps for each target type prior to execution.

Recommended fields per obligation:

| Field | Purpose |
|---|---|
| `obligation_id`, `case_id`, `identity_id` | Prevent double counting, group obligations belonging to the same JML case |
| `case_kind`, `identity_type` | Classify Mover/Leaver/expiry and human/service/workload |
| `target_system`, `account_id`, `entitlement_id`, `action` | Trace exact permission or account to revoke |
| `effective_at`, `received_at`, `due_at` | Analyze source latency, deadline, and processing duration |
| `sla_policy_id`, `sla_version`, `risk_tier` | Reproduce deadline rules and examine risk tiers |
| `verification_method`, `verified_at`, `evidence_ref` | Audit trail verifying state at the target application |
| `state`, `exception_code`, `exception_approved_by` | Manage status, authorized exceptions, exclusion reasons |
| `owner_team`, `correlation_id` | Coordinate error handling and cross-system event lookup |

**Verification evidence** can be a readback result showing `active=false` on the target account, absence of group membership, revoked credentials, or an authorized technical check per the system's contract. Depending on application capabilities, it is not always guaranteed that all issued access tokens are blocked immediately: self-contained tokens may remain valid until expiration if the relying party does not support status/revocation checks. In that case, completion criteria and residual risk must clearly reflect system capabilities while prioritizing real blocking measures if the SLA demands them.

Keep events **time-immutable**, including failed attempts and retries. Deduplicate HRIS/SCIM events, detect lost requests, synchronize clocks, and restrict access to logs containing personal data. Audit evidence is retained per policy and separated from deleted identity records so incident handling trails are not lost.

## 7. SQL: calculating the rate by due obligations

Suppose there is a PostgreSQL table `iam_deprovision_obligation_snapshot`, where each row is **one unique obligation at one `snapshot_at`**. Columns include:

- `obligation_id`, `case_kind`, `snapshot_at`, `due_at`, `verified_at`.
- `eligible_for_sla` is a policy-determined flag backed by evidence, not modifiable once overdue.
- `verified_at` is populated only when mandatory checks complete with target-system trail.

Example aggregating obligations with **deadlines in November 2026** and **due on or before 14:00 on November 23, 2026, Vietnam time**:

```sql
WITH due_obligations AS (
    SELECT
        obligation_id,
        case_kind,
        snapshot_at,
        due_at,
        verified_at
    FROM iam_deprovision_obligation_snapshot
    WHERE snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
      AND eligible_for_sla = TRUE
      AND due_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND due_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND due_at <= snapshot_at
),
classified AS (
    SELECT
        case_kind,
        COUNT(*) AS due_count,
        COUNT(*) FILTER (
            WHERE verified_at IS NOT NULL
              AND verified_at <= due_at
        ) AS on_time_count,
        COUNT(*) FILTER (
            WHERE verified_at > due_at
              AND verified_at <= snapshot_at
        ) AS late_completed_count,
        COUNT(*) FILTER (
            WHERE verified_at IS NULL
               OR verified_at > snapshot_at
        ) AS overdue_open_count
    FROM due_obligations
    GROUP BY case_kind
)
SELECT
    case_kind,
    due_count,
    on_time_count,
    late_completed_count,
    overdue_open_count,
    ROUND(
        100.0 * on_time_count / NULLIF(due_count, 0),
        2
    ) AS on_time_rate_pct
FROM classified
ORDER BY case_kind;
```

**Assumptions to uphold:** the snapshot table must be a consistent **as-of** snapshot at the reporting timestamp. With only a current-state table, re-querying past months may use `verified_at` or exclusion rules altered after cutoff. For historical reconciliation, build snapshots from event logs (including valid changes to deadlines, exclusions, and evidence) or save periodic snapshots.

The query above includes overdue open cases in the denominator and treats late completions as late. When a **JML-case-level** rate is desired, group all mandatory obligations of each `case_id` and conclude the case is on time only if **all** items are on time; do not arbitrarily count `DISTINCT case_id` over completed obligations, as that omits late items within the same case.

## 8. Data quality checks and avoiding phantom KPIs

The reliability of the rate depends heavily on reconciling source data with actual access permissions.

| Check | Anomaly sign | Remediation |
|---|---|---|
| Leaver event in HRIS without corresponding obligation | Missed cases, artificially high KPI | Reconcile HRIS against identity inventory and deprovision plans |
| Target application account not mapped to canonical identity | Permissions may be missed on Leaver | Investigate owners, local accounts, shared accounts, and exceptions |
| IdP disabled yet target account still active | SCIM error/lag or alternate login path | Verify each target and remediate residual access |
| `verified_at` precedes task dispatch time without explanation | Clock skew, manual data entry, or wrong event mapping | Check time sync, evidence source, and timestamps |
| Duplicate `obligation_id` in same snapshot | Double counting after retries or imports | Enforce unique key constraints and idempotency |
| `due_at` modified without history | SLA adjusted after becoming late | Record initial deadline, policy version, and approvals |
| Obligation count drops unexpectedly after an integration | Targets may have been lost from inventory | Reconcile CMDB, application catalog, and actual accounts |
| Many obligations have `verified_at` matching ticket close time | Administrative time may be used as evidence | Require target system state verification events |

Do not look solely at **total on-time obligations**. One delayed high-privilege account revocation can create greater risk than many low-tier obligations. Break down by **risk tier, account type, system, and verification method**, while keeping one consistent KPI definition per group.

Separately track cases where the identity is locked yet **old tokens remain valid**, local accounts independent of SSO, inherited cloud permissions, shared secrets, and third-party links. These are common sources of **residual access** that a dashboard relying solely on IdP state will miss.

## 9. Combining on-time rate with other operational metrics

A single on-time rate does not reveal the **severity** or **root cause** of late cases. Display alongside:

| Metric | Governance question |
|---|---|
| **Overdue-open count** | How many obligations are overdue and not yet verified complete? |
| **Time to revoke (p50/p95)** | How long does it take from SLA start to verified revocation? |
| **Late exposure duration** | How long do late obligations persist past the deadline until access is blocked? |
| **Coverage of required targets** | How many inventory accounts/entitlements are included in deprovisioning scope? |
| **Identity–account mapping coverage** | How many accounts are mapped to an accountable identity/owner? |
| **Privileged access revocation on-time** | How timely is administrative/privileged access revoked? |
| **SCIM/API failures and retries** | Which connectors cause delays or lack evidence? |
| **Unverified completion count** | How many tasks self-report success yet lack target system verification? |

Percentiles computed only on completed obligations can hide groups stuck open for a long time. Therefore, display **overdue-open counts** and their delays instead of publishing p95 in isolation.

**SLA** is the processing commitment per obligation type; **SLO** is an aggregate target, e.g., *"at least 98% of standard revocation obligations due in the month are verified on time."* The 98% figure is illustrative only; high-tier obligations may require stricter targets and windows per risk assessment.

If there are 200 eligible due obligations in the period and SLO = 98%, at most **4 obligations** may be late to still meet the threshold. Yet meeting the overall rate does not mean one late privileged-permission obligation is acceptable; high-risk obligations require separate alerting and escalation mechanisms.

Alerts should trigger when obligations approach due time without evidence, when overdue, when IdP and target application states mismatch, or when sensitive permission deprovisioning fails. Each alert should carry `obligation_id`, owner, deadline, target system, verification status, and authorized log links.

## 10. Common mistakes

1. **Counting only completed obligations:** ignores overdue open obligations, artificially inflating the rate.
2. **Using SCIM command dispatch time as completion:** the final result on the target system may not yet be applied or permissions may remain usable.
3. **Treating IdP lock as complete deprovisioning:** local accounts, old sessions, refresh tokens, or independent credentials can still work.
4. **Switching denominators from Leaver cases to accounts without stating it:** breaks period-to-period comparability.
5. **Arbitrarily excluding hard or manual cases:** hides legacy applications that pose high risk.
6. **Ignoring Movers:** accounts remain valid yet old permissions may no longer fit, causing privilege creep.
7. **Omitting non-human identities:** old service accounts, workloads, API keys, and certificates continue to exist.
8. **Adjusting deadlines after breaching:** destroys the meaning of commitments and audit trails.
9. **Treating data deletion as the revocation goal:** can violate retention policies or destroy needed evidence.
10. **Looking only at the overall rate:** a handful of late privileged revocations still pose severe risk despite a high aggregate KPI.

## 11. Self-check exercises

**Scenario 1.** There are 60 due obligations: 42 verified on time, 8 verified late, and 10 still unfinished. What is the on-time deprovisioning rate?

**Answer:** `42 / (42 + 8 + 10) × 100% = 70%`. The ten overdue open obligations remain in the denominator.

**Scenario 2.** A Leaver case has three mandatory targets. The IdP and CRM were disabled on time, but permissions on a legacy app were late. What is the obligation-level rate? Is the Leaver case on time?

**Answer:** If each target is an obligation in the same period, the rate is `2/3 ≈ 66.67%`. The overall case is **not on time** because a mandatory item was late.

**Scenario 3.** The IdP returns `disabled` at 17:55, but the application had issued a token valid until 18:30 and does not check token status on incoming requests. The access-blocking deadline is 18:00. Can all permissions be automatically marked as revoked on time?

**Answer:** **No.** You must check the revocation criteria applicable to the application and token usability. If token-based access is still accepted, there is insufficient evidence that access capability terminated before the deadline.

**Scenario 4.** A user transfers departments; new permissions are granted on time, while old permissions in a reporting system remain. Which KPI should reflect the problem?

**Answer:** **On-time deprovisioning for old permissions** and residual access metrics. Provisioning new permissions is a separate commitment and does not substitute for revocation verification.

**Scenario 5.** A service account is removed from an application, yet its API key remains usable. Can the obligation "revoke all access of the service account" be counted as complete?

**Answer:** **No**, if revoking the API key is a mandatory condition of the obligation. Credential disablement must be verified, an owner identified, and the committed deadline tracked.

## Key takeaways

**On-time deprovisioning rate** equals **eligible due revocation obligations verified complete on time divided by total eligible due obligations**. Accurate measurement requires locking down counting units, event sources, deadlines, acceptance criteria, state history, and tracking **overdue open** cases. In the IAM Lifecycle, the KPI must cover Movers, Leavers, external users, and service identities; reconcile IdP/SSO/SCIM with actual permissions in target applications; and combine RBAC/ABAC, audits, and **residual access** metrics to uncover permissions that should have been revoked yet persist.
