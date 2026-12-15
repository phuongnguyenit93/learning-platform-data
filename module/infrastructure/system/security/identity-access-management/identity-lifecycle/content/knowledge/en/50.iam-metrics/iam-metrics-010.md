# IAM Risk Trends: Measuring Changes Over Time and Prioritizing Action

**IAM risk trends** track the **severity, frequency, and duration of risky access states** across multiple points in time, rather than looking at a single number on a reporting date. The goal is to recognize whether risk is rising or falling, which systems or identity groups are affected, whether changes reflect substance or merely data collection methods, and which measures should be prioritized.

Within the **IAM metrics** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, risk data must be understood within the **Joiner–Mover–Leaver (JML) identity lifecycle**: identity verification, account creation, permission grants, role changes, reviews, revocation, and access termination. Signals may come from the **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **System for Cross-domain Identity Management (SCIM)**, **RBAC/ABAC** policies, target applications, local accounts, service accounts, and audit logs.

This lesson guides defining risk metric groups, standardizing counts, constructing time series, comparing with proper denominators and coverage, finding root causes of changes, using SQL to aggregate trends, and turning results into actions that reduce **residual access**.

## 1. Why examine trends instead of a single snapshot?

A dashboard showing **35 orphan accounts** at month-end is insufficient to tell whether things are good or bad:

- Did last month have 70 or only 10 orphan accounts?
- Is the total managed account count 2,000 or 200,000?
- Did inventorying just add legacy applications?
- Are detected accounts **confirmed orphans** or merely **not yet mapped to an owner**?
- How many accounts hold admin permissions, active tokens, or are past revocation deadlines?
- Did issues remediated this month reappear the next month?

**Risk trends** place those questions on a timeline. They help distinguish **risk stock** (existing excessive permissions), **new inflow** (newly detected cases), and **outflow** (cases revoked or remediated with evidence).

For example, 20 excessive permissions were remediated during the month yet 30 new ones arose. Without scope or classification changes, stock may **increase by 10**; a report stating only "20 permissions remediated" creates a false impression.

Remember that **risk indicator metrics do not equate to incident probability**. A high orphan account rate signals weak lifecycle controls, yet does not prove an account was exploited. Anomalous login events also do not automatically indicate a successful compromise.

## 2. Map of risk categories in the IAM lifecycle

Risk sources to monitor are not limited to human users. A sound program covers **human identities**, **non-human identities (NHIs)**, third-party users, privileged access, and actual access capabilities at target applications.

| Risk category | Signals to track | Lifecycle connection |
|---|---|---|
| **Poorly governed identities** | Duplicate identities, conflicting subject sources, accounts lacking owners | Joiner, contract conversions, IdP sync |
| **Orphan accounts** | Accessible accounts confirmed to lack valid owners/subjects | Joiner mapping errors, Mover system switches, missed Leavers |
| **Excessive permissions and privilege creep** | Entitlements exceeding roles, old permissions persisting after Mover, overly broad admin grants | Joiner and Mover; RBAC/ABAC |
| **Late or incomplete revocation** | Overdue Leavers not disabled; tokens, sessions, local accounts still accessible | Mover and Leaver; deprovisioning |
| **Incomplete access reviews** | Unreviewed permissions, reviewers lacking authority, unexecuted revoke decisions | Periodic or event-driven audits |
| **Standing privileges** | Direct admins, permissions without expiration, ungoverned break-glass accounts | PAM, Just-in-Time, emergency access |
| **Service/workload accounts** | Ownerless service accounts, long-lived API keys, overly broad cloud roles | NHI lifecycle, credential rotation |
| **Third-party users** | Expired sponsors, ended contracts with accounts still active | Contractor and guest Joiner/Leaver |
| **IAM integration failures** | SCIM errors, IdP–app state drift, missing inventory data | All JML phases |
| **Access abuse signals** | Anomalous logins, out-of-band permission changes, unusual sensitive-access usage | Authentication and access monitoring |

Do not blend all signals into a single "composite risk score" before normalizing, analyzing impact, and approving a weighting policy. One orphan account with production backup-deletion rights can matter more than dozens of read-only accounts in test environments.

## 3. Define each metric precisely before plotting charts

**Consistent definitions** are the first requirement for comparing trends. For example, "excessive permissions" counted per role this month and per effective permission next month cannot be compared directly.

Reference KPI suite:

