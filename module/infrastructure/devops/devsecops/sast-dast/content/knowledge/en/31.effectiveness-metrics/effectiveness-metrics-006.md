# Measuring Overdue Exception Rate and Remediation Deadline Compliance

## Learning Objectives

After this lesson, learners will be able to:

- Explain what a **security exception** is, why exceptions are time-bound, and distinguish them from raw alerts, false positives, suppressions, risk acceptance, and remediated vulnerabilities.
- Design an **exception lifecycle** with requester, approver, scope, risk, mitigating controls, expiration date, remediation due date, and closure evidence.
- Measure two distinct metrics: **open expired-exception rate** and **remediation deadline compliance**, avoiding merging both clocks into one ambiguous percentage.
- Define accurate numerators, denominators, eligible case sets, timestamps, timezones, and rules for pending, extended, closed, and reopened exceptions.
- Distinguish **due-date cohort SLA compliance** from on-time closure rates within a period, explaining selection bias from counting closed items only.
- Read sample data tables, calculate rates, stratify by severity, team, and backlog age, and spot artificially polished signals caused by deadline edits or deleted alerts.
- Design event data and illustrative SQL queries to compute reproducible metrics, verify each exception's integrity, and trace approval history.
- Use SAST (**Semgrep, CodeQL**) and DAST (**OWASP ZAP**) outputs to track remediation, exceptions, and CI/CD quality gates without equating **scanner stopped alerting** with **risk resolved**.
- Propose dashboards, alert thresholds, escalation rules, audit logs, and test cases that defeat “false green” conditions.

## 1. The Measurement Problem in DevSecOps

Module **DEVSECOPS_SAST_DAST** teaches how to distinguish static source code analysis (**SAST**) from dynamic testing on running applications (**DAST**), read and verify vulnerability findings, and integrate tools like **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. Under continuous scanning, teams cannot merely count alerts: they must know **whether risks were fixed on time or temporarily accepted under proper authority**.

For example, a reporting system carries a finding about cross-customer data reads:

~~~text
Finding: SEC-142 — suspected BOLA at GET /api/reports/{id}
Source: CodeQL + staging API integration/DAST test
Owner: team-reports
Triage severity: HIGH
Status: verified, unremediated
Plan: enforce owner/tenant check prior to reading data
Temporary exception: permitted conditionally only in defined environment
~~~

If the team cannot deploy the fix immediately due to an upstream dependency, they can **request an approved exception** with explicit scope, time limit, and mitigating controls. However, **an exception does not delete the vulnerability** or turn risk into safety. Once the period ends while the finding remains open or lacks a valid re-approval, operational status must surface clearly.

A dashboard reporting only “open findings rate = 20%” fails to answer:

1. How many **expired exceptions** still have unaddressed risk?
2. How many items **due for remediation** are currently late?
3. Did the team **close on time** the obligations that came due?
4. Are repeatedly extended cases hidden from metrics?
5. Was data computed across consistent tools, project scopes, risk policies, and time windows?

### 1.1. Two Clocks to Track in Parallel

| Clock | Question | Example |
|---|---|---|
| **Exception validity** | Until when does the organization accept this risk under approved conditions? | Exception valid only through end of Dec 03 |
| **Remediation deadline** | By when must the finding or remediation action be completed and verified? | Fix and verification due before end of Dec 05 |

These can be **two different dates**. An expired exception whose remediation deadline has not yet arrived still requires **escalation or a fresh risk decision**. Conversely, an active exception does not entitle a team to ignore a committed remediation deadline.

### 1.2. Never Treat “0 New Findings” as Success

~~~mermaid
flowchart TD
    A[SAST/DAST finding] --> B[Triaging: duplicate, false positive, or real risk?]
    B --> C{Risk needs action?}
    C -->|No, with evidence| D[Close per review process]
    C -->|Yes| E[Owner + remediation SLA]
    E --> F{Temporary exception needed?}
    F -->|No| G[Fix + test + verification]
    F -->|Yes| H[Time-bound approved risk acceptance]
    H --> I[Monitor conditions, expiry, due date]
    I --> J{Remediated with evidence?}
    J -->|Yes| K[Close finding/exception with evidence]
    J -->|No| L{Any deadline exceeded?}
    L -->|Yes| M[Overdue / expired, escalation, gate]
    L -->|No| I
    M --> I
    G --> K
~~~

### 1.3. Separating Effectiveness Metrics from Risk Decisions

**A good metric** exposes where action is needed; it **does not unilaterally decide** whether a release ships. An exception may be approved on time yet carry risk too severe for production deployment. Conversely, an unverified HIGH finding does not automatically equal a confirmed vulnerability. Final decisions must follow risk policy, deployment scope, and concrete evidence.

## 2. Definition and Classification of Exceptions

### 2.1. What Is a Security Exception?

In this lesson, a **security exception case** is a governance record for an **unmet security obligation** permitted to be deferred or handled differently within a **bounded scope** following evaluation and approval by an authorized party. A case may link one or more deduplicated findings while retaining enough detail so individual risks are never obscured.

Minimum contents:

- Which **finding/requirement** is affected, and to what level has it been verified?
- Which **asset, environment, branch/release, endpoint, or component** is covered?
- What are the **risk, impact, rationale**, and who owns the fix?
- Who are the **requester and independent approver** per policy?
- What are the **temporary mitigating controls**, monitoring conditions, and remediation plan?
- What are the **start date, exception expiry date, remediation due date**, and notification recipients upon deadline?
- What checks are mandatory before closing or extending the case?

### 2.2. Do Not Collapse Distinct States into “Exception”

| Concept | Meaning | Include in Approved Exception Denominator? |
|---|---|---|
| **Untriaged alert** | Tool flagged a possibility | No; must pass initial review |
| **Confirmed vulnerability** | Evidenced per policy | Only if linked to an actual exception case |
| **False positive** | Alert lacks underlying issue per evidence | Never disguise as a risk-acceptance exception |
| **Duplicate alert** | Multiple signals for one root cause | Consolidate under canonical finding with lineage |
| **Risk acceptance / exception** | Temporary acceptance bounded by scope, approver, and expiry | Yes, when approval status is valid |
| **Suppression / ignore rule** | Hides a signal inside a tool | Does not prove a valid exception exists |
| **Remediated + verified** | Fixed and verified per requirements | Close case; retain history |
| **Pending exception request** | Request awaiting approval | Track separately; **not active** |
| **Rejected / revoked exception** | Exception denied or revoked | Outside valid active set; risk still needs remediation |

A **Semgrep ignore** or **CodeQL alert dismissal** must never automatically create a valid exception case; governance requires evidence, owner, expiry, and approval. For **ZAP**, failing to scan a private API due to missing sessions is never a valid excuse to waive remediation.

### 2.3. Controlled Exception Lifecycle

~~~text
REQUESTED
  -> UNDER_REVIEW
  -> APPROVED_ACTIVE
     -> EXPIRING_SOON
     -> EXPIRED (if still open and validity lapsed)
     -> EXTENSION_REQUESTED
     -> EXTENDED (after fresh authorized approval)
     -> CLOSED_VERIFIED (remediated with evidence)

UNDER_REVIEW -> REJECTED
APPROVED_ACTIVE -> REVOKED (when risk/conditions change)
CLOSED_VERIFIED -> REOPENED (if fix proves insufficient)
~~~

This is an **illustrative business model**, not a mandatory ticket enum. A case may carry two independent properties simultaneously: *remediation open/closed* and *exception approval active/expired*. In implementation, it is safer to **derive the expired label from timestamps and approval history** rather than relying on a user-editable status field.

### 2.4. Cases Requiring Separate Approval Tiers

Not every vulnerability qualifies for an exception. Organizations may forbid or restrict risk acceptance for severe risks such as mass PII exposure, critical authentication bypass, or legally mandated controls. An exception approved **for staging only** is **not automatically valid in production**.

In all cases, requester authority differs from approver authority. **Owners must not self-extend their own exceptions** when policy mandates independent approval; extensions must be logged before expiry or follow an explicit overdue-handling workflow.

## 3. Normalizing Time, Scope, and Status Before Calculating

### 3.1. Six Critical Timestamps

| Field | Definition | Example |
|---|---|---|
| **first_detected_at** | First time the finding was observed with evidence/trace | Nov 01 |
| **triage_confirmed_at** | Confirmation of risk eligible for SLA tracking | Nov 03 |
| **exception_approved_at** | When a valid approval took effect | Nov 04 |
| **exception_valid_until** | End of risk-acceptance authority | End of Dec 03 |
| **remediation_due_at** | Deadline for verified fix | End of Dec 05 |
| **resolved_verified_at** | When fix verification passed policy | Dec 04 or null |

Also store **`requested_at`**, **`approval_revoked_at`**, **`first_due_at`**, **`current_due_at`**, **`reopened_at`**, owner/severity update timestamps, and report **`snapshot_as_of`**.

Never use **scanner first-seen** by default as the SLA start clock: a rule enabled today can uncover a bug that existed last month. Choose the SLA start milestone per policy and document it.

### 3.2. One Case Record Cannot Replace Event History

A record showing **current due date** Dec 20 does not reveal whether the original commitment was Dec 05. To report extensions, late days, or period SLAs, you must track **who changed the date, when, why, who approved, and the prior deadline**.

~~~yaml
# Illustrative business schema; not native Semgrep/CodeQL/ZAP config.
case_id: EX-101
finding_ids: [SEC-142]
status: OPEN
asset: reports-api
environment: staging
owner_team: team-reports
risk_level: HIGH
approval:
  approved_by: security-risk-owner
  valid_through_local_date: "2026-12-03"
remediation:
  original_due_local_date: "2026-12-05"
  current_due_local_date: "2026-12-05"
  verified_closed_local_date: null
mitigations:
  - "Restrict endpoint within test environment"
  - "Monitor access controls and use synthetic data"
evidence_refs:
  - "SEC-142-triage"
  - "staging-api-test-c120"
~~~

The **`mitigations`** field describes temporary controls; it does not mean the risk vanished. References in the example are synthetic identifiers, not live links.

### 3.3. Time Conventions and Boundaries

In numerical exercises, use:

~~~text
Reporting time T: 00:00 on 2026-12-08, Asia/Ho_Chi_Minh
Reporting date: 2026-12-08
A deadline of Dec 05 remains valid through the end of Dec 05 local time.
At 00:00 on Dec 06, that deadline is considered passed.
Closing on the exact due date counts as on-time in exercises.
~~~

