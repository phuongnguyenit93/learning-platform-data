# Access Provisioning Time in IAM: Measuring from Request to Verified Usable Access

**Access provisioning time** (*time to grant access*) measures the duration required for an eligible access request to be **granted the right permissions and verified effective at target systems**. This metric shows how quickly Identity and Access Management (IAM) processes meet business needs, helping locate bottlenecks in verification, approval, IdP, SCIM, target applications, or completion checks.

Within the **IAM metrics** chapter of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module, this metric connects to the **Joiner–Mover–Leaver (JML)** lifecycle: granting initial accounts and permissions for new joiners (*Joiner*), adding new permissions upon role transfers (*Mover*), managing temporary access grants, and revoking permissions when no longer appropriate. Data may flow through the **Identity Provider (IdP)**, **Single Sign-On (SSO)**, **System for Cross-domain Identity Management (SCIM)**, **RBAC/ABAC** mechanisms, target application stores, and service accounts. Every measurement milestone needs audit evidence, because fast provisioning with **wrong or excessive permissions** remains a security failure.

This lesson teaches how to choose counting units, distinguish *end-to-end lead time* from *fulfillment time*, handle multiple target applications, compute means and p50/p95 percentiles, track open requests, build SQL queries, and interpret figures in an SLA context.

## 1. "Access granted" must have a clear endpoint

A request can pass through several steps: recording the need, identity verification, approval, account creation, group/role assignment, target system synchronization, and confirming the user actually holds the approved permissions.

Not every technical milestone can serve as the completion timestamp:

| Milestone | What is known | Sufficient to consider access granted? |
|---|---|---|
| Request created in ticket | Need has been recorded | Not yet; data may be incomplete or unapproved |
| Manager approves | Execution authorized | Not yet; application may lack account/role |
| IdP creates identity and enables SSO | Identity and authentication may be ready | Not necessarily; target resources may not be provisioned |
| SCIM/API returns command acceptance | Connector received or processed an operation | Not necessarily; final state and async errors must be checked |
| Group added in directory | One permission source changed | Not necessarily; app may sync slowly or have extra conditions |
| Approved permissions are effective and verified across all mandatory systems | Request acceptance criteria met | **Yes**; record `verified_at` or `fulfilled_at` |

A familiar scenario: an employee can log in via SSO yet the accounting app shows "Access denied." If the request includes access to the accounting app, **access provisioning time has not ended**. Concluding solely on SSO success artificially lowers the metric.

The organization must predefine **completion criteria** for each request type: list of mandatory targets, approved entitlements, policy validity, required MFA/SSO conditions, and verification method. Optional resources defined from the outset can be measured separately, but mandatory items must never be turned into optional ones upon failure just to make numbers look good.

## 2. Choosing the counting unit: request, resource, or entitlement?

Access provisioning time can be measured at multiple levels. Each level answers a different question:

| Unit | Completion milestone | Purpose |
|---|---|---|
| **Access grant request** (`request_id`) | All **mandatory** accounts/entitlements of the request are verified | End-to-end experience of the user or workload |
| **Application provisioning task** (`target_task_id`) | One target is verified correct | Diagnose timing at individual SCIM connectors or apps |
| **Entitlement assignment** | A specific permission on a resource/scope is effective | Analyze individual roles, groups, permissions, or policies |
| **Temporary privileged access request** | Privilege validly activated within window with evidence | Measure JIT/PAM responsiveness per policy |

**Do not mix levels in the same denominator or time series.** For example, one `request_id` provisions three applications, where two targets complete in 5 minutes and the last target in 40 minutes. End-to-end time per request is **40 minutes**, whereas per-target times are **5, 5, and 40 minutes** (if all three share the same start milestone), averaging roughly **16.67 minutes**. The two results answer different questions; you cannot substitute 16.67 for the experience of someone waiting for all three apps.

If one identity has multiple independent requests in a week, a **request-based** KPI may count them multiple times; that is correct when measuring request-handling throughput. To measure "time until a Joiner is ready to work," construct an **onboarding case** unit and define the essential permission set for that case. Do not average multiple tasks to substitute for full readiness.