| KPI | Counting unit and numerator | Denominator / interpretation | Desired trend |
|---|---|---|---|
| **Confirmed orphan accounts** | **Unique** accessible accounts confirmed lacking a valid owner | Total in-scope accessible accounts; report absolute counts too | Down |
| **Confirmed excessive permissions** | Confirmed effective permissions exceeding authorized baseline | **Assessed** effective permissions; include assessment coverage | Down |
| **Residual access after Leaver** | Accounts/permissions still accessible past required revocation time | Can measure rate over **due** Leaver obligations; keep unit fixed | Down |
| **On-time deprovisioning rate** | Due revocation obligations verified complete without delay | Total eligible due obligations, **including overdue open** | Up |
| **On-time provisioning rate** | Requests granted right permissions on or before deadline | Total eligible due requests, including overdue open | Up |
| **Access review completion** | Review items with valid final decisions | Items in frozen campaign scope | Up |
| **Access review coverage** | Mandatory review subjects/items included in valid reviews | All entities required by policy to be reviewed | Up |
| **Remediation overdue count** | Confirmed risk cases past due without remediation evidence | Absolute count by risk tier and system; can add rate over due cases | Down |
| **Privileged standing access count** | Accounts/identities holding standing privileges in scope | Classify authorized permissions, exceptions, resource types | Down where unnecessary |
| **NHIs without valid owner** | Active NHIs lacking a valid owner | Total inventoried active NHIs | Down |
| **Connector reconciliation mismatch** | Target accounts/permissions mismatching expected state after sync window | Total accounts/permissions subject to reconciliation | Down |

**Getting the counting unit right matters far more than decimal places.** One identity can have five accounts, one account can have multiple roles, and one entitlement can be granted via two groups. Organizations must publish whether they count **identities**, **accounts**, **effective permissions**, **grant paths**, or **obligations**.

Speed metrics like **p50/p95 provisioning time**, **p50/p95 revocation time**, and **overdue backlog age** should sit alongside on-time rates. Taking percentiles solely of completed requests omits cases stuck open too long.

### Distinguishing control outcomes from leading signals

- **Leading indicators:** inventory coverage, owner completeness, SCIM sync latency, on-time access review rate, expiring exceptions count. These warn of conditions likely to create risk.
- **Lagging indicators:** permissions still effective after Leaver, confirmed excessive privileges, invalid-account usage incidents, overdue obligations causing exposure. These show consequences or states that have already materialized.

Both groups should be viewed together. Rising access review completion rates do not guarantee residual access drops if "Revoke" decisions are not executed by SCIM/applications.

## 4. Denominators, coverage, and classification: three major sources of distortion

### 4.1. Absolute counts can rise even as rates fall

Total accounts grow as the organization expands, even while controls improve. Comparing **orphan counts** without denominators easily misleads conclusions.

Example:

| Period | Accessible accounts | Confirmed orphans | Orphan rate |
|---|---:|---:|---:|
| July | 4,000 | 48 | 1.20% |
| August | 4,200 | 42 | 1.00% |
| September | 4,500 | 36 | 0.80% |

Absolute count fell from 48 to 36; the rate also fell from 1.20% to 0.80%. The rate drop from July to September is **0.40 percentage points**, not a "0.40% drop" in relative terms. The relative decrease in the rate is \((0.80-1.20)/1.20 \times 100\% \approx -33.33\%\).

### 4.2. Rising coverage can increase detection counts

Suppose in July the system inventoried only 60% of mandatory apps and detected 20 orphan accounts; in August coverage rose to 95% and detected 45. **You cannot conclude actual risk more than doubled.** August may simply have surfaced pre-existing accounts previously missed.

Distinguish:

- **Discovery coverage:** percentage of in-scope systems/accounts actually inventoried.
- **Assessment coverage:** percentage of collected accounts/permissions assessed with sufficient evidence.
- **Data freshness:** elapsed time from last collection/reconciliation to reporting time.
- **Unknown/pending:** entities whose subject, permissions, or owner are not yet verified.

**Do not treat pending as safe, nor automatically label all pending items as confirmed violations.** Low confirmed counts alongside a huge unassessed backlog is a situation requiring action, not a sign of low risk.

### 4.3. Policy changes can break the time series

If between two periods the organization changes the definition of *privileged access*, alters ABAC calculation, modifies exception rules, or adds a tenant, the time series can exhibit a **methodology break**.

Store `metric_definition_version`, system catalog, scope, classification rules, and effective dates. When significant changes occur, recompute history with the new rules from raw data or plot two annotated series. Never connect values sharing a name yet differing in meaning and interpret them as a continuous trend.

