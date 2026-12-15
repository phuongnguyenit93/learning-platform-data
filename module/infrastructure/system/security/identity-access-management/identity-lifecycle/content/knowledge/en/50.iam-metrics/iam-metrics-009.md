# Time to Revoke Access in IAM: Measuring from Access Termination Time to Verified Revocation

**Time to revoke access** (*access revocation time*, sometimes called *deprovisioning lead time*) measures the duration from a **clearly specified start milestone** until invalid access permissions have been **terminated and verified at the target system**. This is a critical metric in **IAM metrics**: a permission remaining effective after an employee leaves, changes roles, or a service account is decommissioned can create an exposure window.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, the metric must reflect identity lifecycle management under **Joiner–Mover–Leaver (JML)**: from verification, account creation, and provisioning to reviews and revocation when roles change. Data involves the **Identity Provider (IdP)**, **Single Sign-On (SSO)**, the **SCIM** protocol, **RBAC/ABAC** authorization, target applications, service accounts, auditing, and **residual access** paths.

The hardest part is not subtracting two timestamps. The challenge is agreeing on **which permissions must be revoked**, **from which timestamp**, **what evidence suffices to confirm access is blocked**, and **how to reflect open tasks or unexpired tokens**. This article addresses those questions along with formulas, examples, SQL, and how to interpret results.

## 1. What does "revoking access" include?

In IAM, **deprovisioning** can mean disabling an identity/account, removing roles or entitlements, deleting group memberships, or revoking API keys, sessions, refresh tokens, or certificates, depending on control objectives. A workflow may require multiple actions to terminate the same access capability.

For example, a departing employee currently holds:

- An identity in the IdP, able to authenticate via SSO.
- An account in the CRM application, granted read/export data permissions.
- An active CRM login session or issued access token.
- A local database account independent of the IdP.
- Temporary administrative permissions assigned directly in an application.

Locking the identity in the IdP can block new logins, yet **does not guarantee** old sessions, tokens not checked for revocation, or local database accounts have been blocked. To conclude *revocation complete*, you must define the **set of access capabilities required to be terminated** and check each part.

| Concept | Question answered | Sufficient as revocation endpoint? |
|---|---|---|
| **Leaver/Mover event** | Has the subject's status or role changed? | Not yet; only establishes the obligation |
| **IdP disabled** | Are new logins via the IdP blocked? | Sufficient only for the IdP obligation, not all targets |
| **SSO logout** | Have some sessions or auth flows ended? | Not necessarily; other tokens, sessions, and auth paths may remain |
| **SCIM/API success** | Was the revocation command received or processed? | Not necessarily; final state must be verified |
| **Role/group removed** | Was one grant path deleted? | Not necessarily; access may persist via another group/policy |
| **Verified no access** | Is the in-scope access capability blocked with evidence? | **Yes**, for obligations with corresponding acceptance criteria |

**Revoking access is not synonymous with deleting accounts or data.** Enterprises may keep disabled accounts for audits, investigations, or data retention. The KPI must measure **whether access capability remains or is gone**, avoiding treating record deletion as the sole goal.

## 2. Choosing the measurement unit before calculating time

A Leaver case may require blocking permissions across multiple applications. To avoid distorting metrics, distinguish three levels:

| Unit | Completion criterion | Purpose served |
|---|---|---|
| **Revocation obligation** (`obligation_id`) | One defined access capability or set of conditions is verified blocked | Measure individual permissions/accounts/tokens and their SLAs |
| **Technical task** (`task_id`) | One step such as sending SCIM, removing a group, or ending a session succeeds | Find connector bottlenecks; does not necessarily mean access is gone |
| **End-to-end JML case** (`case_id`) | **All mandatory obligations** in the case meet criteria | Measure time until a Mover/Leaver loses all permissions requiring removal |

For example, a Leaver case takes effect at **18:00** and has three obligations:

| Obligation | Verified complete | Time after 18:00 |
|---|---|---:|
| Lock IdP | 18:03 | 3 minutes |
| Revoke CRM permissions | 18:12 | 12 minutes |
| Block database credentials | 18:25 | 25 minutes |

Given the same start milestone, the **end-to-end Leaver case duration is 25 minutes**, because only then are all three mandatory obligations complete. The average duration of the three obligations is \((3+12+25)/3 \approx 13.33\) minutes. The two numbers differ and **cannot substitute for each other**.