## 3. Three intervals to distinguish

Store these milestones:

- `requested_at`: when the request is recorded.
- `approved_at`: when approved per policy.
- `eligible_at`: when eligible for IAM to begin execution (approvals complete, data complete, authorized to execute).
- `verified_at`: when **all mandatory parts are effective and verified**.
- `effective_at`: when permissions are permitted to take effect, useful for Joiners with future start dates.
- `due_at`: SLA commitment deadline, which may differ from `requested_at + fixed interval` if business hours, holidays, or effective milestones apply.

With valid timestamps, three primary measures:

**1. End-to-end lead time**

\[
T_{\mathrm{end\text{-}to\text{-}end}} =
t_{\mathrm{verified}}-t_{\mathrm{requested}}
\]

This interval includes waiting for verification/approval, technical execution, and confirmation. It suits requester experience, though it requires separate interpretation if requests are submitted well ahead of a valid start date.

**2. Fulfillment time (from eligibility to completion)**

\[
T_{\mathrm{fulfillment}} =
t_{\mathrm{verified}}-t_{\mathrm{eligible}}
\]

Reflects the speed of provisioning once eligibility conditions are met. Do not define `eligible_at` as when a worker started processing if the business commitment starts when the system **became able** to process; doing so hides queue wait time.

**3. Pre-fulfillment lead time**

\[
T_{\mathrm{pre}} = t_{\mathrm{eligible}}-t_{\mathrm{requested}}
\]

If the same request passes sequentially through milestones without redefinition and satisfies `requested_at <= eligible_at <= verified_at`:

\[
T_{\mathrm{end\text{-}to\text{-}end}}=T_{\mathrm{pre}}+T_{\mathrm{fulfillment}}
\]

That condition is a **measurement model assumption**, not something guaranteed across every integration. For requests submitted prior to effective dates, involving multi-step approvals, or undergoing modifications, the organization needs consistent milestone-locking rules.

### Stage-by-stage example

A CRM access request is created at **08:10**, approved and eligible at **08:40**. The IdP adds the group at **08:45**, SCIM syncs the account at **09:00**, and the target app confirms the right role at **09:15**.

- `T_pre = 08:40 - 08:10 = 30 minutes`.
- `T_fulfillment = 09:15 - 08:40 = 35 minutes`.
- `T_end-to-end = 09:15 - 08:10 = 65 minutes`.

Using only the IdP milestone at 08:45 would report fulfillment as **5 minutes** and miss the remaining 30 minutes before CRM confirmed the permission was genuinely ready. This is why the **verified** milestone must rely on the target system.

## 4. Measuring by wall-clock time or business hours?

Two common measurement rules:

| Measurement method | Characteristics | Example |
|---|---|---|
| **Elapsed / wall-clock time** | Actual duration between two timestamps, including nights and non-working days | 17:00 Friday → 09:00 Monday is 64 hours, assuming no time zone offset change |
| **Business time** | Sums only time falling within active working calendars | Under a 09:00–17:00 Monday–Friday calendar, the same interval is 0 business minutes |

**Business time** is valid only with approved calendars, time zones, holidays, and pause/resume policies. Do not take elapsed hours and subtract weekends using a fixed constant; that fails on holidays, shift schedules, and regions with different work calendars.

For privileged accounts, incident access, or Leavers, SLAs often require continuous risk-based handling; for standard permissions, SLAs may follow business hours. Regardless of method, dashboards must record **unit, calendar, and policy version**. Store timestamps in UTC or with offsets, e.g., `2026-11-23T09:15:00+07:00`; convert to local time zones for display, and never subtract time strings lacking time zone info.

**SLA example:** a request becomes eligible at 13:00 on a business day; fulfillment SLA is 2 business hours under a 09:00–17:00 calendar. Deadline is **15:00**. If verified at 15:12, fulfillment time is 132 business minutes in this example and breaches SLA by **12 minutes**.

Pause policies may apply while waiting for external data or legal approval. Exclude such intervals from the clock only with a reason, pause start/end timestamps, approver, and audit trail. Never reset `eligible_at` or `due_at` after discovering a request is already late just to improve KPIs.