In real systems, store instants in **UTC/`timestamptz`** with explicit deadline policies; convert to reporting timezones only for display rather than comparing locale-formatted date strings. Define boundaries clearly (**`< T` vs `<= T`**), data cutoffs, and holiday/workday calendars when SLAs use *business days*.

Examples:

- Deadline **2026-12-05 23:59:59+07** has passed at T = **2026-12-08 00:00+07**.
- Deadline **2026-12-08 23:59:59+07** has not passed at T.
- If the SLA is **5 business days**, you need an approved holiday calendar and counting rules rather than adding 5 calendar days.

### 3.4. Selecting Counting Units and Reporting Scope

Three common options:

1. **By exception case**: one row per fixed-scope request/approval.
2. **By canonical finding**: one real bug may hold multiple alert/tool references; prevents multiplying risk counts.
3. **By asset/release**: the same bug across environments or assets may hold separate approvals.

Never take raw **Semgrep + CodeQL + ZAP alert counts** as the exception denominator: one BOLA may show up in all three, or one ZAP alert may span many requests sharing one root cause. Define **case keys**, deduplication, and scope explicitly.

An exception covering only **`reports-api/staging`** while the finding exists in production requires a separate risk record for production. Renaming a branch or excluding findings from scans must never erase exception history.

## 4. Defining Overdue Exception Rates

### 4.1. Mandatory Rule: Specify Which Clock Makes an Exception “Overdue”

In practice, **overdue exceptions** can refer to at least two distinct events:

- **Expired exception** (*expired risk acceptance*): the approved risk-acceptance period ended while the obligation/risk in scope remains open.
- **Overdue remediation associated with an exception** (*overdue remediation*): not yet fixed and verified by the remediation due date, whether approval is still active or expired.

Never conflate the two if reports must be auditable. This lesson uses **open expired-exception rate** as the primary metric for *overdue exceptions*, alongside a separate **remediation-overdue rate**. An organization may pick another convention provided it publishes the definition, inputs, and distinct metric names.

### 4.2. Eligible Case Sets

At reporting snapshot **T**, define:

- **O(T)**: exceptions **approved at least once**, within reporting scope, whose remediation obligation is **not closed and verified** at T, and **not revoked/rejected**. This is the cohort of open active or naturally expired approvals.
- **X(T)**: subset of O(T) whose **`approval_valid_until`** passed prior to T with **no valid new extension** covering T.
- **D(T)**: subset of O(T) whose **`remediation_due_at`** passed prior to T without policy-compliant closure evidence.

Cases in **`REQUESTED`/`UNDER_REVIEW`** lacking approval do not enter O(T); they need a separate **pending approval aging** metric. **`REJECTED`** or **`REVOKED`** cases must be tracked as unaccepted open risk rather than hidden inside “approved” exceptions.

### 4.3. Core Formulas

\[
\text{Open expired-exception rate at }T
=\frac{|X(T)|}{|O(T)|}\times100\%
\]

\[
\text{Remediation-overdue rate among open exceptions}
=\frac{|D(T)|}{|O(T)|}\times100\%
\]

To count cases having **at least one of the two issues**:

\[
\text{Rate with at least one overdue alert}
=\frac{|X(T)\cup D(T)|}{|O(T)|}\times100\%
\]

**Never directly add** rates X and D because a case can be both expired and remediation-overdue. Use set union to prevent double counting.

### 4.4. Zero Denominator Is Not 0%

If **O(T) = 0**, the rate is undefined: report **N/A — no open approved exceptions**, rather than filling 0% and claiming policy compliance. You may display total **0 cases** next to N/A.

On dashboards, publish **numerator/denominator** with percentages:

~~~text
Expired-open exceptions: 4 / 7 = 57.1%
Remediation-overdue exceptions: 4 / 7 = 57.1%
Either expired or remediation overdue: 5 / 7 = 71.4%
~~~

These figures will be verified row by row against the sample dataset below; they are not real enterprise data.

### 4.5. Expired Exception with Remediation Due in the Future

Example:

~~~text
EX-03:
  Risk acceptance valid through 05/12
  Remediation due 09/12
  Open at reporting date 08/12
~~~

At T, **approval has expired** even though **remediation is not yet late**. Require an **authorized extension / fresh risk acceptance**, revoke deployment conditions, or apply containment per policy. Never clear the expired flag just because the fix deadline lies ahead.

### 4.6. Conversely, Active Approval with Overdue Remediation Plan

~~~text
EX-04:
  Risk acceptance valid through 20/12
  Remediation due 05/12
  Open at reporting date 08/12
~~~

This case is **not approval-expired** yet **is remediation-overdue**. Escalate the remediation plan and notify the risk owner; never count it as compliant with remediation SLA merely because risk acceptance hasn't lapsed.

### 4.7. Pending Exceptions: A Separate Metric

Unapproved requests must never become implicit acceptances:

\[
\text{Pending approvals past review SLA}
=\frac{\text{Unapproved requests past review due}}{\text{Total pending requests with review due}}\times100\%
\]

If a pending request lacks an explicit review due date, **assign one by policy upfront** rather than silently dropping it from dashboards. Long pending queues extend unowned risk exposure.

### 4.8. Revoked Exceptions

If approval is **revoked** because mitigating controls broke, that is not “expired naturally.” Maintain an explicit **`approval_invalid`/`revoked`** flag with immediate alerting. If policy requires a broader **uncovered open risk** rate combining expired, revoked, and unapproved pending cases:

1. Define source sets and deduplication rules.
2. Do not call the broad metric *expired approved exceptions*.
3. Keep per-case reason codes distinguishing natural expiry, condition breach, and denial.

## 5. Measuring Remediation Deadline Compliance

### 5.1. Defining “Resolved” by Evidence

**Resolved** in this lesson means **fixed and verified** under an authorized workflow—not just a developer dragging a ticket to Done. For a BOLA issue:

- Owner/tenant check fixed in code and deployed in the right build.
- Positive and negative regression tests run for authorized and unauthorized users.
- Results verified on the exact artifact/revision and approved by reviewer.
- Vulnerability gone across all in-scope deployments, or separate cases tracked for remaining deployments.

With Semgrep/CodeQL SAST, an alert disappearing can stem from **rule edits, exclusions, missing sources, or code fixes**. With ZAP DAST, an alert vanishing can stem from **lost sessions, bad seeds, or unreachable private endpoints**. Thus **verified closure** needs trustworthy evidence and scan health.

### 5.2. In-Period On-Time Closure Rate — Intuitive Yet Biased

A common metric:

\[
\text{On-time among cases closed in }P
=\frac{\text{Cases closed in }P\text{ with }resolved\_at\le due\_at}
{\text{Total cases closed in }P\text{ with valid due}}\times100\%
\]

This answers: “Of the cases closed this period, how many closed on time?” Yet it **is blind to overdue cases still sitting open**. When teams close easy on-time tickets while leaving hard overdue ones in the backlog, this rate looks **artificially rosy**.

Therefore, always report **open overdue backlog** and **due-date cohort SLA compliance**.

### 5.3. Due-Date Cohort SLA Compliance

Pick a reporting period **P = [start date, end date)** and evaluate only after all due dates inside P have matured. Define:

- **C(P)**: all in-scope cases whose valid remediation due date **falls within P**, including still-open and late-closed cases.
- **S(P)**: subset of C(P) **verified closed no later than `due_at`**.

\[
\text{Remediation deadline compliance (due cohort)}
=\frac{|S(P)|}{|C(P)|}\times100\%
\]

Cases still **OPEN past due** remain in the denominator and **out** of the numerator. Late closures also remain in the denominator and out of the numerator. Overdue obligations cannot vanish simply because teams leave them open.

**Never score an entire period whose deadlines haven't matured yet.** Reporting on Dec 05 for Dec 01–31 finds many cases not yet due; never mark not-yet-due open cases as SLA breaches.

### 5.4. Original SLA vs Extended SLA?

Maintain **at least two lenses**:

| Metric | Deadline Used | Purpose |
|---|---|---|
| **Original SLA compliance** | First policy/committed due date | Measures true discipline; prevents hiding lateness via deadline edits |
| **Approved current SLA compliance** | Due date after governed extension | Measures execution against governance-adjusted plans |
| **Extension rate** | Extended cases / eligible cases | Detects chronic deferral trends |
| **Late days vs original** | Actual elapsed lag past original due | Measures backlog lateness |

Extension rules must clarify: **approved before or after due**, whether SLA resets retroactively, which findings/assets qualify, and who holds authority. Never overwrite **`original_due_at`** to erase past misses.

### 5.5. Does an Approved Extension Make an Old Case On-Time Again?

Not always. Example:

~~~text
Original due: 05/12
At 06/12: still OPEN, original SLA missed
On 07/12: approved extension to 15/12
At 08/12: current plan deadline not overdue
~~~

**The original SLA remains missed.** Current-plan metrics may show the case is **not currently overdue**, yet history must never claim it met the Dec 05 deadline. Report **original breach**, **current plan status**, and **extension events** together.

### 5.6. Severity of Delay and Days Overdue

A single percentage fails to distinguish a 1-day slip from a 3-month slip:

~~~text
Open overdue days = max(0, reporting_time - original_due_time)
Closed late days = max(0, verified_closed_time - original_due_time)
~~~

In full-day exercises, count full calendar days elapsed after the due date up to reporting or closure date. In production, use exact durations / business-calendar definitions without convenient rounding.

Helpful metrics: **p50/p90/p95 overdue age**, counts overdue **1–7, 8–30, >30 days**, total **risk-weighted overdue days** if policy defines weights, and **oldest critical exception**. Never prioritize by unweighted averages, where hundreds of minor cases mask one long-overdue critical bug.

### 5.7. Severity-to-SLA Rules

Hypothetical policy **for learning calculations**, not a legal standard or default enterprise SLA:

| Post-Triage Severity | Example Fix Window | Required Exception Approver |
|---|---|---|
| CRITICAL | 3 calendar days | Security/risk executive per policy |
| HIGH | 14 calendar days | Security risk owner |
| MEDIUM | 30 calendar days | Security owner and service owner |
| LOW | 90 calendar days | Delegated approver if permitted |

In practice, deadlines may depend on **hours, business days, data class, exposure, deployment, and regulations**. Never copy an illustrative table directly into production CI policy. When severity changes, log **who changed it, when, evidence**, and how SLA recalculates—never alter history silently.

## 6. Complete Calculation Example on One Dataset

### 6.1. Exercise Setup and Cutoff Timestamp

