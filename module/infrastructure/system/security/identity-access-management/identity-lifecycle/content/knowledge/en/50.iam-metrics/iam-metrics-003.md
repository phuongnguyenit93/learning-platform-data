# On-Time Provisioning Rate in IAM: SLA Definition and Accurate Measurement

**On-time provisioning rate** measures the percentage of identity, account, or access provisioning requests that are **completed and verified on or before the committed deadline**. In *Identity Lifecycle Management*, this metric evaluates whether a new employee (*Joiner*), a role-transferring user (*Mover*), or a new workload receives the ability to work on time while still complying with access controls.

This metric belongs to the **IAM metrics** group of the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE` module. The learning scope connects Joiner–Mover–Leaver events with HR sources, the Identity Provider (*IdP*), Single Sign-On (*SSO*), provisioning synchronization (*System for Cross-domain Identity Management — SCIM*), **RBAC/ABAC** permission policies, service accounts, and audit evidence. Measuring on-time provisioning must go hand in hand with granting **the right permissions**, because finishing fast while over-provisioning can increase security risk.

After this lesson, learners can identify SLA start and end milestones, construct consistent numerators and denominators, calculate the metric on sample data, design reporting queries, and spot measurement practices that embellish numbers while hiding overdue requests.

## 1. What is provisioning, and what does "on time" mean?

**Provisioning** in IAM is the process of creating and configuring an identity or account along with the required permissions in target systems based on a verified and approved need. For example, when an employee joins, the source system generates an event; the IdP creates an identity record; SCIM/APIs create accounts in applications; RBAC/ABAC determine the required roles or attributes; and a final verification step confirms the person has been granted access in accordance with policy.

Do not equate the following events:

| Technical milestone | What occurred | Meets "provisioning complete" criteria? |
|---|---|---|
| Request received from HRIS or identity management system | Need was generated | **Not yet**; verification/approval may still be missing |
| IdP creates identity or account | Record exists in identity store | **Not necessarily**; mandatory apps may not have received accounts yet |
| User can log in via SSO | Federated authentication succeeded | **Not necessarily**; required resources and permissions not yet confirmed |
| SCIM/API returns success status code | Target system accepted the operation | **Not necessarily**; final state or actual permissions may need reconciliation |
| All mandatory resources have correct, verified accounts/permissions | Request completion criteria met | **Yes**, if provisioning matches the request and has evidence |

A request is considered **on time** when:

1. The request is in measurement scope and has a **valid deadline** (`due_at`).
2. The system records an **actual completion** timestamp (`fulfilled_at`) when **all mandatory steps** meet acceptance criteria.
3. `fulfilled_at <= due_at`, with both timestamps using the same time basis and SLA rules.

If past due and still unfinished, the request must still be counted as **late** once the measurement period reaches its due time. This is critical: counting only closed requests artificially inflates the on-time rate by dropping backlogged work.

## 2. Defining measurement units and SLA milestones

Before calculating, agree on the **measurement unit**. There are two valid approaches, answering two different questions:

| Unit | Completion criterion | When to use |
|---|---|---|
| **Provisioning request** (`request_id`) | All **mandatory** resources/permissions in request scope are verified complete | Measure Joiner/Mover experience and business commitments |
| **Target provisioning task** (`target_task_id`) | A specific account or permission set on one system is complete | Diagnose capacity/health of individual IdP/SCIM/API connectors |

For example, a request to provision four mandatory applications finishes three on time and one late. The result by **request** is **0/1 on time**; the result by **target task** could be **3/4 on time** if all four tasks shared the same deadline. The two numbers do not conflict: they measure two different units. Do not substitute the task-level denominator when reporting end-to-end user experience.

Minimum fields for an SLA record:

| Field | Content and notes |
|---|---|
| `request_id`, `identity_id` | Unique request key and subject identifier; one identity can have multiple requests |
| `request_type` | Joiner, Mover, service-account provisioning, or other controlled type |
| `requested_at` | Time request was received, used for analyzing total wait time |
| `approved_at`/`eligible_at` | Milestone when SLA eligibility starts per policy; must be stored separately from `requested_at` |
| `effective_at` | Time HR/permission change takes effect, if using start-date-based deadlines |
| `sla_policy_id`, `sla_version` | Policy applied when the request started, preventing retroactive deadline changes when policies update |
| `due_at` | Committed completion deadline computed per policy |
| `fulfilled_at` | Time when all mandatory items are verified complete; null if still open |
| `status`, `cancelled_at` | Current state and valid cancellation evidence, avoiding arbitrary exclusions |
| `required_targets`, `verified_targets` | List of mandatory resources and reconciliation results with evidence |
| `owner`, `correlation_id`, `trace_id` | Accountable person/team and links to logs, events, or connectors |

### Which start milestone is right?

The start time is determined by **business commitment**, not whatever timestamp is convenient for the measurement system:

- **Post-approval SLA:** starts at `eligible_at`/`approved_at` when identity data is complete, approvals are valid, and the request can be processed. For example, a 4-business-hour SLA from eligibility.
- **Start-date readiness commitment:** the deadline may be **08:00 on the employee's start date**, even if the request was submitted days earlier. Under this model, provisioning completion must meet the effective milestone, rather than only measuring duration from when a worker started running.
- **Milestones by service and priority:** standard access grants, privileged access requiring extra approval, after-hours partners, or service accounts may have different SLAs. Publish each policy tier.

Example: a request is approved at **10:00 on a business day**, the SLA is **4 business hours**, and working hours run continuously until 17:00. The deadline is **14:00**. If the final application confirms full permissions at **14:12**, the request is **12 minutes late**, even if the worker sent the SCIM command successfully at 13:55.

If an SLA is calculated in business hours, time zones, holidays, and regional calendars must be defined. Store timestamps with offsets or in UTC, and store the version of the calendar used to compute the deadline. Some policies allow pausing the SLA while waiting for supplemental approvals or requester info; pause only if **pause rules are predefined with reason codes and timestamps**, and never push out `due_at` after discovering a request is already late.

## 3. On-time provisioning rate formula

Select a reporting period based on a **due-date cohort**, such as requests whose `due_at` falls in November and are **already due as of the data cutoff time**. This prevents backlogged requests from being omitted.

Let:

- (E): set of **eligible requests already due** in the period, after applying defined and approved cancellation exclusions.
- (T): subset of (E) completed and verified at `fulfilled_at <= due_at`.
- (L): set of requests in (E) completed **after the deadline** or **not yet completed past the deadline**.

When every request is classified exactly once, (E=T\cup L) and (T\cap L=\varnothing). The rate is:

\[
\boxed{\text{On-time provisioning rate}=\frac{|T|}{|E|}\times100\%}
\]

The corresponding **late rate** equals (100\%-\text{On-time provisioning rate}\), provided all eligible due requests are accurately classified as on time or late.

**Exclude from the denominator** requests whose deadlines have not yet arrived at the cutoff time, as they have not had the full allotted execution window; likewise, do not automatically place requests **validly cancelled before their deadline or before execution** into the late bucket. Requests cancelled after already becoming overdue require a dedicated rule with an audit trail; do not delete them from history to boost KPIs. When a request undergoes a significant scope change, the system must version the request/SLA or split it into a new request under a consistent policy.

### Complete calculation example

During the period, the system records **120 provisioning requests** considered for reporting:

| Request group | Count | Included in due denominator? |
|---|---:|---|
| Completed on or before deadline | 84 | Yes, on time |
| Completed after deadline | 9 | Yes, late |
| Past deadline and still open | 7 | Yes, late |
| Not yet due at cutoff time | 8 | Not yet |
| Validly cancelled before processing, with evidence and per exclusion rules | 12 | No |
| **Total** | **120** | **100 eligible due requests** |

Then:

\[
\text{On-time rate}=\frac{84}{84+9+7}\times100\%=84\%
\]

The late rate is **16%**. Taking only **completed** requests would misreport the rate as (84/(84+9)\approx90.32\%\), because the **7 overdue open requests** vanish from the denominator. Adding the 8 not-yet-due requests would artificially depress the rate because they have not had their full execution window.

Publish alongside the main rate: **84 on time, 9 completed late, 7 overdue open, 8 not yet due, and 12 validly cancelled**. These counts let readers verify the calculation and backlog quality.

## 4. Connection to Joiner–Mover–Leaver and access controls

### Joiner: ready to work on day one

A new employee typically needs profile verification, an IdP identity, MFA/SSO, and accounts/permissions in mandatory applications. A provisioning request is on time when it meets predefined **readiness criteria**. If email and SSO work but a critical business system lacks permissions, end-to-end provisioning is not complete.

For example, HRIS reports an employee starting at 08:00 Monday; the finance application requires the `finance_analyst` role and an internal management system needs appropriate access. If the IdP finishes on Sunday but finance app permissions finish at 09:10 Monday, the 08:00 readiness SLA is **breached**, even if the SCIM connector reported success earlier while actual permissions were not yet present.

### Mover: grant new permissions on time, revoke old permissions per policy

When a user changes roles, RBAC/ABAC determines which permissions must be **newly granted** and **revoked**. An on-time provisioning metric can track the speed of granting new permissions; however, it **does not prove old permissions were removed**. A separate deprovisioning/revocation metric is required, and both obligations can be tied into an overall Mover workflow.

For example, an employee transfers from Support to Analytics: they receive the analyst role before the deadline yet keep the Support team's sensitive data export permission. New provisioning may be on time, but **the Mover workflow is not safely complete** because **residual access** was created.

### Leaver: measure access revocation, do not equate with provisioning

Leaver focuses on **disabling identities, terminating access sessions, and revoking target accounts/tokens and permissions**. Therefore, a separate **on-time deprovisioning rate** metric is needed, typically with shorter deadlines depending on risk level. Never use a high provisioning rate to claim departed personnel no longer have access.

### Service accounts and workload identities

Service accounts, bots, and workload identities also generate time-bound provisioning needs: creating an identity for a new service, assigning least-privilege API permissions, binding an owner, managing secrets/certificates, or using workload federation. The SLA can be measured from deployment approval. Acceptance criteria should verify **owner, permission scope, lifecycle, and secure authentication capability**, rather than only checking that an account name was created. Break-glass or temporary access requires separate approval, expiration, and logging workflows.

## 5. Implementation flow and completion evidence

A reliable measurement design can be described as follows:

```mermaid
flowchart TD
    A[HRIS / verified request] --> B[Approve and normalize request]
    B --> C[Compute SLA, store due_at and mandatory scope]
    C --> D[IdP: identity and RBAC/ABAC policy]
    D --> E[SSO / SCIM / provisioning API]
    E --> F[Target applications and systems]
    F --> G{All mandatory items verified?}
    G -->|No| H[Retry / error handling / reconciliation]
    H --> F
    G -->|Yes| I[Store fulfilled_at and evidence]
    C --> J[SLA event and deadline store]
    I --> J
    J --> K[Due cohort reconciliation and dashboard]