## 5. Mean, median, and p95: what does each number tell us?

Suppose we take **10 completed requests** of the same type and elapsed fulfillment measurement method, with sorted durations (minutes):

```text
5, 10, 15, 20, 25, 30, 40, 55, 70, 90
```

### Mean

\[
\overline T = \frac{1}{N}\sum_{i=1}^{N} T_i
\]

The sum of durations is **360 minutes**; therefore:

\[
\overline T=360/10=\boxed{36\text{ minutes}}
\]

Mean is easy to understand and useful for capacity planning, yet sensitive to very slow or very fast cases.

### Median (p50)

**Median/p50** is the point where roughly half of observations fall at or below it, depending on calculation convention. For 10 sorted values, the median is the average of the 5th and 6th values:

\[
p50=(25+30)/2=\boxed{27.5\text{ minutes}}
\]

Because p50 is lower than the 36-minute mean, the group has several slow cases pulling the average upward.

### 95th percentile (p95)

**p95** measures the slow tail: roughly 95% of observations lie at or below a threshold under the chosen percentile definition. With very small samples, calculation methods can differ:

- **Nearest-rank:** rank \(\lceil 0.95\times10\rceil=10\) → **90 minutes**.
- **Continuous interpolation** like PostgreSQL's `PERCENTILE_CONT(0.95)`: position \(1+0.95(10-1)=9.55\); interpolating between 70 and 90 → **81 minutes**.

Both values stem from **two different conventions**, not data errors. Reports must state the calculation method and avoid over-interpreting p95 on small samples. In practice, choose one stable method and apply it consistently across periods.

**Why is p95 needed?** When most requests finish quickly yet a small subset takes very long, the mean can mask issues in connectors, approvals, or apps with complex permissions. Viewing **p50, p95, sample size, backlog, and overdue counts** together is much clearer than mean alone.

### The trap of completed-only requests

Suppose alongside those 10 requests there is **one open request waiting 180 minutes**, while the SLA is 60 minutes. The 36-minute mean and 81/90-minute p95 above **exclude** the 180-minute case because it lacks `verified_at`. One cannot conclude overall provisioning time is good. Display concurrently:

- **Open request count** and overdue open count.
- **Age of open requests** = cutoff timestamp minus appropriate start milestone.
- **Oldest open age**, backlog age distribution, and risk level.
- **On-time provisioning rate** by due-request cohort, including overdue open requests.

Statistically, open requests are observations with **unknown completion times** (*right-censored*) when studying time-to-event data. Do not insert their current age into the completed-time distribution as final values, nor ignore the backlog when evaluating operational quality.

## 6. Connection to Joiner–Mover–Leaver and least privilege

### Joiner: ready to work on time

When a new person arrives, HR verifies identity and start date; the IdP creates the account, SSO enables sign-in, and SCIM/APIs provision accounts/roles to mandatory applications. **Time to grant access** can measure per-permission provisioning or time from eligibility until the employee **has the full day-one permission set**.

For example, the onboarding checklist includes email, internal tools, and CRM. If two apps are ready at 08:00 and CRM gets permissions at 11:00, the Joiner case is fully ready only at 11:00 per defined criteria. Yet never grant a broad `admin` role to every employee just to cut time: **RBAC/ABAC** must restrict permissions to exact duties, projects, and data.

Requests submitted before the start date can be **pre-staged** while activating sensitive permissions only when authorized. Measurement milestones and SLAs should separate *preparation time*, *effective milestone*, and *day-one readiness* so systems are not penalized for waiting until policy-authorized activation times.

### Mover: controlled granting of new permissions

Upon department transfer, the system recomputes RBAC roles, ABAC attributes, and needed permissions. The new-access provisioning KPI typically starts when the Mover request becomes effective/approved. Yet **finishing new grants does not mean old permissions were removed**.

For example, an employee transfers from Customer Support to Data Analytics: new report-reading rights are granted in 30 minutes, while the old team's customer-list export permission persists. **New provisioning time** may look good while **deprovisioning old permissions** fails. Dashboards must reconcile both obligations and detect *privilege creep*.