## 5. Data architecture for measuring IAM trends

To detect risk over time, link lifecycle events and permissions in actual applications, not only IdP accounts.

```mermaid
flowchart TD
    A[HRIS / partners / service inventory] --> E[Normalize identity, owner, and JML state]
    B[IdP / SSO / federation] --> E
    C[SCIM / API / provisioning and revocation logs] --> F[Normalize accounts, targets, and events]
    D[Target apps / cloud / local accounts] --> F
    G[RBAC / ABAC / access reviews / exceptions] --> H[Resolve effective permissions and access basis]
    E --> I[Reconcile identity-account-permission]
    F --> I
    H --> I
    I --> J[Classify risk, owner, severity, and evidence]
    J --> K[(Immutable event log + as-of snapshots)]
    K --> L[Time series by unit, period, and segment]
    L --> M[Dashboards, alerts, root cause, and remediation]
    M --> N[Verify revocation / privilege reduction at target]
    N --> K
```

This flow is only a logical diagram; many steps may run asynchronously. With SCIM/APIs, a success response sometimes indicates only that the system **accepted the command**, not that target permissions changed. Measuring remaining risk requires **readback or verifying effective permissions** at the target system.

### Events, snapshots, and state

Three data layers serve different roles:

| Layer | Contents | Question answered |
|---|---|---|
| **Event log** | Joiner, Mover, Leaver events, grant/revoke requests, access review decisions, connector retries, permission verifications | What happened and when? |
| **Snapshot state** | Account, entitlement, owner, exception, deadline, and risk-tier states **at time \(t\)** | How much risk exists on cutoff date? |
| **Metric fact / time series** | Computed values by period, segment, definition, denominator, coverage | How do trends move across months/quarters and which segments shift? |

**Do not mix events and states.** An orphan account existing across 30 days may appear in 30 daily snapshots yet is still **one account** in the month-end snapshot. A connector retrying five times does not create five obligations. Conversely, when measuring *risk exposure days*, 30 days of existence is exactly what must be summed. Every KPI must publish **time unit and observation unit**.

### Minimum data fields

A periodic KPI record should store:

| Field | Meaning |
|---|---|
| `metric_code`, `metric_definition_version` | Metric name and formula/scope version |
| `period_start`, `period_end`, `snapshot_at` | Reporting interval and cutoff timestamp |
| `unit_type`, `segment_key` | Account, permission, obligation, review item; sliced by tenant, app, risk tier, etc. |
| `numerator`, `denominator`, `value` | Numerator, denominator, computed ratio or absolute count |
| `discovery_coverage_pct`, `assessment_coverage_pct` | Discovery coverage quality and assessed share |
| `source_count`, `source_freshness_at` | Data completeness and freshness |
| `risk_tier`, `policy_version`, `scope_version` | Context, risk tier, and comparability conditions |
| `generated_at`, `data_cutoff_at`, `quality_status` | Processing run, event cutoff, and validation status |
| `evidence_ref`, `owner_team` | Evidence traceability and accountable team |

Store timestamps in UTC or with offsets, plus the time zone used when rendering periods. For due-date cohorts, use **inclusive start, exclusive end** boundaries to prevent counting one obligation in two months.

## 6. Formulas for tracking changes and risk-reduction velocity

Suppose \(X_t\) is the value of the same KPI, same unit, same definition, in period \(t\).

**Absolute change:**

\[
\Delta_t = X_t-X_{t-1}
\]

**Relative change (%):**

\[
\text{Relative change}_t =
\frac{X_t-X_{t-1}}{X_{t-1}}\times100\%
\]

If \(X_{t-1}=0\), **do not compute percentage change** by dividing by 0; report "N/A / newly emerged" and state the absolute number.

For a **percentage rate**, distinguish:

- **Percentage points (pp):** this month's rate minus last month's rate.
- **Relative percentage change:** rate difference divided by prior rate.

For instance, on-time deprovisioning rising from **92% to 97%** is a **5 percentage point** increase, equivalent to a relative increase of roughly **5.43%** over 92%. Rising on-time rates are typically good; using the same formula, rising excessive permission counts are bad. Attach a **good/bad direction** to every metric rather than coloring purely by `+` or `-` signs.

### Moving averages to smooth noise

For monthly fluctuating metrics, a **3-month moving average** can depict a smoother trend:

\[
MA_3(t)=\frac{X_t+X_{t-1}+X_{t-2}}{3}
\]