```

It is recommended to store **immutable (append-only) events** for: request eligibility, approval, initial deadline, justified SLA changes, provisioning command dispatch, target system response, permission verification, completion, and cancellation. Use `request_id`/`correlation_id` to link steps. Some connectors may emit duplicate events or reprocess after timeouts; handling must be **idempotent** so a single request is not counted multiple times.

Specifically:

- **Completion milestone must reflect verified results.** An `HTTP 200`/`201` status or successful enqueue operation may only show the API accepted the request. Depending on the application, you may need to read back the account, check role/group mappings, or receive a completion verification event.
- **A request is closed only after all mandatory targets complete.** Optional resources clearly identified upfront can be tracked separately; never silently downgrade a failed item from "mandatory" to "optional" just to meet SLA.
- **Do not erase failure history upon successful retry.** Retain start time, attempt count, error codes, confirmation time, and original deadline; retrying past SLA is still late.
- **Ensure snapshot consistency.** A dashboard at time (t) considers only states/events effective on or before (t); late-arriving data must be logged and governed by a transparent backfill policy.
- **Protect personal data.** Summary reports can avoid displaying names/emails; drill-downs into identities, approval states, and logs should be restricted by RBAC/ABAC with access trails logged for audit.

## 6. SQL example for due-date cohort rate

Suppose the system has normalized an `iam_provisioning_requests` table with **exactly one row per `request_id`**. The table contains `approved_at`, `due_at`, `fulfilled_at`, `cancelled_at`, `eligibility`, and `request_type`, and `fulfilled_at` is populated only when **all completion conditions have been verified**. Only cancellations eligible under policy have `eligibility = 'excluded'`; requests cancelled after breaching SLA remain in measurement scope.

The PostgreSQL query illustrates the cohort **due in November 2026**, cut off at **14:00 on November 23, 2026, Vietnam time (UTC+7)**:

```sql
WITH eligible_due AS (
    SELECT request_id, request_type, due_at, fulfilled_at
    FROM iam_provisioning_requests
    WHERE eligibility = 'in_scope'
      AND approved_at IS NOT NULL
      AND due_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND due_at <  TIMESTAMPTZ '2026-12-01 00:00:00+07'
      AND due_at <= TIMESTAMPTZ '2026-11-23 14:00:00+07'
), counts AS (
    SELECT
        request_type,
        COUNT(*) AS due_requests,
        COUNT(*) FILTER (
            WHERE fulfilled_at IS NOT NULL
              AND fulfilled_at <= due_at
        ) AS on_time_requests,
        COUNT(*) FILTER (
            WHERE fulfilled_at > due_at
              AND fulfilled_at <= TIMESTAMPTZ '2026-11-23 14:00:00+07'
        ) AS completed_late,
        COUNT(*) FILTER (
            WHERE fulfilled_at IS NULL
               OR fulfilled_at > TIMESTAMPTZ '2026-11-23 14:00:00+07'
        ) AS overdue_open_as_of
    FROM eligible_due
    GROUP BY request_type
)
SELECT
    request_type,
    due_requests,
    on_time_requests,
    completed_late,
    overdue_open_as_of,
    ROUND(
        100.0 * on_time_requests / NULLIF(due_requests, 0), 2
    ) AS on_time_rate_pct