### Leaver: prioritize revocation time, do not substitute provisioning KPIs

When an employee leaves, the focus is **time to block and revoke access**, not granting new permissions. `disabled_at`, `revoked_at`, target account/token states, and Leaver deadlines belong to dedicated **deprovisioning time / on-time rate** KPIs.

A low provisioning-time KPI does not prove the organization prevents **residual access**. Report both sides of JML to catch cases where the IdP disables an identity while a local account remains active.

### Service accounts and workload identities

New services, bots, API clients, CI/CD pipelines, or workloads may need service principals, cloud roles, tokens/certificates, and cross-system access. Provisioning time for NHIs should measure until **least-privilege permissions and credentials are properly configured** and the workload can access authorized resources.

Steps binding **technical owner, business owner, purpose, permission scope, and expiration** may be mandatory prerequisites. Never shorten time by skipping privileged approvals or using unmanaged shared secrets. For *just-in-time* temporary access, activation time, duration, and automatic revocation must be designed together.

## 7. Data sources and lifecycle of a request

To calculate accurately, data must link events across systems:

```mermaid
flowchart TD
    A[HRIS / service registry / requester] --> B[Intake, verify identity and need]
    B --> C[Approve RBAC/ABAC, SoD, and policies]
    C --> D[Eligible: eligible_at]
    D --> E[IdP / account / role / SSO]
    E --> F[SCIM / API / connector / workflow]
    F --> G[Target application or resource]
    G --> H{Mandatory permissions effective and verified?}
    H -->|No| I[Retry, troubleshoot, escalate]
    I --> F
    H -->|Yes| J[verified_at and audit evidence]
    B --> K[(Event log + canonical snapshot)]
    C --> K
    D --> K
    F --> K
    J --> K
    K --> L[Lead time, fulfillment time, p50/p95, SLA, backlog]
```

The diagram is a logical depiction; account creation, group assignment, and app permission grants can execute in parallel once conditions are met. For multi-target requests, the system must store **per-target completion timestamps** and set the request's `verified_at` when **all mandatory targets** meet acceptance criteria.

### Recommended data fields

| Field | Purpose |
|---|---|
| `request_id`, `canonical_identity_id` | Identify request and subject, prevent double counting on retries |
| `request_type`, `identity_type`, `risk_tier` | Segment Joiner/Mover/NHI, standard vs. privileged access |
| `requested_at`, `approved_at`, `eligible_at` | Separate wait time and processing time |
| `effective_at`, `due_at` | Constrain authorized activation time and SLA deadline |
| `required_targets`, `target_task_id`, `target_verified_at` | Define and verify per-system completion criteria |
| `verified_at`, `verification_method`, `evidence_ref` | Completion milestone and actual target-system evidence |
| `sla_policy_id`, `sla_version`, `business_calendar_id` | Reconstruct SLA calendar and approved exceptions |
| `status`, `cancelled_at`, `exclusion_reason` | Distinguish completed, open, validly cancelled, and failed |
| `correlation_id`, `owner_team`, `snapshot_at` | Trace across HRIS/IdP/SCIM/apps, coordinate, and report point-in-time |

Every event should carry an **event ID**, timestamp, and correlation ID. Late-arriving events, retries, or duplicate connector records may occur; **idempotency** and constraint checks are critical so one request is not counted multiple times. Reporting snapshots must reflect *as-of* state while preserving logs to reproduce audit results.

## 8. SQL: mean, p50, p95, and backlog

Suppose there is a PostgreSQL table `iam_access_grant_request_snapshot`, with **each `request_id` unique per `snapshot_at`**, containing columns:

- `request_id`, `request_type`, `snapshot_at`, `in_scope`.
- `requested_at`, `eligible_at`, `verified_at`, `due_at`.
- `verified_at` is populated only after **all mandatory targets hold the right permissions and are verified**.
- Durations are calculated as **elapsed wall-clock time**; business-hour policies require separate calendar calculations before feeding KPIs.

Illustrative query cut off at **14:00 on November 23, 2026, Vietnam time (UTC+7)**. It separates completed-request statistics from open backlog:

```sql
WITH scoped AS (
    SELECT
        request_id,
        request_type,
        eligible_at,
        verified_at,
        due_at,
        snapshot_at
    FROM iam_access_grant_request_snapshot
    WHERE snapshot_at = TIMESTAMPTZ '2026-11-23 14:00:00+07'
      AND in_scope = TRUE
      AND eligible_at IS NOT NULL
),
completed AS (
    SELECT
        request_type,
        EXTRACT(EPOCH FROM (verified_at - eligible_at)) / 60.0
            AS fulfillment_minutes
    FROM scoped
    WHERE verified_at IS NOT NULL
      AND verified_at <= snapshot_at
      AND verified_at >= eligible_at
),
completion_metrics AS (
    SELECT
        request_type,
        COUNT(*) AS completed_count,
        ROUND(AVG(fulfillment_minutes)::numeric, 2)
            AS mean_minutes,
        ROUND((
            PERCENTILE_CONT(0.50)
                WITHIN GROUP (ORDER BY fulfillment_minutes)
        )::numeric, 2) AS p50_minutes,
        ROUND((
            PERCENTILE_CONT(0.95)
                WITHIN GROUP (ORDER BY fulfillment_minutes)
        )::numeric, 2) AS p95_minutes
    FROM completed
    GROUP BY request_type
),
backlog_metrics AS (
    SELECT
        request_type,
        COUNT(*) AS eligible_request_count,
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
            EXTRACT(EPOCH FROM (snapshot_at - eligible_at)) / 60.0
        ) FILTER (
            WHERE verified_at IS NULL
               OR verified_at > snapshot_at
        )::numeric, 2) AS mean_open_age_minutes
    FROM scoped
    GROUP BY request_type
)
SELECT
    b.request_type,
    b.eligible_request_count,
    COALESCE(c.completed_count, 0) AS completed_count,
    c.mean_minutes,
    c.p50_minutes,
    c.p95_minutes,
    b.open_count,
    b.overdue_open_count,
    b.mean_open_age_minutes
FROM backlog_metrics b
LEFT JOIN completion_metrics c
       ON c.request_type = b.request_type
ORDER BY b.request_type;
```

**How to read:** `mean_minutes`, `p50_minutes`, and `p95_minutes` cover **completed requests only**; `open_count` and `mean_open_age_minutes` show items waiting; `overdue_open_count` counts late unfinished requests. For the **on-time completion rate**, additionally compute a `due_at` cohort including overdue open requests while excluding not-yet-due requests. Do not use `completed_count / eligible_request_count` in place of the on-time rate.

The SQL example assumes the snapshot contains only valid states at the cutoff time. When historical data is updated late, use **immutable snapshots** or reconstruct state from event logs. Requests with `verified_at < eligible_at`, missing `due_at`, unverified targets, or mismatched time zones must enter a data-quality check queue; never silently edit timestamps to improve results.

### Calculating intervals in Java

In Java systems, timestamps can be stored as `Instant` to represent an absolute point in time, using `Duration` for **elapsed time**:

```java
import java.time.Duration;
import java.time.Instant;

public class AccessGrantTiming {
    public static double minutes(Instant eligibleAt, Instant verifiedAt) {
        if (eligibleAt == null || verifiedAt == null) {
            throw new IllegalArgumentException("Missing timestamps");
        }
        if (verifiedAt.isBefore(eligibleAt)) {
            throw new IllegalArgumentException("Verified before eligible");
        }
        return Duration.between(eligibleAt, verifiedAt).toMillis() / 60_000.0;
    }
}
```

This method is valid for **elapsed minutes**; it does **not** automatically compute business hours, holidays, or paused SLA intervals. If those rules are needed, the system must have a tested calendar and business logic, then store the calculated deadline alongside the policy version.

## 9. Diagnosing causes of slow access provisioning

Increased duration can stem from very different stages. To improve, measure intermediate milestones such as `identity_verified_at`, `approved_at`, `provisioning_started_at`, `idp_updated_at`, `target_updated_at`, and `verified_at`.