Suppose the system holds **12 previously approved exceptions**, each tied to one non-duplicate remediation obligation in the same reporting scope. As of **00:00 on 2026-12-08**, Vietnam time:

- **Open** means the finding/case is not verified closed as of cutoff.
- **Closed** means fixed and verified on the date shown in Verified closed.
- **Approval until** and **Remediation due** represent the **last valid day** (end of day local time).
- No case has extensions or revocations in this table; due dates are **original due dates**.
- **—** in Verified closed means no closure evidence exists at T.

| Case | Status at T | Approval Until | Remediation Due | Verified Closed | Severity |
|---|---|---|---|---|---|
| EX-01 | OPEN | 03/12 | 04/12 | — | HIGH |
| EX-02 | OPEN | 21/12 | 15/12 | — | MEDIUM |
| EX-03 | OPEN | 05/12 | 09/12 | — | MEDIUM |
| EX-04 | OPEN | 20/12 | 05/12 | — | HIGH |
| EX-05 | OPEN | 01/12 | 06/12 | — | CRITICAL |
| EX-06 | OPEN | 12/12 | 10/12 | — | LOW |
| EX-07 | CLOSED | 12/12 | 05/12 | 04/12 | MEDIUM |
| EX-08 | CLOSED | 12/12 | 05/12 | 07/12 | HIGH |
| EX-09 | CLOSED | 12/12 | 06/12 | 06/12 | LOW |
| EX-10 | CLOSED | 03/12 | 06/12 | 02/12 | MEDIUM |
| EX-11 | OPEN | 03/12 | 07/12 | — | HIGH |
| EX-12 | CLOSED | 20/12 | 06/12 | 07/12 | MEDIUM |

**This table contains synthetic figures solely for practicing metric calculations.** For example, EX-10 closed before its approval expired, so it does not enter expired backlog at T.

### 6.2. Computing Open Expired-Exception Rate

Set **O(T)** consists of 7 cases:

~~~text
EX-01, EX-02, EX-03, EX-04, EX-05, EX-06, EX-11
~~~

Among these, approvals whose validity passed before T:

~~~text
X(T) = {EX-01, EX-03, EX-05, EX-11}
|X(T)| = 4
~~~

Therefore:

\[
\text{Expired open exception rate}=\frac{4}{7}\times100\%\approx57.1\%
\]

### 6.3. Computing Remediation-Overdue Rate

Among the 7 open cases, those whose due date passed before T:

~~~text
D(T) = {EX-01, EX-04, EX-05, EX-11}
|D(T)| = 4
~~~

\[
\text{Remediation overdue open rate}=\frac{4}{7}\times100\%\approx57.1\%
\]

Equal rates here **do not mean the same four cases**: EX-03 is approval-expired yet not remediation-overdue; EX-04 is remediation-overdue yet approval-active.

### 6.4. Non-Overlapping Union

~~~text
Expired X(T) = {01,03,05,11}
Overdue D(T) = {01,04,05,11}
Both         = {01,05,11}
Either       = {01,03,04,05,11}
~~~

By the union formula:

\[
|X\cup D|=|X|+|D|-|X\cap D|=4+4-3=5
\]

\[
\text{Either-condition alert rate}=\frac{5}{7}\times100\%\approx71.4\%
\]

Never add `57.1% + 57.1%` and announce “114.2% overdue exceptions”; that violates denominator and double-counting rules.

### 6.5. Computing Due-Date Cohort SLA Compliance

Select window **Dec 01 through Dec 07, 2026**, i.e., date range **[12/01, 12/08)**. Cases with remediation due inside the window:

~~~text
C(P) = {EX-01, EX-04, EX-05, EX-07, EX-08,
        EX-09, EX-10, EX-11, EX-12}
|C(P)| = 9
~~~

Verified closed on or before due: **EX-07** (04 vs 05), **EX-09** (06 vs 06), and **EX-10** (02 vs 06). EX-08 and EX-12 closed late; EX-01, EX-04, EX-05, and EX-11 remain open.

\[
\text{Due-cohort SLA compliance}=\frac{3}{9}\times100\%=33.3\%
\]

**Open overdue cases must remain in the denominator.** That is why 33.3% reflects due obligations far better than counting only closed tickets.

### 6.6. Computing On-Time Rate Among Closed Cases

5 cases are CLOSED at T (EX-07, 08, 09, 10, 12), with 3 closed on time:

\[
\text{Closed-only on-time rate}=\frac{3}{5}\times100\%=60\%
\]

Comparison:

| Metric | Result | Meaning |
|---|---|---|
| Open approved exceptions expired | 4/7 = **57.1%** | Approvals lapsed while risk remains open |
| Open remediation overdue | 4/7 = **57.1%** | Fix obligations running late |
| At least one overdue condition | 5/7 = **71.4%** | Cases needing action on either clock |
| Due-cohort SLA compliance | 3/9 = **33.3%** | Obligations due in period completed on time |
| Closed-only on-time | 3/5 = **60%** | On-time rate **among closed cases only** |

Showing only **60%** hides 4 due-and-still-open cases. Never substitute 60% for 33.3% without explaining the **different denominator**.

### 6.7. Action Prioritization from the Table

Never rank solely by days late: **EX-05** is CRITICAL, both approval-expired and remediation-overdue, likely demanding higher escalation than EX-01 despite fewer days late. Check exposure, active exploitation, and mitigating controls before finalizing priority.

A sensible policy-driven action order:

1. Escalate cases **lacking valid risk acceptance**, especially EX-05.
2. Review remediation-overdue yet approval-active cases (EX-04) and update fix plans.
3. Track EX-03 (approval expired, fix due upcoming) to decide containment vs extension.
4. Check EX-02 and EX-06 readiness for upcoming deadlines.
5. Keep CLOSED cases in history for SLA tracking rather than deleting them from cohorts.

## 7. Pitfalls in Interpreting Rates and Comparing Across Time

### 7.1. Backlog Percentage Can Drop Without Fixing Anything

Suppose:

~~~text
Week A:  4 expired / 7 open approved exceptions = 57.1%
Week B:  4 expired / 20 open approved exceptions = 20.0%
~~~

Week B's percentage dropped, yet **the absolute expired count is still 4**. Adding 13 brand-new exceptions with distant expiries grew the denominator and made the percentage look nicer while **fixing zero overdue risks**.

Always show **numerator, denominator, percentage, count trends, and severity mix**. For HIGH/CRITICAL risks, absolute counts often matter more than a prettier percentage.

### 7.2. Risk Debt Can Shift from Expired to Renewed

Extending an exception before or after expiry removes it from **`X(T)`** at the next snapshot. That proves nothing about the vulnerability being fixed.

~~~text
EX-01 on 08/12: expired, open
EX-01 on 09/12: approved extension through 31/12, still open
Expired count decreases by 1
Verified fixes added: 0
~~~

Dashboards need a companion axis: **renewal count, original overdue days, total finding age, total risk-acceptance days, extension rationale, and remediation progress**. Otherwise, serial extensions become metric management instead of risk management.

### 7.3. “Stop the Clock” Must Be a Public Policy

Some organizations allow pausing SLA clocks when:

- Waiting on a vendor patch with approved mitigating controls;
- Environment cannot be verified due to a documented outage;
- A security requirement is formally reclassified and confirmed by an independent owner.

Never subtract wait time from SLA merely because a ticket carries a **`BLOCKED`** tag. If pausing exists, store **`pause_started_at`, `pause_ended_at`, `reason`, `approver`, `eligible categories`**, and calculate strictly per approved policy. Alongside **adjusted SLA**, still show **calendar age / original due breaches** so prolonged exposure stays visible.

### 7.4. Different Cohorts Must Not Be Compared Directly

| Reporting Cohort | Question Answered | Caution |
|---|---|---|
| **Open at snapshot** | How many overdue/expired exceptions exist now? | Sensitive to inflows and closures |
| **Due in period** | Among obligations due this period, how many met SLA? | Requires matured period |
| **Closed in period** | Among cases closed this period, how many were on time? | Excludes still-open items |
| **Created in period** | How are newly raised cases handled over time? | Many not yet due; right-censored |
| **Approved in period** | What quality/scope do newly approved exceptions have? | Does not track legacy backlog |

Every trend line must hold the **same formula, same scope, and same policy-change handling**. Switching from a closed cohort to a due cohort must be annotated as a **series reset**, never plotted as a sudden performance gain.

### 7.5. Right-Censoring and Immature Data

A finding opened yesterday with a 14-day due date that is OPEN has **not breached SLA**. Never mark it “on time” or “late” inside a completed due cohort whose window hasn't matured.

For newly opened cohorts, use **age bands**, open percentages, and time-to-remediation analyses accounting for *right-censoring* when statistical skills exist. Never calculate **mean time to remediate (MTTR)** solely on closed cases and declare the backlog healthy: the oldest unresolved cases remain open outside that sample.

### 7.6. Stratifying by Severity, Team, and Deployment

An overall dashboard can hide overdue CRITICAL risks:

| Segment | Open Approved | Expired | Rate |
|---|---:|---:|---:|
| CRITICAL | 2 | 2 | 100% |
| HIGH | 8 | 3 | 37.5% |
| MEDIUM | 25 | 4 | 16% |
| LOW | 65 | 1 | 1.5% |
| **Total** | **100** | **10** | **10%** |

Although the total is just 10%, **2/2 criticals expired** demands immediate escalation. Slice by **severity, owner team, asset criticality, internet exposure, environment, control type, and overdue age**—avoid slicing down to 1-case buckets just to rank teams out of context.

### 7.7. Owner Transfers and SLA Edits

If a finding transfers from Team A to Team B after going overdue, decide explicitly whether accountability binds to the **current owner or owner at due date**. Each serves a distinct purpose:

- **Current owner** drives next remediation steps.
- **Owner at due date** serves compliance auditing against commitments.

Never bounce cases between teams to “erase” overdue history from dashboards. Retain change logs and disclose attribution rules.

### 7.8. Cases That Must Not Leave the Denominator Automatically

- Retroactive extensions granted after breach cannot erase an original SLA violation.
- Open tickets where the scanner went silent due to **exclusions** are not automatically fixed.
- Cases marked **Blocked by vendor** cannot auto-pause unless policy permits.
- Cases awaiting verification after code merge have not achieved **verified closed**.
- Cases reopened due to regression need history rules rather than spawning unlinked duplicates.
- Expired exceptions with an **unapproved** renewal request remain expired unless policy specifies an explicit transition rule.