Use only with sufficient data, identical rules, and comparable periods; never treat moving averages as a complete replacement for raw data. When publishing, state the calculation window and how missing-data periods are handled.

For admin privileges or high-risk Leaver accounts, **a single severe threshold breach still demands action**, even if the system-wide moving average looks good.

### Inflow, outflow, and risk stock

If the same **unique case** type is recorded consistently with no scope changes:

\[
B_{\mathrm{end}} =
B_{\mathrm{start}}+N_{\mathrm{new}}-N_{\mathrm{remediated}}
\]

Where \(B\) is the unresolved risk backlog. This formula holds accurately only if **newly opened**, **verified closed**, **reopened**, and **reclassified** events are handled consistently.

For example, starting the month with 60 overdue cases, 25 new cases arise, 30 cases are verified remediated, and no exceptions/adjustments occur: month-end leaves **55 cases**. Remediated cases (30) exceed new cases (25), so backlog shrinks by 5. If stock fails to balance, investigate missing-source cases, key collisions, scope shifts, or reclassifications.

## 7. Analyzing an example: multiple metrics yielding different conclusions

Suppose an organization tracks three consecutive months with **relatively stable definitions and coverage**:

| Metric | July | August | September | Interpretation |
|---|---:|---:|---:|---|
| Active in-scope accounts | 4,000 | 4,200 | 4,500 | System scale grew |
| Confirmed orphans | 48 | 42 | 36 | Decreased in count |
| Orphan rate | 1.20% | 1.00% | 0.80% | Decreased steadily |
| Access review coverage | 80% | 90% | 95% | Better scope control |
| On-time deprovisioning | 92% | 95% | 97% | On-time revocation rose |
| Completed revocation p95 time (minutes) | 60 | 42 | 35 | Slow tail appears improved |
| Residual-access-after-Leaver open at month-end | 12 | 11 | 14 | **Rebounded** in September |
| NHIs without valid owner | 3 | 5 | 9 | **Worsening trend** |

Overall, **several controls are improving**: orphan accounts fell, review coverage rose, and on-time deprovisioning rose. However, **14 residual-access-after-Leaver cases** and **9 ownerless NHIs** in September are signals requiring investigation; one cannot conclude overall IAM risk decreased.

In particular, revocation p95 considers only **completed** cases. If open cases rise, falling p95 may simply reflect easy cases finishing while hard ones wait. Reconcile against **backlog age, remaining effective permissions, and risk level**.

### A hypothesis to test

Suppose in September the organization integrated new SaaS apps and SCIM automation. Integration may have helped **SCIM-supported targets finish faster**, while open Leavers clustered in legacy apps lacking APIs. Ownerless NHIs may also stem from newly created workloads before the service inventory updated.

This is only a **hypothesis**, not a conclusion from the data table. Inspect logs, target lists, scope changes, on-call windows, owner groups, and evidence of permissions still remaining effective.

### Why not build a single composite score right away?

Suppose good metrics are allowed to offset bad metrics via arbitrary +/- points. A good review rate could "compensate" for an ownerless production API key still active after its workload was abandoned. In governance, certain severe signals must act as **independent alert conditions**, never masked by an average.

Build a *composite IAM risk score* only once the organization defines **risk model, weights, evidence sources, normalization method, missing-data handling, and escalation thresholds**. Explicitly disclose that a score is a **prioritization** tool, not a statistically calibrated incident probability.

## 8. PostgreSQL SQL: from KPI snapshots to monthly trends

Suppose there is an `iam_risk_monthly_fact` table where each row represents a unique **metric, segment, month, and definition version**. Illustrative fields:

- `month_start` (DATE, first day of month), `metric_code`, `segment_key`.
- `metric_definition_version`, `numerator`, `denominator`.
- `discovery_coverage_pct`, `quality_status`.
- `denominator` normalized per metric, never mixing accounts with obligations.
- Example rate metrics: `orphan_account_rate`, `excess_permission_rate`, `on_time_deprovision_rate`.

The query pulls **July–September 2026**, computes rates, **percentage point** differences, relative changes, and moving averages. It compares only months sharing **the same definition version** and a consistent segment:

```sql
WITH monthly AS (
    SELECT
        month_start,
        metric_code,
        segment_key,
        metric_definition_version,
        numerator,
        denominator,
        discovery_coverage_pct,
        ROUND(
            100.0 * numerator / NULLIF(denominator, 0), 4
        ) AS rate_pct
    FROM iam_risk_monthly_fact
    WHERE month_start >= DATE '2026-07-01'
      AND month_start <  DATE '2026-10-01'
      AND quality_status = 'validated'
      AND metric_definition_version = 'v1'
      AND segment_key = 'all-in-scope'
      AND metric_code IN (
          'orphan_account_rate',
          'excess_permission_rate',
          'on_time_deprovision_rate'
      )
),
trend AS (
    SELECT
        *,
        LAG(rate_pct) OVER (
            PARTITION BY metric_code, segment_key, metric_definition_version
            ORDER BY month_start
        ) AS previous_rate_pct,
        LAG(discovery_coverage_pct) OVER (
            PARTITION BY metric_code, segment_key, metric_definition_version
            ORDER BY month_start
        ) AS previous_coverage_pct,
        AVG(rate_pct) OVER (
            PARTITION BY metric_code, segment_key, metric_definition_version
            ORDER BY month_start
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS moving_avg_pct
    FROM monthly
)
SELECT
    month_start,
    metric_code,
    numerator,
    denominator,
    rate_pct,
    previous_rate_pct,
    ROUND(rate_pct - previous_rate_pct, 4)
        AS change_percentage_points,
    ROUND(
        100.0 * (rate_pct - previous_rate_pct)
        / NULLIF(previous_rate_pct, 0), 2
    ) AS relative_change_pct,
    ROUND(moving_avg_pct, 4) AS moving_avg_pct,
    discovery_coverage_pct,
    previous_coverage_pct
FROM trend
ORDER BY metric_code, month_start;
```

**Notes when applying:**

1. `LAG` compares against **the previous row present in the table**, not necessarily the **calendar previous month** if a month's data is missing. To detect missing months, generate a canonical month calendar, left-join, and mark `missing data` rather than blindly comparing consecutive rows.
2. `moving_avg_pct` in month one uses only one value, and month two uses two; if the goal is a **true 3-month MA3**, suppress the value until three valid observations exist.
3. `on_time_deprovision_rate` has a good direction of **up**, whereas `orphan_account_rate` and `excess_permission_rate` have a good direction of **down**. You cannot use one condition `rate_pct > previous_rate_pct` to flag good/bad for all metrics.
4. Change rates can be misleading when `denominator` shifts sharply or discovery coverage is low. Dashboards must display **numerator, denominator, coverage, and quality_status** beside trend lines.
5. Compute from validated fact tables. **Aggregation SQL does not replace verifying** orphan accounts, effective permissions, or target revocation evidence.

### From logs to snapshots: why preserve historical data?

If July's dashboard is recomputed in November using only a *current* account table, accounts revoked in August vanish from July's picture. Historical numbers change due to present information, not because July was actually different.

Reliable approaches:

- Store immutable snapshots at cutoff times alongside **metric definitions, scope, sources, and evidence**; or
- Reconstruct *as-of* state from versioned event logs, using events effective at the point in time being reproduced.

Late-arriving data may require **backfills**. When adjusting historical figures due to missing sources or misclassification, record publication versions and correction rationales; never silently edit an audit dashboard.

## 9. Measuring risk by exposure duration, not only counts

An invalid permission existing for 3 minutes has different operational significance from one persisting for 30 days. Hence, alongside **snapshot counts**, measure **exposure duration**.

For risk case \(i\):

- `risk_started_at`: time the permission became invalid or exposure started per definition.
- `risk_ended_at`: time verification confirmed invalid access capability was removed.
- `snapshot_at`: cutoff milestone for still-open cases.

Observed exposure duration:

\[
D_i =
\begin{cases}
t_{\mathrm{ended},i}-t_{\mathrm{started},i},
 & \text{if ended and verified};\\
t_{\mathrm{snapshot}}-t_{\mathrm{started},i},
 & \text{if still open}.
\end{cases}
\]

This is **observed exposure duration or time to verification** depending on timestamp quality. If `risk_started_at` is only detection time rather than when the risk actually arose, the measure will be **shorter than true potential duration**; state this explicitly.

To measure **account-days of exposure** in a month, integrate daily risky account counts or sum each account's **duration intersecting the month** divided by 24 hours. Never assign a case's entire lifecycle duration solely to the month it closed.

For example, an orphan account existing from July 28 to August 4 (assuming access blocked right at 00:00 August 4 UTC+7) contributes **4 days** to July (28, 29, 30, 31) and **3 days** to August (1, 2, 3). This measurement helps determine whether risk stock is turning over quickly or lingering across periods.