| Issue | Signal in data | Investigation direction |
|---|---|---|
| Missing HR/partner info | `requested_at → eligible_at` drags out | HRIS data completeness, identity verification, accountable owners |
| Slow approvals | High approver wait time | RBAC/ABAC, SoD, approval tiers, approver delegation, leave calendars |
| Provisioning queue | Large `eligible_at → provisioning_started_at` | Worker capacity, priority, concurrency limits, scheduler |
| SCIM/API errors | High retries, rate limits, timeouts, bad mapping | Connector logs, idempotency, retry policy, API quotas |
| Slow target app sync | IdP/SCIM done yet target not effective | Caching mechanisms, eventual consistency, batch sync |
| Slow final verification | Target holds permission yet `verified_at` updates late | Improve health checks, readback APIs, and confirmation events |
| Over-provisioning for speed | Fast "completion" yet unapproved entitlements appear | Block excess grants, baseline policies, least privilege, reviews |
| Multi-target request delayed by one step | Other targets finished; one target drags on | Separate task-level metrics, prioritize bottleneck connector |
| Service account secrets/keys | Account created yet workload cannot authenticate | Owner, tokens/certs, federation, key policy, and runtime config |

When reading dashboards, segment by **request type, permission sensitivity, target system, handling team, time zone, tenant, and business state**. Do not compare p95 for basic access against p95 for multi-approval privileged access without surfacing policy differences.

A metric can improve **by cutting control steps**. Therefore, track concurrently **right-permission grant rate, SoD violations, excessive permission count, review decisions needing correction, and rollback incidents**. The goal is **granting the right permissions faster within authorized limits**, not merely shrinking timestamps.

## 10. Combining with SLAs and other IAM KPIs

**Access provisioning time** answers "How long does it take?". **On-time provisioning rate** answers "How many requests meet the deadline?". Both are necessary and neither replaces the other.

For example, two requests each take **45 minutes**; request A has a 30-minute SLA so it is late, while request B has a 60-minute SLA so it is on time. Same duration, different SLA outcome. Likewise, a 15-minute request can still be late if the business deadline was 10 minutes or the employee's readiness time already passed.

A dashboard should include:

| Metric | Purpose |
|---|---|
| **Mean fulfillment time** | Average processing duration after eligibility |
| **p50 / p95 fulfillment time** | Typical experience and slow-processing tail |
| **End-to-end lead time** | Total requester wait time, including approvals |
| **Approval/eligibility lead time** | Separate business/approval delays from technical execution |
| **On-time provisioning rate** | Percentage of due obligations/requests meeting SLA |
| **Overdue-open count and age** | Count and status of late unfinished requests |
| **Connector retry/error rate** | Where sync failures and delays originate |
| **Correct-permission fulfillment rate** | Percentage of requests granted exact approved permissions |
| **Deprovisioning time / on-time rate** | Duration and timeliness of removing old Mover/Leaver permissions |
| **Residual access / excessive permissions** | Remaining risk from unrevoked or overly broad permissions |

Set **SLOs** to realistic targets, e.g., "monthly p95 fulfillment time for standard permissions under 120 minutes, while over 98% of due requests meet SLA." This is strictly **illustrative**, not a universal standard. State priority tier, request scope, time unit, and data source limitations when publishing.

Alerts can fire when a request approaches its deadline with mandatory targets unfinished, when backlog exceeds capacity, when p95 rises persistently, or when a connector exhibits high error rates. For privileged access and sensitive operations, alerts must consider **risk, approvals, and audit evidence**, not latency alone.

## 11. Common mistakes