## 8. Source Data and Reproducible Calculations

### 8.1. Event and Snapshot Model

To compute history accurately, maintain an **append-only event log** or equivalent audit mechanism:

~~~text
CASE_CREATED
FINDING_CONFIRMED
OWNER_ASSIGNED
REMEDIATION_DUE_SET
EXCEPTION_REQUESTED
EXCEPTION_APPROVED
EXCEPTION_EXTENDED
EXCEPTION_EXPIRED (derived event/alert)
EXCEPTION_REVOKED
FIX_SUBMITTED
FIX_VERIFIED
CASE_CLOSED
CASE_REOPENED
~~~

Each event needs **`case_id`, `occurred_at`, `recorded_at`, `actor`, `event_type`, `before/after values`, `approval evidence reference`, `source revision`, and `event ID`**. Time-derived events may be computed dynamically rather than persisted, though notifications still need audit traces. When late data arrives, **restate historical snapshots with versioning** instead of silently editing old tables.

### 8.2. Minimum Data Fields

| Field | Role |
|---|---|
| `case_id` | Persistent identifier for exception |
| `canonical_finding_id` / `finding_refs` | Links Semgrep/CodeQL/ZAP and deduplicated cases |
| `asset`, `environment`, `release_scope` | Approval scope and accountability |
| `risk_level`, `risk_policy_version` | Applied severity/rules, preserving change history |
| `approval_state`, `approved_by` | Only valid approvals count as risk acceptance |
| `approval_valid_until` | Expiry timestamp with extension history |
| `original_remediation_due_at` | Immutable original due date |
| `approved_current_due_at` | Updated due date after governed approval |
| `verified_closed_at` | Timestamp with sufficient fix verification evidence |
| `reopened_at`, `revocation_at` | Event-driven state adjustments |
| `owner_team`, `owner_at_due` | Action owner and audit owner |
| `evidence_refs`, `remediation_sha` | Traceability to fix and verification |
| `snapshot_as_of`, `extraction_version` | Ensures reproducible calculations |

Never store **passwords, bearer tokens, session cookies, or customer data** inside metric records. Reports need only **references to access-controlled evidence**.

### 8.3. Keys, Events, and Anti-Double-Counting

If finding SEC-142 is flagged by:

~~~text
Semgrep: rule spring.authz.missing-owner-check
CodeQL: query object-access-control review
ZAP/API integration: MEMBER_B receives RPT-A
~~~

They can link to **one canonical vulnerability** and **one exception case**, provided **scope, root cause, owner, and accepted risk** align. Never auto-merge two vulnerabilities across different tenants or releases solely because they share a CVE/CWE/rule.

Repeated scanner runs on newer commits must not create “new exceptions” for the same persisting obligation. Use **fingerprint + triage + evidence**, never a raw URL/line string alone as the unique key.

### 8.4. Simulated Snapshot Table for SQL

Suppose the ETL pipeline produced **one row per case per `report_date`** in logical table **`exception_case_snapshot`**:

~~~text
report_date DATE
case_id TEXT
in_metric_scope BOOLEAN
approved_once BOOLEAN
case_state TEXT               -- OPEN or CLOSED
approval_valid_through DATE   -- last valid local day
original_due_date DATE       -- last allowable remediation day
verified_closed_date DATE    -- NULL when not verified
owner_team TEXT
risk_level TEXT
policy_version TEXT
~~~

This example does not depict an actual table of Semgrep, CodeQL, ZAP, PostgreSQL, or any ticketing tool. **Snapshots must be rebuilt from event history under right scopes/permissions**; never build tables directly from mutable fields and assume history stayed intact.

### 8.5. Illustrative SQL: Overdue Exceptions at a Snapshot

In **PostgreSQL** with the columns above, illustrative query:

~~~sql
WITH open_approved AS (
    SELECT case_id, approval_valid_through, original_due_date
    FROM exception_case_snapshot
    WHERE report_date = DATE '2026-12-08'
      AND in_metric_scope = TRUE
      AND approved_once = TRUE
      AND case_state = 'OPEN'
)
SELECT
    COUNT(*) AS open_cases,
    COUNT(*) FILTER (
        WHERE approval_valid_through < DATE '2026-12-08'
    ) AS approval_expired_open,
    COUNT(*) FILTER (
        WHERE original_due_date < DATE '2026-12-08'
    ) AS remediation_overdue_open,
    COUNT(*) FILTER (
        WHERE approval_valid_through < DATE '2026-12-08'
           OR original_due_date < DATE '2026-12-08'
    ) AS either_overdue_open,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE approval_valid_through < DATE '2026-12-08'
        ) / NULLIF(COUNT(*), 0), 1
    ) AS expired_rate_pct
FROM open_approved;
~~~

Against the Section 6 dataset, expected output is:

~~~text
open_cases=7
approval_expired_open=4
remediation_overdue_open=4
either_overdue_open=5
expired_rate_pct=57.1
~~~

**Assumptions:** Data guarantees one row/case/snapshot; `approved_once` cases reflect the **last valid approval** applied from event history, with **no extensions, rejections, or revocations** in the sample. On real data, filter approval state to exclude revoked/rejected cases and track them in a separate **uncovered risk** metric. Null approval/due dates must not pass as “not overdue”: **audit missing dates and missing approval records** as data-quality exceptions rather than letting NULLs slip silently out of the numerator.

### 8.6. Illustrative SQL: Due-Date Cohort Compliance

~~~sql
WITH matured_due_cases AS (
    SELECT
        case_id,
        case_state,
        original_due_date,
        verified_closed_date
    FROM exception_case_snapshot
    WHERE report_date = DATE '2026-12-08'
      AND in_metric_scope = TRUE
      AND approved_once = TRUE
      AND original_due_date >= DATE '2026-12-01'
      AND original_due_date <  DATE '2026-12-08'
)
SELECT
    COUNT(*) AS due_cases,
    COUNT(*) FILTER (
        WHERE case_state = 'CLOSED'
          AND verified_closed_date <= original_due_date
    ) AS verified_on_time,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE case_state = 'CLOSED'
              AND verified_closed_date <= original_due_date
        ) / NULLIF(COUNT(*), 0), 1
    ) AS due_cohort_sla_pct
FROM matured_due_cases;
~~~

Expected output: **`due_cases = 9, verified_on_time = 3, due_cohort_sla_pct = 33.3`**.

Crucially, **never apply `WHERE case_state = 'CLOSED'` before forming the cohort**, as that strips unaddressed overdue cases from the denominator.

### 8.7. Illustrative SQL: On-Time Closure Rate Among Closed Cases Only

For comparing the distinct concept:

~~~sql
SELECT
    COUNT(*) AS closed_cases,
    COUNT(*) FILTER (
        WHERE verified_closed_date <= original_due_date
    ) AS closed_on_time,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE verified_closed_date <= original_due_date
        ) / NULLIF(COUNT(*), 0), 1
    ) AS closed_only_on_time_pct
FROM exception_case_snapshot
WHERE report_date = DATE '2026-12-08'
  AND in_metric_scope = TRUE
  AND approved_once = TRUE
  AND case_state = 'CLOSED'
  AND verified_closed_date IS NOT NULL;
~~~

Table result: **5 closed, 3 on-time, 60%**. This queries everything *closed as of snapshot*, **not automatically “closed strictly within Dec 01–07”** if larger datasets contain earlier closures; to restrict to the period, filter `verified_closed_date` to that window.

### 8.8. SQL Cannot Replace Business Validation

The queries above are intentionally simple to clarify formulas. Production systems additionally require:

- **As-of reconstruction:** cases closed then reopened must reflect their exact state at T; never rewrite old reports using current state.
- **Due revisions:** separate original/current due and approval events, with extension and pause rules.
- **One row/case:** verify uniqueness so a case with three scan refs is not counted three times.
- **Policy-specific scope:** exclude out-of-subject cases per approved rules, never convenience.
- **Data integrity:** missing dates, resolution predating detection, approverless approvals, reversed dates, duplicate event IDs, and unowned tickets.
- **Timezone and precision:** store true timestamps, convert to local per rules; last-valid-day logic must be consistent.
- **Historical restatement:** log post-publication edits with dataset/report version and reason.

For instance, if **`verified_closed_date` is NULL**, PostgreSQL excludes it from comparisons—right for an open case, yet dangerous if hiding a **closure lacking evidence**. Always run **data quality tests** prior to querying rather than letting SQL judge ticket validity.

### 8.9. Validating Data Before Publishing Dashboards

A logical assertion set (not runnable YAML):

~~~yaml
# ILLUSTRATIVE DATA TEST CONTRACT.
assertions:
  - "Exactly one latest snapshot row per (report_date, case_id)"
  - "Every approved exception has approval actor and validity dates"
  - "Every case in remediation SLA cohort has original_due"
  - "Closed requires verified_closed_date and evidence reference"
  - "Reopened does not erase previous closure history"
  - "Due/approval extension requires event, reviewer and reason"
  - "No risk case is hidden solely by SAST suppression/DAST coverage gap"
  - "Severity and asset scope match approved reporting policy"
on_contract_failure: "HOLD_METRICS_PUBLICATION"
~~~

This is a **data validation model**, not a native configuration of any scanner. If assertions fail, publish **`DATA_INCOMPLETE`** with reasons rather than printing “0% overdue” from missing rows.

## 9. Structuring Measurement Dashboards and Alerts

### 9.1. Three Layers on One Screen

A helpful dashboard separates:

**Layer 1 — Current State at T:**

- Open approved exceptions (denominator and absolute count).
- Expired-open exceptions count and %.
- Remediation-overdue open cases count and %.
- Cases with at least one deadline warning, broken down by CRITICAL/HIGH.
- Pending unapproved / `REVOKED` cases separately.

**Layer 2 — Period Compliance:**

- Due cohort size and on-time count.
- Original SLA compliance vs current approved plan compliance.
- Closed-only on-time (auxiliary only, cohort labeled).
- Extension counts, late days, reopened counts.

**Layer 3 — Data Quality and Scan Effectiveness:**

- Cases missing owner/due/approval/verified evidence.
- Semgrep/CodeQL/ZAP coverage on matching code/asset/revision.
- Blocked DAST auth/scope and SAST scanner health errors.
- Data sources, cutoff time, policy version, and confidence level.

### 9.2. Tabular Dashboard Example