Notably, if access-blocking events are logged late relative to actual effect, store **when access became unusable** separately from **when verified**. Never backdate based on sent SCIM commands without target evidence.

## 10. Analyzing by JML stage and system

### Joiner: preventing risk from provisioning time

Signals to watch:

- Admin rights granted by default instead of least-privilege roles.
- Accounts created before verifying identity/employment relationship.
- Duplicate accounts created from faulty SCIM `externalId` or source identity mapping.
- MFA/SSO conditions not enforced for sensitive permissions.
- Onboarding exceptions lacking expiration dates.

An upward trend in **on-time provisioning** is insufficient if **newly arising excessive permissions** also rise. Evaluate speed alongside **correct-permission rate**; reconcile RBAC/ABAC at target systems.

### Mover: preventing privilege creep over time

A person transferring roles may receive new entitlements while keeping old-role permissions. Trend signals include:

- Share of Movers with at least one old permission still effective past deadline.
- Newly arisen excessive permissions originating from Mover events.
- Age of old permissions overdue for revocation.
- Number of **Segregation of Duties (SoD)** conflicts after role transfers.

**Example:** A Mover from Procurement to Audit gains new rights to review purchase orders, yet vendor-creation rights from the old department remain effective. If such cases rise across three months, investigate role mappings, apps lacking automated revocation, and handover exception workflows.

### Leaver: measuring blocking speed and residual access

Leaver events require a reliable **effective-timestamp source** and corresponding revocation rules. Track:

- On-time deprovisioning rate over **due obligations**.
- Number of accounts/entitlements still accessible past deadline.
- p50/p95 time from required revocation milestone to verification evidence.
- Cases where IdP is disabled yet target account stays active or tokens remain accepted by the app.

**Do not assume IdP disabled = safe Leaver.** SSO may block new logins while unexpired self-contained tokens, local accounts, or API keys work independently. Base conclusions on actual access capability at target systems.

### Service accounts and partners

For NHIs, trend ownerless service principals, secrets lacking rotation policies, wildcard cloud permissions, and decommissioned workloads with still-valid credentials. Service account creation may be fast via automation, yet **lacking an owner** undermines revocation when the service ends.

For partners/guests, valid basis rests on contracts, sponsors, and access expiration. "Users still active after contract expiration" should be separated from "guests lacking mapped employee IDs," since guests do not necessarily have employee-style HRIS records.

## 11. Root-cause analysis of fluctuations: never confuse correlation with causation

When a risk metric rises, examine the **mechanism of change** before claiming processes degraded.

| Dashboard symptom | Plausible hypotheses | Evidence to inspect |
|---|---|---|
| Orphan account count spikes | Apps added to inventory; connector created duplicate accounts; owner genuinely lost | Scanned source counts, mappings, `account_key`, deployment schedules |
| Excessive permissions rise after bulk Mover | Old-role removal failed or baseline rules changed | HRIS Mover events, effective permissions, RBAC/ABAC versions |
| On-time deprovisioning rises while residual access also rises | Easy cases close fast while legacy cases stay open; coverage expanded | Target breakdowns, overdue backlog, token/local account data |
| Revocation p95 drops sharply | Automation worked or slow cases remain unclosed | Sample counts, open age, target verification results |
| Access review completion = 100% | Good process or reviewers bulk-selected Retain without inspecting | Coverage, decision distribution, QA sampling, remediation |
| NHIs without owner rise | New workloads created, service registry slow to update | CI/CD, cloud IAM, owner registry, workload creation timestamps |
| Anomalous SSO events spike | Access abuse or new detection rule, log source change | Rule versions, traffic volume, false positives, incident verification |
| Violations drop to 0 when source goes silent | Collector/connector broke, no new events arriving | Data freshness, heartbeats, count of reporting systems/tenants |

Useful techniques:

1. **Compare by segment:** tenant, target app, identity type, privileged access, business unit, risk tier, and connector.
2. **Annotate system change timestamps:** IdP rollouts, SCIM deployments, RBAC policy updates, migration projects, detection rule edits.
3. **Reconcile sample populations:** identity/account counts, due request counts, review item counts, and coverage.
4. **Track cohorts:** e.g., Leavers effective in the month or Movers past deadline, rather than mixing tickets opened in a month with tickets closed in that month.
5. **Audit real event chains:** sample cases and inspect target system states and evidence to verify dashboards.