If obligations have different deadlines—for instance, disabling privileges immediately when Leaver takes effect while deleting an archived account within 24 hours—track **each obligation's time and SLA**, and clearly define which conditions the "case completion" milestone covers. Long-term data-hygiene steps may belong to a separate phase from **urgent access blocking**.

## 3. Defining milestones and timestamps

Systems should store separate milestones rather than relying solely on `ticket_closed_at`:

| Field | Meaning | Analytical use |
|---|---|---|
| `source_event_at` | Authoritative source records event, e.g., HRIS confirms departure | Check notification latency |
| `effective_at` | Time permissions are **no longer authorized** per business/policy | Reference milestone for post-effective exposure |
| `received_at` | IAM system receives event or actionable request | Measure source-to-IAM latency |
| `eligible_at` | Obligation has sufficient data/authorization to process, per operational definition | Measure processing time after eligibility |
| `revocation_started_at` | First technical task starts executing | Check queue latency |
| `access_terminated_at` | Time target system confirms permissions **ceased to be effective** | Endpoint if backed by reliable evidence |
| `verified_at` | Time IAM verifies and records evidence that revocation conditions are met | Auditable reporting milestone |
| `due_at` | SLA deadline per approved rules and risk tier | Evaluate on-time vs. late |
| `snapshot_at` | Reporting cutoff timestamp | Determine open and overdue portions |

**Important:** `access_terminated_at` and `verified_at` need not be equal. For example, an app actually blocks access at 18:05 while the monitoring system checks at 18:09. If reliable audit logs record effective blocking at 18:05, 18:05 can be used for **execution time** and 18:09 for **verification lag**. If no evidence pinpoints blocking before 18:09, using 18:09 as verified time is a conservative measurement; never backdate based on command dispatch time.

### Start milestones by business objective

Several measurement approaches are valid, but they answer different questions:

**A. Post-effective access exposure time:**

\[
T_{\mathrm{exposure}} =
\max(0,\;t_{\mathrm{terminated}}-t_{\mathrm{effective}})
\]

This measure fits when you need to know **how long permissions persisted after the time they were no longer authorized**. If no reliable termination timestamp exists, `verified_at` can serve as a conservative metric while noting it is **time to verification**, without claiming the entire interval was exploitable.

**B. IAM handling time (from IAM receipt):**

\[
T_{\mathrm{handling}} =
t_{\mathrm{verified}}-t_{\mathrm{received}}
\]

Helps evaluate IAM system performance from signal receipt. However, if HRIS sends a Leaver event 2 hours late, fast handling **does not erase the prior exposure window**.

**C. Eligible-to-verified time:**

\[
T_{\mathrm{fulfillment}} =
t_{\mathrm{verified}}-t_{\mathrm{eligible}}
\]

Used when workflows depend on approvals/data. Determining `eligible_at` must be fair: do not set it to when a worker started after a long queue if the obligation was eligible earlier.

When `effective_at <= received_at <= verified_at` and milestones share definitions, you can decompose:

\[
t_{\mathrm{verified}}-t_{\mathrm{effective}}
=
(t_{\mathrm{received}}-t_{\mathrm{effective}})
+
(t_{\mathrm{verified}}-t_{\mathrm{received}})
\]

The first term measures **post-effective ingestion delay**, and the second measures **processing and verification time**. If a Leaver is notified **before the effective date**, `received_at < effective_at`, analyze under designed rules; do not apply that decomposition mechanically. Systems can prepare revocation ahead of time, yet block permissions only at the authorized time.

## 4. KPI formulas and reconciliation conditions

Let \(C\) be the set of revocation obligations **verified complete** in the reporting cohort, each obligation appearing once. Let \(s_i\) be the policy-selected start milestone and \(f_i\) the evidenced end milestone.

For each obligation \(i\):

\[
T_i = f_i-s_i
\]

Calculate only when valid milestones exist, the end time is not before the start time when measuring processing duration, and the obligation is in scope. For cases **validly revoked at the effective time after advance preparation**, handle via a dedicated rule rather than treating negative durations as good performance.

### Mean, p50, and p95

**Mean revocation time** of completed obligations:

\[
\overline{T} = \frac{1}{|C|}\sum_{i\in C} T_i
\]