| Metric (Example) | Value | Interpretation |
|---|---:|---|
| Open approved exceptions | 7 | Open exception denominator at T |
| Approval expired-open | 4/7 — **57.1%** | Needs action on acceptance validity |
| Remediation overdue-open | 4/7 — **57.1%** | Needs action on fix plan |
| Either expired or overdue | 5/7 — **71.4%** | Do not add the two types |
| Due-cohort original SLA | 3/9 — **33.3%** | All obligations due in period |
| Closed-only on-time | 3/5 — **60%** | Closed cases only |
| Pending approval cases | Absent in sample data | Must report `NOT_MEASURED`, never 0 |
| Data-quality status | Assumed valid in lab | Production must execute real assertions |

For data absent from examples, display **`NOT_MEASURED` / `N/A`**; never invent zeros to tidy the table.

### 9.3. Designing Charts That Do Not Mask Severity

Include at least:

1. **Trends in both count and rate** of expired/overdue across consistent snapshots.
2. **Stacked age buckets** for open overdue items: 1–7, 8–30, >30 days.
3. **Due-cohort SLA trends** per period (weekly/monthly), always displaying sample size.
4. **Breakdowns by severity and owner** with drilldown to case/evidence refs.
5. **Extension volume** by first/second/repeated renewal.
6. **Data-health panel** separated from performance metrics.

Never truncate Y-axes or color charts “good” without explicit policy thresholds. Whenever calculation logic changes, mark a **break in series**.

### 9.4. Pairing Actions with Every Metric

| Condition | Recipient | Appropriate Action |
|---|---|---|
| Exception expiring soon | Owner + risk approver | Verify fix status; prepare timely decision |
| Exception expired | Security governance + owner | Escalate; verify mitigations and deployment permission |
| Remediation due just passed | Engineering owner | Assess blockers, set fix plan, preserve original breach |
| Critical expired | Risk executive per policy | Evaluate immediate containment/release restriction |
| Repeated extensions | Risk review board | Review root cause; stop treating renewals as fixes |
| Missing due/approval evidence | Data steward + security | Repair data integrity; flag dashboard `DATA_INCOMPLETE` |
| Scanner failed or missing coverage | CI/DevSecOps owner | Do not auto-close finding; investigate job and rerun |

Thresholds and recipients are governance examples; in production, get risk-policy approval and avoid sending sensitive details over unencrypted/public channels.

### 9.5. Leading and Lagging Indicators

**Leading indicators** help prevent breaches:

- Share of cases with assigned owner and due date.
- Exceptions expiring in 7/14 days.
- Pending approval review age.
- Cases with fix PRs awaiting review/test.
- Exception renewals needing approval pre-expiry.

**Lagging indicators** measure outcomes:

- Expired-open rate, remediation overdue-open rate.
- Due-cohort SLA compliance.
- p90 days late and longest-open critical case.
- Cases reopened after claiming fix.

Leading indicators do not substitute for lagging ones, and vice versa. A team with 100% owner assignment can still hit 0% due-cohort compliance.

## 10. Linking Metrics to SAST, DAST, and CI/CD Workflows

### 10.1. From Tools to Canonical Findings and Remediation Obligations

A workflow chain can look like:

~~~mermaid
flowchart TD
    A[Semgrep / CodeQL SAST] --> C[Ingest findings + scanner health]
    B[OWASP ZAP DAST / integration tests] --> C
    C --> D[Dedup, triage, verify, canonical finding]
    D --> E[Risk level, owner, asset, original due]
    E --> F{Fix and verify before due?}
    F -->|Yes| G[Closed verified with evidence]
    F -->|No| H{Exception requested and approved?}
    H -->|No| I[Open risk without acceptance]
    H -->|Yes| J[Approved scope, expiry and mitigation]
    J --> K[Monitor expiry and remediation due]
    K --> L[Snapshot + SLA cohort + dashboard]
    G --> L
    I --> L
    L --> M[CI/release governance and escalation]
~~~

Every finding should link to its **source revision or deployed build**, scanner rule, evidence, and scope. Yet do not turn every raw scanner alert into an exception: first verify reliability and confirm an actual remediation obligation.

### 10.2. Scan Status Is Not Remediation Status

| Tool Observation | Valid Conclusion | Invalid Conclusion |
|---|---|---|
| Semgrep reports no issue on new scan | Issue not seen under current rules/scope | Old finding is fixed, if source was excluded |
| CodeQL finding dismissed | A triage disposition exists in CodeQL workflow | Exception has valid approval and expiry |
| ZAP 0 alerts | No alert detected across attempted requests | All private APIs were tested and secure |
| ZAP failed login | Authenticated coverage gap exists | Authorization vulnerabilities vanished |
| PR fix merged | Change entered a branch | Fix deployed to all assets and verified |
| Regression test PASS on matching build | Tested behavior passed | All risks outside test scope resolved |

If a scanner did not run or scanned the wrong scope, **exception cases must never auto-close** from empty results. Enforce independent **scan health** checks to safeguard metrics.

### 10.3. Tying Fix Dates to Real Evidence

Example:

~~~text
05/12 23:59: Remediation due
05/12 19:00: Developer merges fix PR
06/12 09:00: Staging deploy c150
06/12 10:00: Negative authz test PASS + reviewer verifies
07/12 14:00: Production deploy c150
~~~

The **resolved date used for SLA** depends on policy: it may require verification on staging, production, or every in-scope deployment. If policy mandates **production verified**, do not pick merge day Dec 05 to claim on-time compliance. Record the **actual verified closure event** matching published scope and rules.

### 10.4. CI Exceptions Are Not an “Ignore Forever” Button

Before CI permits a finding covered by an exception:

1. Exact match on **canonical finding and scope** (repo/component, environment, asset, sometimes branch/release).
2. **Approval** currently active, signed by the right authority for the risk tier.
3. **Mitigating controls or conditions** unviolated.
4. No **severity/exposure shift** invalidating the old approval.
5. **Remediation owner, due date, and evidence reference** exist.
6. No overly broad wildcards auto-accepting unrelated new findings.
7. Grace/expired/revoked states enforced per policy—never fail-open.

A new finding on a different endpoint sharing the same CWE must not slip through on an exception scoped narrowly to another endpoint.

### 10.5. Illustrative Policy Gate Model

~~~yaml
# ILLUSTRATIVE POLICY LOGIC, NOT A SCANNER CONFIG FILE.
required_evidence:
  - "scanner health and expected scope verified"
  - "canonical findings and ownership resolved"
  - "exception approvals with validity and conditions checked"
  - "remediation verified against correct artifact"
decisions:
  - when: "approval expired and risk still open"
    outcome: "HOLD_OR_ESCALATE_PER_POLICY"
  - when: "critical remediation overdue"
    outcome: "RISK_REVIEW_REQUIRED"
  - when: "report inputs missing due/approval/scan health"
    outcome: "DATA_INCOMPLETE"
  - when: "valid bounded exception with all conditions met"
    outcome: "EVALUATE_REMAINING_RELEASE_CONTROLS"
~~~

These keys and states illustrate business logic, **not executable schemas** for GitHub Actions, GitLab, SonarQube, or other tools. A valid exception does not automatically grant release approval: non-waivable controls may still fail.

### 10.6. Preventing Secret Leaks in Reports

Exception records should contain **finding ID, owner, severity, dates, code/build SHA, evidence type, and secured references**. Never place **`Authorization`, `Cookie`, tokens, PII-bearing payloads, or customer data screenshots** in public dashboards. Keep ZAP DAST raw traffic/sessions under strict access control; keep CodeQL/Semgrep excerpts under repository-scoped permissions.

### 10.7. Testing CI Gates

A solid evaluator needs **negative unit tests**:

~~~text
Case A:
  scanner exit 0, report no alerts, DAST auth FAILED
  -> DATA_INCOMPLETE / HOLD if required

Case B:
  accepted exception expires yesterday, risk still OPEN
  -> EXPIRED; cannot silently allow release

Case C:
  fix merged, no verified deployment/test
  -> NOT_VERIFIED_CLOSED

Case D:
  exception valid for staging, build targets production
  -> SCOPE_MISMATCH, not accepted

Case E:
  duplicate Semgrep and CodeQL refs for one finding
  -> one canonical case, both evidence references retained
~~~

Never test these gates by mutating production finding statuses. Use **test records and pipeline sandboxes** to verify evaluation logic and branch protection enforcement.

## 11. Governing Overdue Cases and Managing Extensions

### 11.1. Pre- and Post-Deadline Reminder Cadence

Illustrative reminder schedule:

~~~text
T - 14 days: notify owner, verify fix plan/approval scope.
T - 7 days: review blockers, evidence, remediation progress.
T - 3 days: escalate to lead/security if no viable plan exists.
T = deadline: verify closure or record authorized decision.
T + 1 day: emit expired/overdue event; never auto-edit due.
T + 7 days: deeper escalation by severity and policy.
T + 30 days: review systemic failure and deployment conditions.
~~~

The **14/7/3/1-day** intervals are examples only; policy may tighten them for CRITICAL issues and sensitive environments. Reminders must target the **right clock**: **approval expiry** reminders go to risk approvers, while **remediation due** reminders go to fix owners.

### 11.2. Valid Extension Criteria

An extension request should document:

1. Finding and approval case ID, plus asset/release scope needing extension.
2. Original due date, approval expiry, and current status.
3. Why it remains unfixed: blocker, viable plan, accountable person, and evidence.
4. Updated risk, exploitability, exposure, compensating controls, and any severity shifts.
5. Proposed **time-bounded** expiry—never indefinite.
6. Authorized approver, timestamp, and whether approved pre- or post-expiry.
7. Short-term measures if approval already lapsed, plus release conditions.
8. New reminder schedule and final verification commitment.

Never treat **“extension requested”** as **“extension approved”**. If approval expired yesterday and today's extension request remains pending, the case is still expired by definition.

### 11.3. High-Impact Risks Do Not Wait for Monthly Reports

For severe findings, **approval expired**, **mitigation failed**, **new exposure**, or **active exploitation** must trigger immediate review per policy rather than waiting until month-end ratios are computed.

An aggregate metric can trend nicely while one single critical case blocks deployment. Thus **dashboards inform governance**, while **risk decisions** evaluate individual cases and approval rules.

### 11.4. Concise, Auditable Triage Record

~~~yaml
# Decision record template, not a scanner requirement.
case_id: EX-05
canonical_finding: SEC-CRIT-05
asset: reports-api
environment: staging
as_of_local_date: "2026-12-08"
original_remediation_due: "2026-12-06"
approval_valid_through: "2026-12-01"
verified_closed: false
approval_expired_open: true
remediation_overdue_open: true
risk_level: CRITICAL
decision: ESCALATE_FOR_RISK_REVIEW
owner_team: team-reports
next_actions:
  - "Verify mitigations and deployment impact"
  - "Verify patch and negative authorization tests"
  - "Make risk acceptance/restriction decision per policy"