FROM counts
ORDER BY request_type;
```

**Implementation note:** this example assumes `eligibility`, `due_at`, and `fulfilled_at` reflect **the state effective at the cutoff time**. To accurately recompute historical reports, use snapshot tables or reconstruct *as-of* state from event logs; querying a current-state table can cause inaccuracies if cancellation dates, SLAs, or states were altered after the cutoff time. If the SLA allows pauses, use the deadline calculated under the **valid rule version**, while retaining an audit trail of the original deadline and changes. `NULLIF` prevents division by 0; when `due_requests = 0`, the rate should display **N/A**, not default to 100%.

Before trusting SQL metrics, verify:

1. Each request is counted **exactly once**, even with multiple SCIM events or multiple targets.
2. `fulfilled_at` corresponds to **final verification evidence**, not a dispatched command or manually closed ticket.
3. Not-yet-due, validly cancelled, and overdue open requests are classified strictly as defined.
4. Time ranges, time zones, and period boundaries (start inclusive, end exclusive) are consistent.
5. `request_type`, priority levels, and SLA policies can be grouped without changing the counting unit.

## 7. Reading dashboards and diagnosing causes of delays

An aggregate rate can conceal a severely delayed subgroup. For example, an enterprise-wide 96% rate could simultaneously hide 99% on office systems and 75% on finance applications. Break down metrics by:

- **Request type:** Joiner, Mover, service account, standard or privileged access.
- **Target system/connector:** IdP, SCIM, custom APIs, and manually processed applications; this slice should use *target task* metrics.
- **Business unit, tenant, region, and time zone:** evaluate different SLA calendars fairly.
- **Risk level, priority, and approval dependency:** spot queues stalled at verification, approval, or execution stages.
- **Backlog status:** overdue open, completed late, pending but not yet due.

Important supporting metrics:

| Metric | Question and how to read |
|---|---|
| **Overdue-open count** | How many overdue requests are still unfinished? Prioritize by overdue duration and risk |
| **p50/p95 processing time** | How long do completed requests typically take? Measure from a consistent start milestone to verification |
| **Age of open requests** | How long have currently open requests been waiting? Avoid looking only at completed requests |
| **Connector error and retry rate** | Which stage slows provisioning: API, rate limit, mapping, or input data? |
| **Right-permission completion rate** | How many requests received exact permissions per approval criteria? Prevents over-provisioning to game speed KPIs |
| **On-time deprovisioning rate** | Were old Mover or Leaver permissions revoked on time? Track separately from provisioning |

**Percentile trap:** computing p95 only on completed requests can hide requests stuck open for too long. Always display overdue backlog and sample size alongside p95. Moreover, rates on overly narrow subgroups may not represent the overall business; the dashboard should clearly publish exclusion policies, cohort methodology, and cutoff timestamps.

When the rate drops, operations should trace events to identify root causes: HRIS sending incomplete data, slow verification steps, unclear RBAC/ABAC approvers, failed SCIM syncs, overloaded target applications, or final checks not reflecting actual state. The goal is to **reduce time from request eligibility to the user receiving the right permissions** and eliminate bottlenecks with evidence.

## 8. SLA, SLO, and alerting

An **SLA** is the time commitment applied to a class of requests; an **SLO** is an aggregate operational objective, for example: "At least 98% of standard access requests due in the month are completed within SLA." The 98% figure is only an example; enterprises must determine targets based on business needs, resources, risk levels, and real agreements.

If there are 1,000 eligible due requests and the SLO is set at 98%, the maximum allowed late requests in this example is **20**. At 21 late requests, the target is missed. This is the **error budget** interpretation within KPIs, though it should only be used when the denominator and exclusions are clear; never close tickets, alter deadlines, or drop overdue open requests to preserve the budget.

Practical alerts can trigger when a request is still missing mandatory targets near `due_at`, when it has passed `due_at`, or when a connector shows anomalous error counts. All alerts should include `request_id`, owner, deadline, stuck target system, latest event, and log links for operations to act on, while avoiding exposing unnecessary personal data on broad alert channels.

## 9. Common mistakes

1. **Using only completed requests as the denominator:** omits overdue open requests, artificially inflating the rate.
2. **Using ticket closure time as `fulfilled_at`:** tickets may close before accounts/roles are actually ready or close late despite completion.
3. **Looking only at IdP or SSO state:** being able to authenticate does not guarantee sufficient permissions in target applications.
4. **Adding target tasks directly to request counts:** changing the counting unit makes end-to-end KPIs hard to interpret.
5. **Shifting deadlines when close to breaching without policy:** causes data to no longer reflect initial commitments.
6. **Giving all requests the same SLA:** ignores start-date readiness needs, critical applications, service accounts, and privileged cases.
7. **Optimizing time by granting broad permissions:** high on-time rate yet violates least privilege; permissions must be checked against RBAC/ABAC and approval evidence.
8. **Ignoring Mover/Leaver:** on-time granting of new permissions does not mean old permissions were removed; revocation workflows must be measured separately.
9. **Not reconciling events and timestamps:** clock skew, duplicate event processing, or missing SCIM logs make completion times unreliable.

## 10. Self-check questions

**Question 1.** There are 50 due requests: 39 on time, 6 completed late, and 5 still open and overdue. What is the on-time provisioning rate?  
**Solution:** (39/(39+6+5)\times100\%=78\%\). Do not exclude the 5 unfinished requests.

**Question 2.** A Joiner request needs three mandatory systems. Two systems finish provisioning before 08:00; the final system confirms completion at 08:20. The readiness deadline is 08:00. Is it on time?  
**Solution:** No. If the KPI measures end-to-end requests, the whole request is late; individual target statuses should be retained and analyzed for investigation.

**Question 3.** A request is approved at 10:00 with a 4-business-hour SLA and completes at 13:50, but the account receives unapproved administrative privileges. Should this be recorded as a successful provisioning?  
**Solution:** It must not be considered **validly** complete if acceptance criteria include granting the right permissions. Correct the error, reconcile permissions, and use the completion timestamp after all conditions are met; never treat over-provisioning as a way to meet SLA.

**Question 4.** After a department transfer, an employee receives new permissions within SLA, but old permissions remain. What happens to the KPIs?  
**Solution:** Provisioning of new permissions may be on time, but the old-permission revocation rate fails; the overall Mover workflow must report both aspects to detect residual access.

**Question 5.** A request has a deadline tomorrow but finished today. Why not add it immediately to the "due as of today" cohort?  
**Solution:** The `due_at` cohort locks only requests already due for consistent comparison against overdue backlogs; this request will be recorded as on time when its due date falls within the reporting cutoff. If early progress visibility is desired, display an **early completed** group separately.

## Key takeaways

On-time provisioning rate is meaningful only when the **counting unit**, **verified completion criteria**, **deadline milestone**, and **due-request denominator** are clearly published. The core formula is **eligible due requests completed on time / total eligible due requests**. To manage the IAM lifecycle effectively, reconcile actual state across the IdP and target applications, track SCIM errors, enforce permissions via RBAC/ABAC, remember service accounts, and pair the on-time provisioning rate with the **on-time deprovisioning rate** to reduce residual access.