**Median/p50** is the median of the duration set. **p95** reflects the slow tail—cases lasting longer than the typical group. State the percentile method: for instance, nearest-rank or PostgreSQL `PERCENTILE_CONT(0.95)` interpolation can yield different results on small samples.

Suppose 10 completed obligations have sorted revocation times (minutes):

```text
2, 4, 6, 8, 10, 12, 15, 20, 50, 120
```

The sum is 247 minutes, so **mean = 24.7 minutes**. The median is \((10+12)/2=11\) minutes. Using `PERCENTILE_CONT(0.95)` interpolation, the position is \(1+0.95(10-1)=9.55\), giving **p95 = 88.5 minutes**; nearest-rank gives **120 minutes**. Keep the method fixed across periods.

One very slow case can pull mean and p95 upward even when most cases finish quickly. Therefore, publishing only the mean can hide the risk of an excessively slow revocation tail.

### Can open obligations be ignored?

**No.** Unfinished obligations **lack \(f_i\)** and cannot be treated as completed observations in the mean/p95 formulas above. However, they must appear on dashboards as:

- **Open revocation obligations:** obligations waiting or in progress.
- **Overdue open obligations:** obligations past deadline without completion evidence.
- **Open age:** time from SLA start milestone to snapshot for open obligations.
- **Oldest pending exposure:** longest-waiting case, especially for privileged access and Leavers.
- **On-time deprovisioning rate:** proportion of due obligations verified complete on time, including overdue open obligations in the denominator.

Completed data suffers from **selection bias**: long-running requests tend to remain open and are dropped from the completed-duration distribution. When modeling time-to-event across all cases, *right-censoring* statistical methods can be used with appropriate assumptions; at normal operational levels, display backlog and request age beside mean/p95.

## 5. Distinguishing "time to revoke" from "on-time revocation"

Two complementary KPIs:

| Metric | Question answered | Calculation |
|---|---|---|
| **Time to revoke** | How many minutes/hours does revocation take? | \(f_i-s_i\), aggregated as mean/p50/p95 |
| **On-time deprovisioning rate** | How many obligations finished on or before deadline? | Due obligations on time / total eligible due obligations |
| **Late exposure duration** | How long did access persist past the deadline? | \(\max(0,\; f_i-due_i)\) for late completions; open cases cut off at snapshot |
| **Time to containment** | How long to block high-risk access paths initially? | Urgent access-block milestone minus defined start milestone |

For example, two revocations each take **20 minutes**: one obligation with a 15-minute SLA is **5 minutes late**, while another with a 60-minute SLA is **on time**. You cannot infer the on-time rate from mean revocation time if deadlines and obligation types differ.

**Example calculating all three milestones:** An employee departure takes effect at **18:00**. HRIS sends the event to IAM at **18:07**. The connector completes blocking at the app at **18:16**, and the reconciliation system verifies at **18:19**. The SLA is 15 minutes from the effective time, so the deadline is **18:15**.

- **Event delay to IAM:** 7 minutes.
- **IAM receipt to verification:** 12 minutes.
- **Effective time to actual access termination:** 16 minutes if the 18:16 app log is reliable.
- **Effective time to verification:** 19 minutes.
- **SLA breach:** access blocked **1 minute late** if SLA uses actual termination with 18:16 evidence; or verification **4 minutes late** if SLA requires final confirmation evidence at 18:19.

This shows **SLA acceptance criteria** must be defined upfront. You cannot switch between `access_terminated_at` and `verified_at` after seeing the outcome.

## 6. Wall-clock time, business hours, and exposure time

**Elapsed time** is actual time between two timestamps. This is usually the critical security risk measure because an invalid permission can still be abused at night or on weekends.

**Business time** counts only time within active working calendars. It may suit less sensitive administrative tasks, yet requires declaring calendars, time zones, holidays, shifts, and pause rules. Never take wall-clock time and subtract weekends by a fixed formula.

| Scenario | Rule to consider |
|---|---|
| Departing employee with production access | Deadline tied to effective timestamp and risk tier, potentially requiring 24/7 |
| Admin access revoked due to incident | Emergency containment workflow; measure time to containment separately |
| Contractor contract expires on weekend | Keep contract expiration milestone, do not postpone until business hours |
| Remove unneeded role in approved Mover | SLA tied to effective change time or published allowed window |
| Clean up disabled account records, preserve data | May belong to a different operational SLA; do not mix with access-blocking time |