evidence_refs:
  - SEC-CRIT-05-review
~~~

This snippet does not authorize running in production; it is a **current-state summary** template for owners/risk reviewers. Fields missing from real systems must be supplied per agreed governance rather than guessed.

### 11.5. When to Re-Evaluate an Exception Before Expiry?

Time alone is not the only thing that invalidates an approval:

- Asset moves from private staging to internet-facing.
- Real personal data replaces synthetic fixtures.
- Role/tenant authorization changes in a release.
- New exploitability or public disclosure raises risk.
- A compensating control is disabled or breaks.
- A new scanner reveals the same root cause spans wider scope.
- Service owner or architecture changes invalidate original mitigations.

In these cases, trigger **risk re-evaluation** and revoke approval early if needed rather than waiting for expiry.

### 11.6. Distinguishing Fix Date from Verification Date

A developer may mark “fixed” upon PR merge, while security verifies after a build lands:

~~~text
05/12  Fix PR merged
06/12  Build c150 deployed
07/12  SAST and negative/positive API checks verified
08/12  Ticket moved to Closed
~~~

Set **`verified_closed_at`** to Dec 07 if policy defines verification as completion, or Dec 08 if policy requires formal closure sign-off. Never pick Dec 05 arbitrarily to beat an SLA and then swap rules when comparing teams.

### 11.7. Exceptions Are Not the Only Track for Lateness

An overdue confirmed finding that **never received an approved exception** sits outside the **expired approved-exception rate**, yet is still an **open remediation SLA breach**. Therefore, alongside this lesson's exception metrics, security dashboards must track **total overdue confirmed findings across all risk-acceptance states**.

Tracking only approved exceptions misses **unaccepted** overdue risks. Build a complete inventory view and place exception metrics in context.

## 12. Distortion Scenarios and How to Handle Them

### 12.1. Scenario A — Extended Today, Disappears from Expired Rate

~~~text
EX-A:
  Original due: 05/12
  Approval expired: 05/12
  On 06/12: open, both expired and overdue
  On 07/12: approved extension to 20/12
  On 08/12: still open
~~~

At the Dec 08 snapshot, current approval may be active, yet **original SLA was breached** on Dec 06. Right conclusion: **current acceptance valid, original deadline missed, risk unresolved, renewal count incremented**. Wrong conclusion: “remediated on time because expired rate dropped.”

### 12.2. Scenario B — Disabling a Rule Makes Findings Vanish from Dashboards

~~~text
Before:
  CodeQL/Semgrep indicates vulnerable data flow, finding SEC-20 open.
After:
  Rule disabled or source folder excluded.
  Scanner reports 0 matching alerts.
~~~

With zero remediation evidence, **SEC-20 and its linked exception obligations remain open**. Check rule profiles, source scope, scanner health, current deployment, and fix evidence. Treating “no alert = Closed” is a severe integrity bug.

### 12.3. Scenario C — ZAP Scans the Wrong Page (Login)

~~~text
ZAP reports 0 high alerts
Private API authenticated coverage = 0/20
Positive auth control = FAILED
Finding SEC-21 remains unresolved
~~~

This ZAP report cannot verify SEC-21 was fixed or close its exception. Report **`DAST_AUTH_BLOCKED`** and keep tracking due/expiry on the finding. Consider closure only after valid tests run on the right user/object/build.

### 12.4. Scenario D — Growing Denominator Makes Rates Look Better

~~~text
Week 1: 5 expired / 10 open = 50%
Week 2: 5 expired / 50 open = 10%
Fixed expired cases: 0
~~~

The 40-percentage-point drop came from new open cases inflating the denominator, **not better remediation effectiveness**. Also report absolute expired count, new inventory inflow, fixed throughput, and overdue age.

### 12.5. Scenario E — One Finding Across Three Tools

~~~text
Semgrep alert A
CodeQL alert B
ZAP/integration finding C
Same confirmed root cause: missing owner check in reports API
Exception approved for one specific build/environment
~~~

If all three document the same **canonical finding** and remediation obligation, count **one case** while keeping all three source references for triage. If ZAP additionally proves **another production release** outside the approval is affected, record that distinct risk/scope rather than merging away accountability.

### 12.6. Scenario F — Editing Deadlines Directly on Tickets

~~~text
Original due: 05/12
Report at 08/12: overdue
Owner edits due field to 31/12 without approved event
Next dashboard: overdue count decreases
~~~

This is a **data governance violation**. Reject silent edits. Restore/preserve `original_due`, demand an event + independent approval, and surface **unapproved rebaselines** separately. If discovered post-publication, emit a versioned restatement instead of quietly rewriting historical charts.

### 12.7. Scenario G — Ticket Closed On Time Without Deployment

~~~text
Due: 05/12
PR merged: 04/12
Ticket marked Done: 04/12
Verified production fix: 07/12
~~~

If policy demands production verification, this is an **SLA breach** despite the ticket hitting Done before due. If scope was staging-only and staging verified Dec 04, it met SLA within that scope. Outcomes depend on **published scope and policy**, not the Done label.

### 12.8. Scenario H — Ticket Closed Then Reopened

A case's history:

~~~text
Due: 05/12
Closed as verified: 04/12
Reopened: 07/12 because regression was found
As of 08/12: OPEN
~~~

A “current state” dashboard shows the case **OPEN and overdue** at T. Historical SLA reporting may require adjustment if the Dec 04 closure **was never actually valid**; policy must choose between **restated breach** or **separate regression incident**. Never simultaneously treat Dec 04 as a permanent success while keeping the reopened case out of the backlog.

### 12.9. Scenario I — Zero Exceptions in Scope

~~~text
Open approved exceptions: 0
Expired approved exceptions: 0
~~~

Correct: **Expired rate = N/A, count = 0**; never claim “100% SLA compliance.” To compute compliance, inspect the cohort of due obligations; if zero cases came due too, SLA compliance for that period is **N/A**, not an empty 100%.

### 12.10. Scenario J — Timezone Shifts Cause One-Day Offsets

An approval expires at **23:59:59 Vietnam time on Dec 05**. The system stores the corresponding UTC instant. Computing dates in UTC instead of the policy timezone reports expiry on a different day.

Fix: store **UTC instants as ground truth**, convert to the **published reporting timezone**, apply consistent cutoffs, and test boundaries **before, at, and after deadlines**. Never compare pre-formatted date strings across timezones.

## 13. Comprehensive Practice Lab

### 13.1. Lab Conditions

All data below is **synthetic**, requiring no access to corporate systems, repos, or live dashboards. Reporting timestamp is **00:00 on 2026-12-08 Asia/Ho_Chi_Minh**, and due/approval dates indicate the last valid day unless stated otherwise. **—** in verified closure means not yet verified closed.

### 13.2. Task A — Classifying Status Instead of Reading HTTP Codes

Classify these cases:

1. CodeQL flags a suspicious flow, not yet triaged.
2. Confirmed BOLA finding with owner and original remediation due date, no exception requested.
3. Finding with approved acceptance valid through Dec 05, still OPEN on Dec 08.
4. Exception extension requested, awaiting approver.
5. Semgrep alert marked false positive backed by code review and evidence.
6. ZAP scans private API with expired session and 0 alerts.
7. Fix deployed and regression tests PASS in matching scope/build, closed by reviewer.

For each case, determine **membership in O(T), X(T), D(T)** where data suffices and what next action is needed. Which case cannot be fully classified because due/scope is missing?

### 13.3. Task B — Computing Three Backlog Rates Yourself

Using the 12-case table in Section 6 without peeking at answers, list:

- Cases in O(T).
- Cases in X(T) due to expired acceptance.
- Cases in D(T) due to overdue remediation.
- Set **X(T) ∩ D(T)**.
- Set **X(T) ∪ D(T)**.

Compute **expired-open rate**, **remediation-overdue-open rate**, and **either-condition rate**, stating numerator and denominator for each.

### 13.4. Task C — SLA Compliance Under Two Cohort Definitions

On the same dataset:

1. Extract the cohort with original due in **2026-12-01 through 2026-12-07**.
2. Count cases verified closed on or before due.
3. Compute **due-cohort SLA compliance**.
4. Compute **closed-only on-time rate** across the 5 CLOSED cases.
5. Explain why you cannot replace the first metric with the second when reporting deadline compliance.

### 13.5. Task D — Extensions and Breach History

A case has:

~~~text
Approval valid through: 04/12
Original remediation due: 05/12
At 06/12: still open
On 07/12: extension approved through 20/12;
             current remediation plan due 15/12
At 08/12: still open, mitigation unchanged
~~~

State:

- At snapshots Dec 06 and Dec 08, is approval expired?
- Has original SLA been breached?
- Is current-plan overdue true at Dec 08?
- Which additional metrics must be tracked so teams cannot use extensions to hide lateness?
- Who holds approval authority and what must be logged?

### 13.6. Task E — Auditing Broken Source Data

Given record:

~~~yaml
case_id: EX-BAD
status: CLOSED
approval_valid_through: null
original_remediation_due: null
verified_closed_date: null
approved_by: null
source: "scanner shows no findings"
~~~

Identify at least **five data-quality violations**, the proper dashboard status, and why this case must not count as “resolved on time.” Write one automated validation assertion.

### 13.7. Task F — Deduplicating Alerts Across Tools

An application shows:

~~~text
Semgrep: 3 alerts
CodeQL: 2 alerts
ZAP: 4 alerts
Triage:
  5 alerts share root cause R1 (owner check missing)
  3 alerts share root cause R2 (unsafe deserialization)
  1 alert is an evidenced false positive
Approved exception:
  R1 only, in staging, through 10/12
  R2 has no approved exception
~~~

Questions: what are total **scanner alerts**, **confirmed canonical risks**, and **approved exception cases**? Can R1's approval cover R2 or production?

### 13.8. Task G — Spotting Artificially Polished Rates

~~~text
Week 1: open 10, expired 5, verified fixes 0
Week 2: open 40, expired 5, verified fixes 0
~~~

Calculate both rates and explain the change. Propose at least **four complementary metrics** to report genuine progress rather than denominator shifts.

### 13.9. Task H — Time Handling and Business Days