To establish that a change **caused** risk reduction, compare affected and unaffected groups under comparable conditions, control confounding variables, or run monitored pilots. A downward trend line after installing SCIM **does not by itself prove** all reductions came from SCIM.

## 12. Dashboards, alerting, and IAM program governance

An operational and audit dashboard should have four layers.

**Overview layer:** risky accounts/permissions at snapshot, in-scope ratios, on-time metrics, data source health, and cutoff timestamp. Every metric card must state **definition, unit, good/bad direction, and policy version**.

**Trend layer:** daily/weekly/monthly charts under identical definitions, showing absolute counts and rates, coverage, sample sizes, and system change markers. Flag missing-data months instead of drawing unbroken lines as if nothing happened.

**Diagnostic layer:** filter by JML, application, tenant, identity type, owner, admin privilege, credential type, connector, and risk tier. Allow inspecting open backlog, reopened cases, and recurring excessive permissions separately.

**Action layer:** case owner, deadline, risk level, remediation status, case-closure evidence, escalation tasks, and next reconciliation date.

### Thresholds and alerts

Alerts can be based on:

- **Absolute thresholds:** one Leaver case holding privileged access past deadline may warrant a critical alert.
- **Rate thresholds:** ownerless NHI rate or assessed excessive-permission rate exceeding internal targets.
- **Trend deviations:** consecutive multi-period increases or abnormal spikes against baselines at equal coverage.
- **Data quality:** connectors stop sending data, snapshots stale, many permissions unclassifiable, SLA timestamps missing.

Thresholds, sampling intervals, and priorities must stem from actual risk assessments; there is no universal 95% or 99% figure fitting every IAM metric. Never use trend alerts as a substitute for acting on a verified critical incident.

### Accountability and auditing

- **IAM/Security** owns definitions, policies, risk interpretation, and quality controls.
- **HR/Partners** own JML source events and effective timestamps.
- **Application/data owners** verify access basis, effective permissions, and remediation.
- **Service owners** are accountable for NHIs, credentials, and dependencies.
- **Operations/connector teams** handle SCIM/API latency, sync errors, and target state reconciliation.
- **Auditors** use snapshots, event logs, definition changes, and inspection evidence to reproduce conclusions.

Details on identities, entitlements, access paths, and privileged rights can be sensitive. Aggregate dashboards should minimize personal data; drill-downs to cases and logs need **RBAC/ABAC**, access logging, and retention policies. Retaining revocation evidence does not require exposing tokens, passwords, or secrets in reports.

## 13. Workflow for investigating a rising risk trend

For example, the **confirmed orphan account rate** rises from 0.6% to 1.1% over two periods. A short runbook:

1. **Verify KPI:** same account keys, same orphan definition, same `access_active` state, same cutoff timestamp and scope? If not, clarify methodology breaks.
2. **Verify data:** check connector heartbeats, inventory account counts, identity–account mappings, candidate/pending counts, and coverage.
3. **Segment:** human/NHI/guest accounts, target application, tenant, privilege level, department, or service owner.
4. **Inspect root causes:** unprocessed Leaver events, SCIM `externalId` changes, new local accounts, application migrations, departed service owners.
5. **Prioritize risk:** handle accounts with production admin rights, Internet-exposed credentials, long-lived tokens, or missing MFA/owners first.
6. **Execute remediation:** identify valid owners, fix mappings with evidence, or block/revoke access per approved runbooks.
7. **Verify at target:** read back state, inspect grant paths and applicable tokens/sessions; do not close merely because a ticket or API reported success.
8. **Track effectiveness:** remaining confirmed orphans, overdue backlog, handling time, recurrence, coverage, and newly expanded scope.
9. **Audit review:** preserve conclusions, timestamps, owners, evidence, and reproducible dashboard versions.

The same approach applies to **excessive permissions**, **Leaver residual access**, **incomplete access reviews**, and **ownerless service accounts**, using **dedicated units and acceptance criteria** for each category.

## 14. Common mistakes