For example, **17:00 Friday to 09:00 Monday** is **64 elapsed hours** given the same UTC offset and no daylight saving shift. Under a 09:00–17:00 Monday–Friday calendar, **business time** in that exact interval is 0 minutes. If the account remained accessible all weekend, reporting 0 business time cannot be used to conclude **0 exposure risk**.

For time-bound temporary access, expiration can be proactively configured. If access expires **right at `effective_at`** via verified policy, post-effective exposure time can be 0. Earlier system configuration work is still operational effort, yet it is a separate interval.

## 7. Time to revoke access across Joiner–Mover–Leaver

### Joiner: handling temporary permissions created during onboarding

Joiner mainly provisions identities and permissions for readiness. However, onboarding may grant temporary access to trainers, test accounts, or one-time access paths. When the usage window ends, these become revocation obligations with their own deadlines.

**Example:** An onboarding account has temporary read access to orientation records until 17:00 on day one. If the permission remains effective at 19:00, that is a temporary-access revocation issue even though initial provisioning succeeded.

### Mover: removing old-role permissions while granting new ones

Mover causes **privilege creep** when users transfer units yet old groups/permissions are not removed. Systems must recompute **RBAC** by role or **ABAC** by attributes and policies, then confirm permissions in target applications.

For example, at 09:00 an employee starts a financial analyst role. New analyst permissions are granted at 09:10, yet order-approval permissions from the old procurement role are not removed until 11:30. **New grant time is 10 minutes** and **old revocation time is 150 minutes** if revocation starts at 09:00. Both must be measured; watching only provisioning misses **Segregation of Duties (SoD)** risks.

If an enterprise has an approved handover period, explicitly record **the scope of old permissions temporarily allowed**, approver, expiration date, and removal deadline. Never assume all old permissions may persist indefinitely.

### Leaver: blocking access when the relationship ends

When employment, partnership, or membership ends, the authoritative source confirms the **effective timestamp**. The IdP can lock the identity, SSO can end some sessions, and SCIM/APIs handle accounts/entitlements in target applications. **Local accounts**, standalone tokens, and non-SSO auth paths must be inspected separately.

A Leaver case may require two milestones: **urgent access prevention** and **full deprovisioning completion**. If the urgent criterion is blocking all high-risk access paths in 5 minutes while record archiving/deletion happens later, maintain **two KPIs and two obligation types**. Do not use archived-account deletion time to represent access-prevention time.

### Service accounts and workload identities

Cloud permissions, service principals, API keys, certificates, and tokens of **non-human identities (NHI)** also require revocation when workloads are replaced, services are retired, secrets are exposed, or owners change. Human `last_login` cannot prove a service stopped running; inspect API calls, dependencies, runtime, and inventories.

**Example:** An old pipeline is decommissioned at 20:00, yet its API key can still call systems until 23:00. If policy requires locking the key at 20:00, **the key-blocking delay is 3 hours**. Where a key is shared across workloads, replacement and controlled cutover plans may be needed; service owners are accountable for deadlines and evidence.

## 8. Technical challenges: tokens, sessions, inherited permissions, and sync

### 8.1. IdP disablement does not always invalidate issued tokens

A **self-contained access token**—such as a JWT whose signature and expiration are validated by the relying party without querying revocation state—can continue to be accepted until expiration. Disabling the IdP account or revoking refresh tokens does not automatically invalidate all issued access tokens.

Mechanisms to shrink the residual window vary by architecture: short-lived tokens, token introspection, denylists, appropriate signing-key rotation, app-level session revocation, request-time policy re-evaluation, or directly disabling permissions at target resources. No single solution fits all systems; verification criteria must reflect actual system behavior.

**Example:** IdP disables at 18:02, yet the app still accepts an access token until 18:30. If policy requires **no remaining access** after 18:00, you cannot declare success at 18:02 based solely on IdP status.

### 8.2. Group removed yet permission persists via another path

RBAC can have multiple roles, nested groups, or direct grants. ABAC can have conditions on tenant, project, data label, device, or time. Removing one group **does not guarantee** effective permission ends if the same permission is still granted through another role/policy.

For an obligation "remove all `delete_backup` permissions," completion criteria should be **no remaining capability to perform that action in relevant scope**, across checked grant paths. Removing a single grant finishes only **a grant-path task**, not necessarily the access-capability revocation obligation.