A HIGH finding is confirmed at **16:00 Friday**; hypothetical policy grants **5 business days**, excluding weekends and company holidays. The team instead adds 5 calendar days to the start date to set SLA.

Explain the methodological error, what calendar/timestamp rules must be known upfront, and why calendar-day exercises must not be copied directly into enterprise SLA policy.

### 13.10. Task I — Designing a Release Gate

A CI run outputs:

~~~text
Build SHA: c160
Semgrep results: no findings
Expected source files indexed: unknown
CodeQL: disabled by PR configuration change
ZAP: 0 alerts; authenticated routes tested 0/16
Security exception EX-09: expired yesterday, case open
CI process status: 0
~~~

Propose three outcome groups: **scan-health**, **exception approval status**, and **release decision**. Why can **process exit 0** and **0 alerts** never grant PASS automatically?

### 13.11. Task J — Writing SQL Logic Without Cohort Bias

Using logical table **`exception_case_snapshot`** from Section 8:

- Write the filter selecting **open, approved, in-scope** cases at snapshot.
- Write the expired condition using last-valid-day semantics.
- Write the Dec 01–07 due-cohort filter.
- Explain why you **must not** filter only `CLOSED` cases in the cohort when calculating SLA.
- How should **`COUNT = 0`**, NULL dates, and duplicate rows be handled?

No live database required; use pseudo-SQL or illustrative SQL.

### 13.12. Task K — Severity Stratification

A dashboard shows:

| Severity | Open | Expired |
|---|---:|---:|
| CRITICAL | 3 | 2 |
| HIGH | 7 | 3 |
| MEDIUM | 30 | 4 |
| LOW | 60 | 1 |

Calculate **overall expired rate**, **CRITICAL expired rate**, and **HIGH expired rate**. Why can the overall figure lull viewers into underestimating risk? Suggest one appropriate risk-owner action.

### 13.13. Task L — Building an Action-Oriented Dashboard

Design a minimal dashboard for **Effectiveness Metrics** featuring:

- Both overdue rates and due-cohort SLA.
- Numerators/denominators, cutoff/timezone.
- Severity/team/asset filters with drill-down.
- Signals for extensions, missing data, and scanner health.
- Prioritized list of cases needing action within 24 hours.
- Zero exposed secrets or PII in finding evidence.

Propose how to store **metric definitions and report versions** so readers can compare periods without silent formula changes.

### 13.14. Task M — Surfacing “One Long-Overdue Critical Case”

A team has 99 active LOW exceptions and one CRITICAL exception expired for 45 days, still unfixed. Calculate overall expired rate, CRITICAL rate with one CRITICAL case, and explain why **1% overall** cannot be interpreted as “safe.”

### 13.15. Task N — Closed Then Reopened

A finding due Dec 05 was marked CLOSED Dec 04 after under-covered testing, yet on Dec 07 testing on the exact build found the bug persisted and reopened the ticket.

At the Dec 08 report:

- Should the case sit in the open backlog?
- Can the on-time closure stand permanently?
- What event data is needed to decide between restatement vs a separate regression case?
- What must be verified in Semgrep/CodeQL/ZAP before concluding the fix failed?

## 14. Reference Answers

### 14.1. Answer A — Accurate Status Classification

1. **Untriaged CodeQL:** unverified alert; must not enter approved exception cohort; needs triage, dedup, and owner/risk assignment.
2. **Confirmed BOLA without exception:** remediation obligation exists yet sits outside O(T). If overdue, it must surface in **all confirmed overdue findings** rather than staying hidden.
3. **Approved through Dec 05, OPEN Dec 08:** belongs to **O(T) and X(T)**. Membership in D(T) depends on **`remediation_due`**, which is missing here.
4. **Pending extension:** if the case held a prior approval, expiry follows the last valid approval; a pending request never removes it from X(T). If this is an unapproved initial request, track under **pending**, outside O(T).
5. **Evidenced false positive:** close/exclude under triage policy without creating fake risk acceptance. Can reopen if later disproven.
6. **ZAP expired session:** **`BLOCKED_AUTH`/`SCAN_HEALTH_FAILED`**; never infer 0 alerts means fixed, and never alter exception state.
7. **Fix deployed and verified in scope:** may mark `CLOSED_VERIFIED`; leaves open O(T) at T while remaining in history for SLA cohort tracking.

### 14.2. Answer B — Sets and Backlog Rates

~~~text
O = {01,02,03,04,05,06,11}      -> 7
X = {01,03,05,11}               -> 4
D = {01,04,05,11}               -> 4
X intersection D = {01,05,11}   -> 3
X union D = {01,03,04,05,11}    -> 5
~~~

Thus: **expired-open = 4/7 = 57.1%**, **remediation-overdue-open = 4/7 = 57.1%**, **either = 5/7 = 71.4%**. Never add the two 57.1% rates because three cases appear in both sets.

### 14.3. Answer C — Two Ways to Compute SLA

~~~text
Due 01-07/12:
  01,04,05,07,08,09,10,11,12 = 9

Verified closed on/before own due:
  07,09,10 = 3

Closed at snapshot:
  07,08,09,10,12 = 5
~~~

**Due-cohort SLA = 3/9 = 33.3%**. **Closed-only on-time = 3/5 = 60%**. Closed-only drops 4 overdue still-open obligations, erasing the breach signal; use it only as a clearly labeled auxiliary metric.

### 14.4. Answer D — Extensions and Two Clocks

- Snapshot **Dec 06**: approval expired Dec 04, case OPEN; original remediation passed Dec 05 → **both X and D**.
- Snapshot **Dec 08**: if the Dec 07 approval is valid and covers scope, **no longer expired under current approval**, yet **original SLA breach remains**.
- Current plan due Dec 15 has not passed at Dec 08, so **`current-plan overdue = false`**.
- Keep **`original_due_at`, `first_breach_at`, `extension_count`, `current_due_at`, approval history, and verified fix state**.
- Extensions require the right risk approver, decision timestamp, reason, and updated mitigating controls; owners cannot self-edit deadlines without audit.

### 14.5. Answer E — Broken Data Record

At least five flaws:

1. CLOSED while missing **`verified_closed_date`**.
2. Missing **evidence reference** proving remediation.
3. Missing **original remediation due**, making SLA uncomputable.
4. Missing **approval valid-until**, making expiry uncomputable.
5. Missing **approver** to confirm valid risk acceptance.
6. **“Scanner shows no findings”** omits scan health, scope, and matching artifact.
7. Missing owner/team, asset/env, or status history if schema requires.

Conclusion: **`DATA_INCOMPLETE` / `NEEDS_REVIEW`**; never count this case as closed on time. Example assertion:

~~~text
IF case_state = CLOSED THEN
  verified_closed_at IS NOT NULL
  AND verification_evidence_ref IS NOT NULL
ELSE the row fails data-quality contract.
~~~

### 14.6. Answer F — Dedup and Approval Scope

- **Scanner alerts** = 3 + 2 + 4 = **9**.
- **Confirmed canonical risks** = **2** (R1 and R2); one alert is a false positive.
- **Approved exception cases** = **1** (R1 only, on staging within its defined scope).

Never apply R1's approval to R2 or production. If production shares the root cause, it requires its own risk/scope decision rather than inheriting staging's approval.

### 14.7. Answer G — Rates Polished by Denominator

Week 1: **5/10 = 50%**. Week 2: **5/40 = 12.5%**. Absolute expired count remained **5**, and verified fixes equaled **0**. The rate fell solely because new open cases grew.

Publish alongside: **expired absolute count**, **open case inflow/outflow**, **verified remediation throughput**, **aging buckets**, **repeated extensions**, and **severity breakdown**. A single percentage trend line does not prove remediation improved.

### 14.8. Answer H — Business-Day SLA

You cannot substitute **confirm date + 5 calendar days** for **5 business days**. You need:

- Exact **`triage confirmation`** timestamp per policy, and whether counting starts immediately or next business day.
- Applicable **timezone and working hours**.
- Weekend, public holiday, and regional/on-call calendars.
- Cutoff hours: whether before vs after 16:00 behaves differently.
- Pause, exception, and severity-reclassification rules if applicable.

Without an approved holiday calendar, present only a **hypothetical calculation** rather than asserting a real due date. Main lesson exercises use calendar days to teach denominators and cutoffs, not enterprise SLA calendars.

### 14.9. Answer I — False Green CI

**Scan-health:** **`DATA_INCOMPLETE`/`SCAN_FAILED_REQUIRED_COVERAGE`** because Semgrep's indexed scope is unknown, CodeQL was disabled, and ZAP reached 0/16 authenticated routes. **Exception status:** EX-09 is **`EXPIRED_OPEN`**, having expired yesterday with no valid renewal. **Release decision:** **`HOLD`/`ESCALATE` per policy**; restore scans and verify approval and risk before reconsidering release.

Never let **process exit 0** or **0 alerts** clear a quality gate lacking scan-scope or session evidence. Separate pipeline process success from **security verification success**.

### 14.10. Answer J — SQL and Cohorts

Pseudo-SQL:

~~~sql
-- Select open, approved, in-scope cases, excluding revoked/rejected:
WHERE report_date = DATE '2026-12-08'
  AND in_metric_scope = TRUE
  AND approved_once = TRUE
  AND approval_state IN ('ACTIVE','EXPIRED')
  AND case_state = 'OPEN'

-- Expired as of reporting date:
AND approval_valid_through < DATE '2026-12-08'

-- For due cohort, query separately without filtering OPEN:
WHERE report_date = DATE '2026-12-08'
  AND original_due_date >= DATE '2026-12-01'
  AND original_due_date < DATE '2026-12-08'
~~~

`ACTIVE`/`EXPIRED` are hypothetical governance snapshot values, not native tool enums. For the due cohort, include all confirmed in-scope cases with policy deadlines—both **OPEN and CLOSED**—and count only **`verified_closed_date <= due`** in the numerator. On `COUNT = 0`, return **`N/A`**; NULL critical fields trigger **`DATA_INCOMPLETE`**; duplicate row/case/snapshot entries must fail uniqueness tests before publishing metrics.

### 14.11. Answer K — Severity Breakdown

Total open = **3 + 7 + 30 + 60 = 100**; total expired = **2 + 3 + 4 + 1 = 10**; overall rate = **10/100 = 10%**.

- CRITICAL: **2/3 ≈ 66.7%**.
- HIGH: **3/7 ≈ 42.9%**.
- MEDIUM: 4/30 ≈ 13.3%.
- LOW: 1/60 ≈ 1.7%.