1. **Comparing absolute account counts while ignoring denominators:** larger organizations do not automatically imply weaker controls.
2. **Treating every rising number as bad:** rising review coverage or on-time revocation rates are usually good.
3. **Treating unreconciled candidates as confirmed risk:** lacking evidence inflates false positives; publish pending buckets.
4. **Treating low confirmed counts as safe when coverage is low:** uncollected applications may harbor major risk.
5. **Changing metrics mid-period without versioning:** methodology shifts get misinterpreted as trends.
6. **Mixing identities with accounts, roles with entitlements, and JML cases with tasks:** different units cannot be added or compared.
7. **Checking only IdP or SSO state:** misses local accounts, issued tokens, cloud policies, or unsynced applications.
8. **Treating `SCIM success` as revoked:** API responses do not suffice to prove target permissions ceased.
9. **Dropping overdue open cases from on-time rates:** inflates rates by measuring only completed cases.
10. **Looking only at mean/p95 of closed cases:** hard cases may be stuck in backlog.
11. **Plotting only aggregate trend lines:** critical privileged or Leaver cases get buried in averages.
12. **Ignoring NHIs, partners, and credentials:** trends may look good for employee accounts yet poor for workloads.
13. **Treating alert events as incident proof:** new rules or log volume increases can raise alerts without intrusion.
14. **Creating arbitrary composite risk scores:** numbers look precise yet prove neither impact severity nor probability.
15. **Closing cases on tickets without checking target systems:** real risk persists even when remediation dashboards show green.
16. **Not preserving snapshots/as-of state, audit trails, and backfills:** historical reports shift silently and become hard to audit.
17. **Ignoring risk exposure duration:** two periods both having 10 orphan accounts differ if one lasts minutes and the other lasts weeks.
18. **Failing to separate policy status from execution:** a Revoke decision in an access review is not proof of revocation.

## 15. Self-check questions

**Question 1.** Last month there were 40 confirmed orphans out of 2,000 active accounts; this month there are 45 out of 3,000 accounts. Did the absolute count rise or fall, and how did the rate change?

**Answer:** Absolute count **rose by 5**, while the rate fell from **2% to 1.5%**, a decrease of **0.5 percentage points**. Check coverage and scope differences before concluding risk improved.

**Question 2.** The on-time deprovisioning rate rose from 90% to 96%. How many percentage points is that, and roughly what relative increase?

**Answer:** An increase of **6 percentage points**; relative increase \((96-90)/90 \times 100\%\approx 6.67\%\).

**Question 3.** A new tool expands inventory from 50% to 95% of mandatory apps, causing confirmed orphan count to rise from 15 to 40. Can we conclude provisioning/revocation processes degraded?

**Answer:** **Not yet.** Detection capability changed sharply. Compare on the same scope, reconcile newly observed accounts, and examine actual newly created cases, backlog, and exposure timing.

**Question 4.** A unit sees revocation p95 drop from 80 to 30 minutes, yet overdue open Leavers rise from 2 to 12. What is the appropriate conclusion?

**Answer:** The **completed** group has a better p95, yet overdue backlog grew, so **overall risk reduction cannot be claimed**. Investigate unhandled targets/cases and actual access capability.

**Question 5.** An account holds an excessive permission granted via two groups across 15 consecutive daily snapshots. For the KPI "unique excessive effective permissions at month-end," how many are counted? For "excessive permission-days of exposure" over the 15 days, how many?

**Answer:** Month-end counts **1 effective permission tuple** if still present at cutoff with the same identity/resource/action/scope; permission-days measures **15 permission-days** if present every day. Never count 2 merely due to two grant paths.

**Question 6.** A service account lacks an `employee_id` yet has a service owner, policy, and valid approval. Should it be counted under ownerless NHIs?

**Answer:** **No.** NHIs follow a different ownership model from human identities. Rely on owner registries, approved scope, and lifecycle.

**Question 7.** Access review completion hits 100%, yet 25 Revoke decisions remain unexecuted in target applications. Which KPI must reflect this backlog?

**Answer:** **Remediation backlog/overdue, remediation completion, or on-time rate**, plus checking remaining effective permissions. 100% completion proves only that review decisions were validly recorded.

**Question 8.** The orphan metric drops from 10 to 0 right when a legacy application's source system stops sending data. Is that a confirmed improvement?

**Answer:** **No.** Check source freshness, inventory coverage, and remaining accounts. Missing-data KPIs must never be interpreted as vanished risk.

## Key takeaways

**IAM risk trends** come down to **right counting unit + consistent definition + appropriate denominator + covered data + reproducible time series**. Examine **absolute counts, rates, exposure duration, new inflow, backlog, and verified remediation** together. One improving KPI does not mean all risks fell: Mover excessive permissions, accounts accessible after Leaver, non-SSO tokens/sessions, ownerless service accounts, or non-SCIM applications can create blind spots. Measurement creates value when it drives action to **revoke the right permissions, block actual access, preserve audit evidence, and reduce residual access** across the entire identity lifecycle.