### 8.3. SCIM, APIs, and target state can be asynchronous

SCIM or a target app API can return success for **accepting a job**, updating the account record later. Network failures, quotas, retries, eventual consistency, or batch syncs can delay final state.

If logs only contain `request_sent_at` and `response_received_at`, measure **connector handling time** separately and build a **readback/verification** step. Never use queue completion timestamps to impersonate the time access ceased.

### 8.4. Local accounts and shared credentials

Legacy apps have separate accounts, databases have local users, and scripts may hold API keys without logging in via SSO. Locking the IdP identity does not automatically revoke these paths. Systems need inventories and identity–account–credential links to generate complete obligations, avoiding a "fast" revocation-time dashboard achieved by measuring only easy-to-integrate apps.

For shared credentials, assess affected consumers and replacement/rotation plans; revocation can disrupt services without preparation. Even so, do not drop obligations or erase original timestamps from reports.

## 9. Measurement data flow and audit evidence

An overall architecture:

```mermaid
flowchart TD
    A[HRIS / partners / service inventory] --> B[Detect JML event and effective milestone]
    B --> C[Look up identity-account-entitlement and policies]
    C --> D[Create obligation, due_at, owner, and verification criteria]
    D --> E[IdP / SSO / RBAC / ABAC]
    E --> F[SCIM / API / target system tasks]
    F --> G{Permission still effective?}
    G -->|Yes| H[Retry / escalate / handle tokens, grant paths]
    H --> F
    G -->|Blocked| I[Record terminated_at, verified_at, and evidence]
    B --> J[(Event log and SLA snapshot)]
    D --> J
    I --> J
    J --> K[Time to revoke, p50/p95, overdue, residual access]
```

Revocation steps can run in parallel; the diagram depicts logic only. For auditable reporting, store at minimum:

| Data field | Purpose |
|---|---|
| `obligation_id`, `case_id`, `canonical_identity_id` | Obligation key, JML case link, prevent double counting |
| `identity_type`, `case_kind`, `risk_tier` | Classify human/NHI, Mover/Leaver, risk tier |
| `target_system_id`, `account_id`, `entitlement_id`, `action` | Pinpoint exact permission or credential to revoke |
| `effective_at`, `source_event_at`, `received_at`, `eligible_at` | Separate source, ingestion, and processing latency |
| `due_at`, `sla_policy_id`, `sla_version` | Evaluate commitment and reproduce deadlines |
| `revocation_started_at`, `access_terminated_at`, `verified_at` | Distinguish execution, effect, and verification evidence |
| `verification_method`, `evidence_ref` | Prove state in the target application |
| `state`, `exception_code`, `owner_team` | Manage backlog, approved exceptions, and handling |
| `snapshot_at`, `correlation_id`, `source_system` | Reconstruct point-in-time state, link logs across systems |

Each event should have an immutable **event ID**, proper time zone/UTC, source and processing timestamps, and a correlation ID. When SCIM resends a command or a workflow retries, the obligation must retain **the same `obligation_id`** and not turn into multiple cases on dashboards. Full history of deadline changes, exclusions, failures, and final verification must be preserved.

## 10. SQL example: mean, p50, p95, and open cases

Suppose the PostgreSQL table `iam_revocation_obligation_snapshot` contains **one row per `obligation_id` per `snapshot_at`**, with:

- `obligation_id`, `case_kind`, `snapshot_at`, `in_scope`.
- `effective_at`: start milestone of the **effective-to-verified time** KPI in this example.
- `verified_at`: populated only when all revocation conditions of the obligation are verified; may be `NULL`.
- `due_at`: committed deadline.
- Snapshot data reflects **as-of** state at cutoff time.

To avoid mixing obligations with different start milestones, this query uses one consistent rule: **measured duration = `verified_at - effective_at`**, in wall-clock minutes. To measure from `received_at` or actual termination time, create corresponding KPIs and columns.