1. **Starting the clock when a worker runs instead of when the request becomes eligible:** hides queue wait time.
2. **Stopping the clock upon sending a SCIM/API command:** does not guarantee permissions are effective on the target system.
3. **Using SSO login alone to confirm permissions:** successful sign-in does not guarantee needed entitlements exist.
4. **Averaging individual target times to represent multi-target requests:** ignores the slowest target that governs end-to-end completion.
5. **Mixing different permission types/SLAs:** p95 is easily skewed by mix shifts, making true root causes hard to find.
6. **Analyzing only closed requests:** misses requests stuck open too long and overdue.
7. **Treating `last_login` as provisioning time:** users may log in late even when access was ready, or use APIs instead of interactive logins.
8. **Ignoring time zones, business hours, and holidays:** creates large errors on weekend-spanning or multi-region requests.
9. **Not storing SLA version and original deadline:** policy changes break historical report reproducibility.
10. **Counting validly cancelled requests without rules:** distorts comparisons or incentivizes dropping hard cases from samples.
11. **Counting retries as new requests:** alters sample counts and percentiles.
12. **Cutting time by granting default admin rights:** increases excessive permissions and SoD risk.
13. **Treating on-time new grants as Mover completion:** old permissions may still persist.
14. **Measuring only human accounts:** misses service/workload identities, cloud permissions, API tokens, and JIT workflows.
15. **Reporting p95 without stating calculation method and sample size:** especially misleading with few observations or incomplete data.

## 12. Self-check exercises

**Question 1.** A request is created at 09:00, becomes eligible at 09:30, and is verified with full permissions at 10:15. Calculate end-to-end lead time, pre-fulfillment time, and fulfillment time.

**Answer:** End-to-end **75 minutes**, pre-fulfillment **30 minutes**, fulfillment **45 minutes**. The sum 30 + 45 = 75 minutes holds when the three milestones follow the same timeline.

**Question 2.** A request provisions three systems, all becoming eligible at 08:00. Target A completes at 08:05, B at 08:20, C at 09:00. What is the provisioning time for the whole request? What is the target average time?

**Answer:** End-to-end request **60 minutes** because A, B, and C are all needed. Target average **(5+20+60)/3 ≈ 28.33 minutes**. The two metrics use different units.

**Question 3.** There are 10 completed requests with fulfillment times (minutes) of 5, 10, 15, 20, 25, 30, 40, 55, 70, 90. What are the mean and median?

**Answer:** Mean **36 minutes**; median **27.5 minutes**. Using `PERCENTILE_CONT(0.95)`, p95 is **81 minutes**; using nearest-rank, p95 is **90 minutes**.

**Question 4.** Besides the 10 completed requests, one request has been open for 180 minutes and is overdue. Should it be dropped from all reports because it lacks `verified_at`?

**Answer:** **No.** It cannot be placed in the completed-time distribution as a final outcome, yet must be recorded in the **open/overdue backlog** and evaluated in the due-cohort on-time SLA metric.

**Question 5.** SCIM reports success at 13:50, yet the target application confirms permissions ready at 14:10. The SLA deadline is 14:00. Is the request on time?

**Answer:** **No**, if completion criteria require permissions to be effective at the target application. `verified_at = 14:10` makes it **10 minutes** late; receiving the SCIM command before 14:00 is insufficient.

**Question 6.** A Mover employee receives new-role permissions in 20 minutes yet keeps administrative permissions from the old role. Can we conclude the JML process is safe solely because provisioning time is short?

**Answer:** **No.** Measure **deprovisioning** of old permissions, excessive permissions, and potential SoD violations separately, and verify permission removal at target systems.

**Question 7.** A workload needs bucket-read permission and uses a certificate provisioned via a pipeline. The connector creates the cloud role in 2 minutes, yet the certificate fails and the workload cannot access the resource. Is the endpoint reached?

**Answer:** **Not yet**, if request criteria include ability to authenticate and read the intended resource. Fix the certificate, verify owner/permission scope, and confirm the workload is actually permitted access.

## Key takeaways

**Access provisioning time** must be measured from a **clearly defined start milestone** (`requested_at` or `eligible_at`) to **when the right permissions are verified across all mandatory systems** (`verified_at`). Separate **end-to-end lead time** from **fulfillment time**, distinguish requests from target tasks, apply **mean/p50/p95** with a consistent method, and always pair with **open backlog, overdue counts, and on-time provisioning rate**. When applied across Joiner–Mover–Leaver, IdP, SSO, SCIM, RBAC/ABAC, and service accounts, speed measurement must accompany **right-sized provisioning, auditing, and old-permission revocation** to reduce residual access.