The overall 10% masks that **two-thirds of criticals** lost approval. Risk owners must inspect those two critical cases, mitigating controls, and potential containment/release blocks rather than relaxing over a low total rate.

### 14.12. Answer L — Minimal Dashboard

A sound layout:

~~~text
Header:
  Reporting as-of: 2026-12-08T00:00:00+07:00
  Scope: DEVSECOPS_SAST_DAST findings with approved exceptions
  Metric definitions: original-due, expired-open, due-cohort
  Policy/report versions: v1

KPI cards (every card always shows count / denominator / rate):
  Open approved exceptions
  Expired open approvals
  Remediation overdue open
  Due cohort original SLA compliance
  Pending/unapproved risk cases

Details:
  Severity, team, asset, time bucket
  Top critical or oldest overdue cases
  Renewals + original-breach warnings
  Scan-health and data-quality failures
  Evidence references with access controls
~~~

Store **`metric_definition_version`**, **`report_as_of`**, **`data_extract_version`**, **`policy_version`**, and **SQL/query/transformation revision** in metadata. When changing numerators/denominators, release a new definition version, annotate the break on charts, and avoid comparing series across differing definitions as if improvement.

### 14.13. Answer M — Single Critical Exception

Total open = **100**, expired = **1**, overall expired-open = **1/100 = 1%**. Within CRITICAL there is one case, expired = **1/1 = 100%**.

Evaluate risk by **real impact, exposure, 45-day age, mitigations, and deployment permission**, never by a tiny overall percentage. Escalate the critical case to its owner/risk owner per policy.

### 14.14. Answer N — Reopen After Faulty Verification

At the Dec 08 snapshot, the finding is **OPEN** and past its Dec 05 due date. Do not leave the Dec 04 closure as final success if review proves verification was **insufficient or mis-scoped**.

Audits require **original due, close event, initial evidence, reviewer, deployment SHA, scanner coverage, reopen event/reason, new evidence, and policy version**. Policy decides between **restating the old SLA** vs logging a linked new regression issue; never delete the closure event from history.

Before concluding, verify the actual source/build, Semgrep/CodeQL rules and scope, ZAP authentication as the right user, endpoint/fixture, responses, and negative/positive controls. An “alert reappearing” can reflect a ruleset or coverage change rather than a fix regression.

### 14.15. Practice Completion Criteria

Learners succeed when they can:

- Write both **expired-open** and **due-cohort SLA** formulas with denominators and cutoffs.
- Reproduce 4/7, 5/7, and 3/9 across the sample sets.
- Distinguish **expired approval**, **overdue remediation**, and **pending approval**.
- Avoid using closed-only on-time rates to hide open work.
- Preserve original due, extension events, and first breaches in audits.
- Separate scanner alerts from canonical findings and approved exception cases.
- Avoid outputting 0% on zero denominators or missing data.
- Enforce policies across scope, approval, deadline, role, and SLA calendar.
- Separate **scan health / data health / security findings / release decision**.
- Recommend right actions for expired critical cases despite low overall ratios.

## 15. Implementation Checklist for Exceptions and SLA Metrics

### 15.1. Exception Policy, Authority, and Scope

- [ ] Approved exception defined across **finding, asset, environment, release, and risk**.
- [ ] **Risk owner, remediation owner, and approver** clearly assigned with independent separation of duties.
- [ ] Exceptions without expiry or approver treated as **invalid**, never silently passing gates.
- [ ] **False positive, duplicate, pending request, accepted risk, expired, revoked, and remediated** separated.
- [ ] Temporary mitigating controls exist and get re-checked when risk/exposure changes.
- [ ] Pending approvals and revoked exceptions tracked separately rather than hidden outside expired-open cohorts.
- [ ] Escalation paths defined for risks ineligible for exceptions.
- [ ] Staging exceptions never expanded to production via unapproved wildcards.

### 15.2. Timestamps and Lifecycle

- [ ] **`first_detected`, `confirmed_at`, `approved_at`, `approval_valid_until`, `original_due`, `current_due`, `verified_closed_at`** persisted per policy.
- [ ] Reports state unambiguous **as-of timestamp, timezone, and cutoff**.
- [ ] Last-valid-day semantics and exact boundary handling defined.
- [ ] If using business days, separate calendars, holidays, and pause policies exist.
- [ ] **`original_due` never overwritten** on extensions.
- [ ] Extensions carry approver, event, reason, old/new dates, and bounded terms.
- [ ] Unapproved extension requests never count as fresh approvals.
- [ ] Closing cases requires verification evidence by asset/release/role, not just Done labels.
- [ ] Reopens, revocations, risk re-evaluations, and closures preserved in history.
- [ ] Closure dates never altered to pass SLAs.

### 15.3. Metric Definitions and Cohorts

- [ ] **Expired-open rate** defines O(T), X(T), excluding revoked/rejected per policy.
- [ ] **Remediation-overdue-open rate** defines O(T), D(T) separately.
- [ ] “At least one condition” metrics use **set union**, never adding overlapping numerators.
- [ ] **Due-cohort SLA** includes still-OPEN due cases, not only CLOSED.
- [ ] Evaluates only deadlines matured within the reporting period.
- [ ] **Closed-only on-time rate** named distinctly with disclosed bias.
- [ ] Cases differing in scope, asset, or status handled consistently.
- [ ] Numerator, denominator, percentage, and absolute count always displayed together.
- [ ] Zero denominators display **N/A**, never auto-0% or 100%.
- [ ] Missing data triggers **`DATA_INCOMPLETE`** per policy instead of PASS.
- [ ] Original SLA, current approved plan, and extension rates separated.

### 15.4. Anti-Double-Counting and Integrity Protection

- [ ] **Canonical finding ID**, case ID, and mappings to Semgrep/CodeQL/ZAP alerts exist.
- [ ] One case never triples because three scanners supplied evidence.
- [ ] Snapshots hold strictly one row/case/time backed by uniqueness tests.
- [ ] Audit events track owner, severity, deadline, approval, and scope edits.
- [ ] Rules exist for late-arriving events, restatements, and dataset versioning.
- [ ] Severity edits require evidence and published SLA-recalculation rules.
- [ ] Dashboards never hide cases via ungoverned rule suppressions/exclusions.
- [ ] Independent data-quality checks and data-fix owners exist.

### 15.5. SAST/DAST and CI/CD Integration

- [ ] Semgrep/CodeQL scan the right source/commit without missing critical files/rules.
- [ ] ZAP tests the right deployed build, accounts, sessions, seeds, and authenticated coverage.
- [ ] Findings never auto-close solely from 0 alerts or exit status 0.
- [ ] Tool dismissals/suppressions never auto-convert into approved exceptions.
- [ ] Risk acceptances passing CI gates validate **scope, expiry, approver, and conditions**.
- [ ] Expired/open cases or missing evidence trigger authorized HOLD/escalation.
- [ ] CI unit tests cover **expired exceptions, scope mismatches, missing scanner coverage, missing verified closures, and duplicate alerts**.
- [ ] DAST raw HTTP traffic and SAST excerpts protected; cookies/tokens/PII omitted from public reports.
- [ ] Metric reports carry revision, artifact, method version, and policy version.

### 15.6. Operational Actions

- [ ] Lists highlight cases expiring/due in 7/14 days, not just month-end reviews.
- [ ] CRITICAL/HIGH prioritized by impact and owner, not masked by total ratios.
- [ ] Clear thresholds exist for reminders, escalations, and extension approvals.
- [ ] Dashboards display age buckets, last approved extension, and original breach.
- [ ] Every case drives concrete actions and owners rather than cosmetic charts.
- [ ] Metric definition changes versioned with **break-in-series** annotations.
- [ ] Reports always surface **unknowns** (unmeasured, data incomplete, scope blocked).

## 16. Quick Decision Table

| Situation | Proper Classification | Action |
|---|---|---|
| Approval expired, case unfixed | **Expired-open** | Escalate risk acceptance, review mitigations |
| Approval active, fix overdue | **Remediation overdue** | Escalate owner, preserve original breach |
| Extension approved post-miss | **Current plan valid; original SLA missed** | Keep both clocks and extension count |
| Awaiting exception approval | **Pending unapproved risk** | Never grant implicit acceptance |
| Open yet due in future | **Not yet overdue** | Monitor via leading indicators |
| Scanner empty due to lost auth | **`SCAN_HEALTH_FAILED`** | Do not close finding; restore scoped scan |
| Fix PR merged yet unverified | **`NOT_VERIFIED_CLOSED`** | Require evidence on matching artifact |
| Three alerts sharing root cause | **One canonical risk if triage confirms** | Keep refs, prevent double counting |
| Closed past deadline | **Late closure** | Stays in due cohort; excluded from on-time |
| Metric denominator equals 0 | **N/A** | Show count=0; never assign winning % |
| Expired Critical inside low overall rate | **High-priority risk** | Review/escalate specific case |
| Missing original due or approver | **`DATA_INCOMPLETE`** | Fix data contract prior to publishing |

## Summary

**Measuring overdue exception rate and remediation deadline compliance** requires cleanly separating two clocks: **validity of the risk-acceptance decision** and **deadline to fix and verify the security issue**. An approval can expire before remediation comes due; remediation can run late even while approval stays valid. To avoid double counting, define **`O(T)`, `X(T)`, `D(T)`** separately and use set union when reporting “at least one overdue condition.”

For **SLA compliance**, prioritize **due-date cohorts** that include overdue cases still open rather than inspecting only closed tickets. In the synthetic example, **expired-open = 4/7 = 57.1%**, **either-condition = 5/7 = 71.4%**, **due-cohort SLA = 3/9 = 33.3%**, while **closed-only on-time = 3/5 = 60%**. Numbers differ because questions and denominators differ—not because one formula is “prettier.”

In **DEVSECOPS_SAST_DAST**, signals from **Semgrep, CodeQL, and OWASP ZAP** must be triaged into **canonical findings** tied to the right owner, asset, revision, and scope. Dismissed alerts, excluded rules, unauthenticated ZAP runs, or newly merged PRs **do not prove remediation**. Tracking original due dates, approval validity, governed extensions, verified closures, and immutable event logs prevents erasing lateness via deadline edits or deleted alerts.

Trustworthy metrics must travel with **numerators/denominators, snapshot/timezone, severity breakdowns, data-health, scan-health, and escalation actions**. The end goal is to **surface lingering risks, prevent indefinite risk acceptance, and improve on-time remediation**—never maximizing green widgets on a dashboard.