```sql
WITH scoped AS (
    SELECT
        obligation_id,
        case_kind,
        effective_at,
        verified_at,
        due_at,
        snapshot_at
    FROM iam_revocation_obligation_snapshot
    WHERE snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
      AND in_scope = TRUE
      AND effective_at IS NOT NULL
      AND effective_at <= snapshot_at
),
completed AS (
    SELECT
        case_kind,
        EXTRACT(EPOCH FROM (verified_at - effective_at)) / 60.0
            AS revocation_minutes
    FROM scoped
    WHERE verified_at IS NOT NULL
      AND verified_at <= snapshot_at
      AND verified_at >= effective_at
),
completion_metrics AS (
    SELECT
        case_kind,
        COUNT(*) AS completed_count,
        ROUND(AVG(revocation_minutes)::numeric, 2)
            AS mean_minutes,
        ROUND((
            PERCENTILE_CONT(0.50)
                WITHIN GROUP (ORDER BY revocation_minutes)
        )::numeric, 2) AS p50_minutes,
        ROUND((
            PERCENTILE_CONT(0.95)
                WITHIN GROUP (ORDER BY revocation_minutes)
        )::numeric, 2) AS p95_minutes
    FROM completed
    GROUP BY case_kind
),
backlog_metrics AS (
    SELECT
        case_kind,
        COUNT(*) AS applicable_count,
        COUNT(*) FILTER (
            WHERE verified_at IS NULL
               OR verified_at > snapshot_at
        ) AS open_count,
        COUNT(*) FILTER (
            WHERE due_at < snapshot_at
              AND (
                  verified_at IS NULL
                  OR verified_at > snapshot_at
              )
        ) AS overdue_open_count,
        ROUND(AVG(
            EXTRACT(EPOCH FROM (snapshot_at - effective_at)) / 60.0
        ) FILTER (
            WHERE verified_at IS NULL
               OR verified_at > snapshot_at
        )::numeric, 2) AS mean_open_age_minutes
    FROM scoped
    GROUP BY case_kind
)
SELECT
    b.case_kind,
    b.applicable_count,
    COALESCE(c.completed_count, 0) AS completed_count,
    c.mean_minutes,
    c.p50_minutes,
    c.p95_minutes,
    b.open_count,
    b.overdue_open_count,
    b.mean_open_age_minutes
FROM backlog_metrics b
LEFT JOIN completion_metrics c
       ON c.case_kind = b.case_kind
ORDER BY b.case_kind;
```

**Reading the output:** `mean_minutes`, `p50_minutes`, and `p95_minutes` are based on **verified completed obligations**; `open_count`, `overdue_open_count`, and `mean_open_age_minutes` reflect backlog. The `scoped` set considers only obligations whose effective milestone has passed. Missing `due_at` values must be tracked as SLA data errors; they will not appear automatically in the query's overdue bucket.

**Important assumption:** if an obligation is **validly revoked before `effective_at`**, it needs a separate rule rather than computing negative durations. This example excludes `verified_at < effective_at` from completed durations; in production, flag and classify them separately so they are not mistaken for "open" or dropped from totals. Validly cancelled requests, deadline changes, exceptions, and missing-timestamp records must also be handled via auditable event logs/snapshots.

### Supplemental SQL: on-time deprovisioning rate

To measure **on-time** against deadlines, use a due-obligation cohort. Example for the snapshot above:

```sql
SELECT
    case_kind,
    COUNT(*) AS due_obligations,
    COUNT(*) FILTER (
        WHERE verified_at IS NOT NULL
          AND verified_at <= due_at
    ) AS on_time_obligations,
    COUNT(*) FILTER (
        WHERE verified_at IS NULL
           OR verified_at > TIMESTAMPTZ '2026-11-23 14:00:00+07'
    ) AS overdue_open_obligations,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE verified_at IS NOT NULL
              AND verified_at <= due_at
        ) / NULLIF(COUNT(*), 0), 2
    ) AS on_time_rate_pct
FROM iam_revocation_obligation_snapshot
WHERE snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
  AND in_scope = TRUE
  AND due_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
  AND due_at <  TIMESTAMPTZ '2026-11-23 14:00:00+07'
GROUP BY case_kind
ORDER BY case_kind;
```

This cohort considers only deadlines **already passed** at cutoff, including late completions and open obligations. If `due_obligations = 0`, the rate result is **NULL/N/A**, never defaulting to 100%. Checking `verified_at <= due_at` implies the SLA requires **verified completion**, not merely a successfully sent command. Valid exclusion policies must be applied to `in_scope` with evidence, never dropping hard cases.

## 11. Data quality controls

A revocation-time dashboard can look great while real risk persists if data sources or classification rules are flawed. Checks to maintain:

| Check | Anomaly sign | Action |
|---|---|---|
| No obligation for a Leaver/Mover event | Missed revocation cases | Reconcile HRIS, account inventory, and policies |
| IdP disabled yet app remains active | Incomplete revocation | Check SCIM, local accounts, tokens, sessions |
| `verified_at` equals bulk ticket-closure time | Administrative logs used as evidence | Require target readback or effective events |
| `verified_at < effective_at` outside standard rules | Early revocation prep or clock skew | Classify valid exceptions, check timestamps |
| Duplicate `obligation_id` in snapshot | Retries/imports cause double counting | Unique keys and idempotent processing |
| `due_at` changed after becoming late | Unjustified SLA adjustment | Keep original deadline, version, and approvals |
| Metric drops sharply when connector fails | Permissions fell out of measurement scope | Check discovery coverage and scanned target counts |
| Obligations always finish in 0–1 seconds | Recorded at enqueue before blocking access | Inspect endpoint definition and evidence |
| NHI lacks owner or workload was replaced | Nobody accountable for revocation | Service inventory, assign owner, or follow runbook |
| Zero overdue yet many records missing `due_at` | Missed breach cases | Alert on missing SLA data, do not publish unconditional KPIs |

Additionally, store **cutoff time, time zone, policy version, percentile method, sample size, system scope, and sync latency**. If data arrives late after cutoff, publish a correction/backfill policy rather than silently altering an audit-used report.

## 12. Optimizing revocation time by root cause

Depending on the bottleneck location, improvement measures differ:

| Bottleneck | Improvement measure |
|---|---|
| HRIS/partner source emits events late | Reliable event integration, missing-data checks, pre-effective alerts |
| Missing account–identity inventory | Sync canonical identifiers, owner links, and target app lists |
| Unclear approver accountability | Role assignment, escalation, and pre-event approval conditions |
| Failing or rate-limited SCIM connector | Idempotent retries, error queues, backoff, and target observability |
| App lacks token/session revocation | Short-lived tokens, status checks, or resource-side blocking mechanisms |
| Nested roles or direct grants missed | Resolve effective permissions, remove all invalid grant paths |
| Service accounts sharing credentials | Assign owners, inventory dependencies, secret/rotation management, split access |
| Slow post-revocation verification | Automated readbacks, real-state events, and audit trails |
| Many open cases without SLAs | Risk/permission-based deadlines, priority queues, overdue alerts |

**Do not optimize KPIs by closing tickets early, turning late cases into un-evidenced "exceptions," or dropping legacy apps from scope.** Those actions only shrink numbers, not the time permissions actually remain usable.

For privileged rights, sensitive data, or severe incidents, you can separate **time to block high-risk access paths** from **time to complete all cleanup items**. Layered measurement works well for task assignment and risk reduction while remaining transparent about what remains unfinished.

## 13. Recommended dashboard suite

An **IAM metrics** dashboard tracking access revocation time should place these metrics side by side:

| Metric | Meaning |
|---|---|
| **Mean/p50/p95 time to revoke** | Revocation speed across completed obligations |
| **Time from effective to verified** | Interval from required blocking time to completion evidence |
| **Source notification delay** | Lag from effective event to IAM notification receipt |
| **On-time deprovisioning rate** | Proportion of due obligations verified complete on time |
| **Open and overdue-open count** | Backlog size, especially overdue cases still accessible |
| **Age of oldest overdue** | Longest-standing unresolved case |
| **Privileged revocation time** | Time to block administrative/sensitive access |
| **Residual access after Leaver** | Accounts/permissions still effective past mandatory milestones |
| **Mover old-role revocation time** | Speed of removing old permissions on role change |
| **SCIM/API failures, retries, and verification lag** | Connection errors or verification steps inflating durations |
| **Unowned NHIs and stale credentials** | Machine identities missing owners or past-lifecycle credentials |

Break down by **JML event type, target system, permission type, risk tier, tenant, identity type (human/NHI)**, and handling team. Avoid letting aggregate rates hide a handful of severely delayed admin cases.

For example, an operational SLO might specify "p95 standard permission revocation under 30 minutes" and "100% of urgent privileged-access blocking obligations verified within a dedicated window." These numbers are purely illustrative; real SLAs/SLOs must fit risk policies, token architecture, application capabilities, and business commitments.

## 14. Common mistakes

1. **Measuring from IAM event receipt while claiming to measure post-Leaver exposure:** ignores notification delay.
2. **Using SCIM/API dispatch time as the endpoint:** command success does not prove permissions are blocked at target.
3. **Locking only the IdP while ignoring local accounts, sessions, and tokens:** independent non-SSO access paths remain.
4. **Removing one role and closing the obligation:** permissions may still arrive via nested groups or direct policies.
5. **Mixing task handling time with whole Leaver case time:** a case is complete when all mandatory obligations meet criteria.
6. **Calculating mean/p95 only on closed cases, omitting overdue open cases:** makes the longest-running cases vanish.
7. **Not recording clocks with time zones or synchronizing time:** breaks subtraction and audit reproducibility.
8. **Treating 0 business hours as zero risk:** accounts can still be accessed after hours.
9. **Pushing deadlines out because HRIS notified late:** obscures remaining access past the effective milestone.
10. **Failing to distinguish temporary blocking from data deletion:** slow data-cleanup tasks should not replace urgent access-blocking measurement.
11. **Forgetting Movers or service accounts:** focusing on human Leavers while ignoring old permissions and workload credentials.
12. **Not storing SLA versions and verification logs:** cannot explain why a case was classified on time or late.
13. **Shrinking scope when a connector breaks:** KPI "improves" from lost data rather than revoked permissions.
14. **Using one SLO for all permissions:** ignores high risk of admin rights and sensitive data.

## 15. Self-check exercises

**Question 1.** An employee departure takes effect at 18:00, IAM receives the event at 18:08, and the target system verifies access is blocked at 18:20. Calculate effective-to-verified time and IAM-receipt-to-verified time.

**Answer:** **20 minutes** from effective to verified; **12 minutes** from IAM receipt to verified. Post-effective ingestion delay is **8 minutes**. Do not report only 12 minutes if the objective is post-effective exposure time.

**Question 2.** A Leaver case has three obligations starting at 09:00; they are verified at 09:02, 09:10, and 09:40. What is the end-to-end case completion time? What is the mean time per obligation?

**Answer:** The end-to-end case completes in **40 minutes**. Mean of the three obligations \(=(2+10+40)/3\approx17.33\) minutes; the two figures have different observation units.

**Question 3.** The IdP is disabled at 18:03, yet the application still accepts an issued access token until 18:45. The SLA requires blocking all in-scope access at 18:15. Is the SLA met?

**Answer:** **No**, if the token still permits access until 18:45 and falls within the obligation to block. Disabling the IdP at 18:03 is insufficient as evidence that all access terminated.

**Question 4.** Twenty obligations completed in the period while 5 overdue obligations remain open. Can we use just the p95 of the 20 obligations to conclude revocation capability is healthy?

**Answer:** **No.** Completed p95 omits the 5 slow obligations with no result yet. Also inspect **overdue-open count, backlog age, and on-time deprovisioning rate**.

**Question 5.** A permission is removed from group A on time yet remains effective via group B. Is the obligation "no longer hold `delete_backup` permission" complete?

**Answer:** **Not yet.** Resolve all grant paths and verify the `delete_backup` capability is blocked in the required scope.

**Question 6.** Ten verified obligations have durations (minutes) of 2, 4, 6, 8, 10, 12, 15, 20, 50, 120. Calculate mean, median, and p95 using `PERCENTILE_CONT`.

**Answer:** Mean **24.7 minutes**; median **11 minutes**; interpolated p95 **88.5 minutes**. Using nearest-rank, p95 is **120 minutes**; reports must state the calculation method.

**Question 7.** A workload stops operating at 21:00, yet its API key is disabled only at 22:30. If disablement was mandatory at 21:00, what is the key-blocking delay?

**Answer:** **90 minutes**, if target system logs confirm the key remained valid until 22:30. Review owner, dependencies, secret rotation plans, and NHI deprovisioning policy.

## Key takeaways

**Time to revoke access** must be measured up to **when required access capability terminates with verification evidence**, from a **clearly published start milestone**. Distinguish **post-effective exposure time**, **IAM handling time**, **per-obligation time**, and **whole JML case completion time**. Alongside mean/p50/p95, always report **overdue backlog, on-time deprovisioning rate, HRIS–IdP–SCIM latency, and residual access at target applications**. Controls over RBAC/ABAC, tokens/sessions, service accounts, and audits deliver value only when they help revoke **the right permissions, on time, and genuinely prevent access**.
