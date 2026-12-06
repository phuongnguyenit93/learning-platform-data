# Building Severity Criteria Based on User Scope and Consequences

A system may emit thousands of alerts in a day, yet alert volume does not directly reflect how severe an incident is to users. Conversely, a single discrepancy in a ledger flow or a small partition unable to log in can create major consequences even when the system-wide error rate looks low. Therefore, to classify incidents reliably, DevOps/SRE teams must design criteria around **who is affected, what they cannot do, how severe the harm is, how long it lasts, and whether it can be recovered**.

In the **DEVOPS_INCIDENT_MANAGEMENT** module, this content belongs to the **Severity and Prioritization** chapter. The classification criteria serve as input for the on-call team to detect and declare incidents, mobilize an Incident Commander (IC), investigate and mitigate impact, communicate accurately, verify recovery, and learn in blameless postmortems. This lesson focuses on **how to build, test, and operate severity criteria**; action priority, response deadlines, and notification authority are governed by related policies.

> **Design Principle:** Impact scope tells *how many and which group of users* are affected. Consequence tells *what users are blocked from doing or what harm they suffer*. Severity is the impact classification determined from those dimensions—accompanied by evidence and confidence—not merely an alert label.

The `SEV1–SEV4` scales and figures appearing in this lesson are **examples for rule design**, not industry-standard thresholds or default enterprise mandates. Operations teams must adapt them to their own user journeys, service level objectives (SLOs), transaction volumes, customer commitments, and data policies.

## 1. From Business Objectives to Technical Criteria

### 1.1. What Must a Good Criteria Set Answer?

A classification table should be clear enough that two independent on-call responders reach similar decisions when looking at the same set of evidence. The criteria must support these questions:

1. **Who is affected?** All users, one geographic region, a tenant group, a mobile channel, a service tier, or a dependent partner?
2. **Which journey is disrupted?** Login, search, order creation, payment, data reads, administrative actions, or secondary utilities?
3. **What is the consequence?** Inability to complete a task, slow task execution, wrong results, duplicate transactions, lost or exposed data, or financial loss?
4. **How large is the impact and how long does it last?** Rates, absolute counts, trends, concentration, and duration across observation windows.
5. **Is there a sufficiently safe workaround?** Can users actually use the workaround, and does it introduce new data or business risks?
6. **Who has authority to classify, review, and grant exceptions?** IC, on-call, service owner, security lead, or business owner?

The key is building **verifiable rules**, such as "over 20% of eligible payment sessions fail to complete within a 10-minute window", rather than vague statements like "many customers are complaining". However, measurement must still be paired with consequence assessment: never use a single percentage to decide every type of incident.

### 1.2. Distinguishing Severity from Other Labels

| Concept | Question Answered | Use in Incident Management |
|---|---|---|
| **Severity (SEV)** | How serious is the current or past impact on users/data? | Activating response level, IC role, communications, and post-incident statistics |
| **Priority (P)** | Which action must be taken first to prevent harm from growing? | Coordinating rollback, failover, write blocking, evidence collection, and recovery |
| **Confidence** | How reliable is the classification evidence? | Tagging `confirmed`, `estimated`, or `unknown`, and assigning a verifier |
| **Incident state** | Is the incident in investigating, mitigating, monitoring, or resolved? | Coordinating update cadence and incident closure conditions |
| **SLA/SLO** | What quality/time commitments or targets has the organization set? | Providing context and relevant thresholds; does not automatically replace impact assessment |

For example, a canary bug affecting only 0.4% of current sessions may carry a **provisional SEV3**, while halting a planned traffic ramp in 3 minutes carries **priority P0** to prevent the error scope from exploding. Do not change severity to SEV1 just to signal urgency if current impact does not match; instead, explicitly record the projected risk and priority.

## 2. Defining Impact Scope from the User's Perspective

### 2.1. Choosing the Right Unit and Denominator

Figures like "200 errors", "20,000 5xx requests", or "3 unhealthy pods" only describe technical signals. To quantify user impact, relevant units must be defined:

| Measurement Unit | When Useful | Pitfall to Avoid |
|---|---|---|
| **Unique affected users** | Measuring how many people experience failures, delays, or wrong data | One user may retry many times; do not count each request as a user |
| **Eligible sessions / attempts** | Measuring impact on real journeys such as checkout or login | Do not use total API traffic as the denominator for a feature used by a subset |
| **Business transactions** | Payment, order placement, invoicing, reconciliation | One transaction may generate many requests; 5xx count does not equal lost orders |
| **Tenant / partner / region** | Distinguishing concentrated impact on a specific group | 1 tenant does not necessarily equal 1 user or 1% of revenue |
| **Affected duration** | Assessing prolonged, intermittent, or spreading incidents | Daily averages can hide a 10-minute total outage |
| **Volume of corrupt/lost data** | Assessing integrity, recoverability, and notification obligations | Do not use a small user count to auto-downgrade permanent data loss |

A **good denominator** is the set of users or operations *eligible to use the broken journey* within the measurement window. For checkout, failure rate should be calculated over eligible checkout sessions/transactions, not total homepage visitors for the day.

Example within a 10-minute window:

- There are **12,000 eligible payment attempts** and **1,800 incomplete attempts due to service errors**.
- Transaction-level failure rate is `1,800 / 12,000 × 100% = 15%`.
- After deduplicating retries, **1,150 unique users** are found affected; do not record "1,800 users experienced errors".
- If the normal baseline error rate for the journey is 1%, record the increase above baseline rather than assuming every failure was caused by the incident.

Reference formulas:

```text
Journey impact rate (%) =
  100 × affected eligible sessions/attempts
      / total eligible sessions/attempts in measurement window

Increase above baseline (percentage points) =
  observed error rate - corresponding background error rate

Affected user-minutes (estimate) =
  sum of time each user was unable to complete the journey
```

**Note:** "User-minutes" does not mean "every online user experienced errors the entire time". When session and error-timestamp data is missing, state the estimation method clearly; do not fabricate seemingly precise numbers from insufficient telemetry.

### 2.2. Slicing to Avoid Masking a Completely Disrupted Group

Observe both the aggregate and slices relevant to architecture, contracts, or experience:

- **Region / availability zone / country:** A region failing 100% may represent only 2% of global traffic.
- **Device, browser, app version:** For example, iOS login fails while Android remains healthy.
- **Tenant / service tier / partner group:** A critical tenant may be completely down while the overall system looks normal.
- **Business journey:** API health and homepage are stable while order placement cannot complete.
- **Groups with special obligations:** Users with specific data, accessibility, safety, or contractual commitment requirements.

When a slice suffers heavy impact, record **both global scope and within-slice scope**:

> "1.8% of global sessions failed; in APAC-2 alone, 96% of payment sessions failed, affecting an estimated 620 users over 10 minutes."

Reporting only "1.8%" hides a near-total outage in APAC-2. Conversely, reporting only "96%" without specifying the slice misleads recipients into thinking all customers lost service.

### 2.3. Accounting for Duration and Trend

A 90-second blip, a recurring 2-minute failure every hour, and a continuous 40-minute outage have different consequences. Policy should define:

- **Measurement window:** e.g., 5 or 10 minutes for near-real-time metrics, while also recording actual start time and recovery time.
- **Sustained condition:** e.g., continuous threshold breach or breaches across multiple windows; avoid rules that let 1 minute of data loss slip through.
- **Trend:** Is the affected percentage rising or falling, and will regional traffic shifting overload the remaining capacity?
- **Cumulative impact:** Backlog, unprocessed transactions, duplicate transactions, and inconsistent data persisting after the system stops emitting new errors.

To avoid confusion, store *observed impact* separately from *projected risk*. A new canary failing at 1% is not automatically a 100% outage; however, the risk of an imminent automated traffic ramp should trigger preventive action and a tight re-evaluation schedule.

## 3. Identifying Actual Consequences for Users

Not every error carries the same consequence. Teams designing criteria should categorize by **degree of journey harm** before setting percentage thresholds.

| Consequence Category | User Experience Evidence | Questions to Decide Severity |
|---|---|---|
| **Unavailability** | Cannot log in, cannot place orders, business API rejects requests | Is the journey essential? How many users lack an alternative path? |
| **Performance degradation** | Page loads too slowly, timeouts, users abandon or must retry | Does the slowdown make the task practically impossible, or is it merely mild sluggishness? |
| **Incorrect business outcome** | Wrong price/tax, wrong inventory count, duplicate charge, wrong reconciliation | What are the financial, trust, and reversibility consequences? |
| **Data loss / overwrite** | Records lost, unintended changes, unrecoverable data | Do good copies exist? Is there risk of ongoing corrupt writes? |
| **Information exposure / safety** | Cross-tenant access, sensitive data exposure, safety controls disabled | Must a specialized security or safety response workflow be triggered? |
| **Secondary feature disruption** | Display glitch with no data impact, slow recommendations, non-core utilities | Is there a workaround and what is the cost of using it? |

### 3.1. Ranking Journey Criticality

Before an incident occurs, service owners and business owners should build a **user journey map**: which steps are core, which points generate revenue or affect commitments, where dependencies sit, and what recovery criteria apply.

Example for an e-commerce platform:

| Journey | Role for Users | Impact Verification Metrics |
|---|---|---|
| Login | Prerequisite to enter account and access orders | Login success rate, sessions blocked at authentication |
| Checkout | Converts orders and captures funds | Payment success rate, failed orders, duplicate charges |
| View order status | Track shipments and post-sale support | Query success rate, status freshness lag, wrong info |
| View product recommendations | Aids discovery; purchasing can proceed without it | Recommendation error rate, browsing and checkout intact |

At the same 10% request error rate, checkout likely warrants higher severity than product recommendations. Yet do not assume every login bug outranks every recommendation bug: if a recommendation bug crashes the app and blocks all purchases, actual impact must be judged by **the final affected journey**.

### 3.2. Workarounds and Reversibility

A workaround **reduces consequences only when users can actually use it**. For instance, switching to a backup payment gateway helps only if transactions preserve state, avoid double charging, and customers can select that channel. An untested instruction to "do it manually" is not evidence to lower severity.

For data, distinguish:

- **Verified recoverable:** Point-in-time snapshot, reliable copy, and a tested recovery plan.
- **Potentially recoverable, unverified:** Completeness, consistency, or required restore time unknown.
- **Unrecoverable or ongoing data destruction:** Consequences may be high regardless of user percentage.

Data exposure and safety risks likewise cannot be scored solely by failed request counts. They require dedicated triggers and escalation workflows involving security, legal, or safety leads.

## 4. Designing a Severity Scale with Clear Criteria

### 4.1. Start with Impact Definitions, Then Add Numbers

The team should agree on level definitions by asking: "What condition causes users or data to actually suffer harm at this level?" Example:

| Illustrative Level | Typical Impact | Typically Associated Operational Decision |
|---|---|---|
| **SEV1 — Critical** | Widespread halt of core journey; or exceptionally severe data/safety harm even if few users are affected | IC urgent coordination, mobilize relevant roles, communicate per organizational thresholds |
| **SEV2 — Severe** | Significant disruption of a vital function, a key region/customer group, or recoverable data discrepancies with major consequences | Incident Command, cross-team coordination, and verification of mitigation measures |
| **SEV3 — Moderate** | Narrow impact or limited degradation with a safe, verified workaround | On-call handles via appropriate incident channel, monitors spread risk |
| **SEV4 — Low** | Minor degradation or secondary bug with no material impact on production journeys/data | Log, monitor, and fix through standard workflow |

This scale is an **impact description**, not a commitment that "SEV2 is resolved in X minutes". Deadlines for declaration, paging the IC, updating stakeholders, and recovery must be established separately in the incident procedure.

### 4.2. Using a Scope × Consequence Matrix to Create Anchor Cases

The matrix below illustrates how to start building policy for a service with sufficient traffic. Before live use, you must define the denominator and observation window, validate against historical data, and add exceptions for contracts, regions, tenants, or data.

**Illustrative scope:** very narrow = under 0.5%; narrow = 0.5% to under 5%; significant = 5% to under 25%; broad = 25% or more of **the eligible population for the journey** over a reliable window.

| Consequence for Users | Very Narrow | Narrow | Significant | Broad |
|---|---|---|---|---|
| **Minor:** slight inconvenience, does not block task | SEV4 | SEV4 | SEV3 | SEV3 |
| **Moderate:** noticeable slowdown or safe workaround exists | SEV4 | SEV3 | SEV2 | SEV2 |
| **High:** critical journey cannot complete, no workaround | SEV3* | SEV2* | SEV2 | SEV1 |
| **Exceptionally severe:** potential irreversible data loss, sensitive data exposure, or safety risk | **Escalate immediately** | **Escalate immediately** | **Escalate immediately** | **Escalate immediately** |

The `*` reminds responders to inspect all slices: 0.3% of the whole system can be 100% of users in a region or tenant requiring continuous service. For the "exceptionally severe" row, **do not wait for percentage thresholds to be met**; activate the dedicated workflow, set provisional severity per policy, and verify with authorized roles. "Escalate immediately" does not automatically equal SEV1 in every organization.

This matrix provides only an **initial reference level**. When put into a runbook, each cell needs duration conditions, minimum evidence, and approved exceptions. Never apply it as arithmetic like "users × importance weight" and round, because that can understate irreversible harm.

### 4.3. Turning the Matrix into Observable Conditions

One concrete way to express this—used strictly for a hypothetical **checkout journey** with a low failure baseline and at least 100 eligible attempts per window:

| Illustrative Condition in 10-Minute Window | Initial Classification Hint | Evidence / Exceptions to Check |
|---|---|---|
| 25% or more of checkout attempts fail to complete due to service errors | SEV1 | Confirm error originates in system, slice by region/channel, and verify monetary transactions |
| 5% to under 25% of checkout attempts fail to complete | SEV2 | Check for 100% affected tenant/region, channel switching capability, and business deadlines |
| 0.5% to under 5% of checkout attempts fail to complete | SEV3 | Check specific user cohorts and upward trend |
| Under 0.5% with no material consequences | SEV4 or below incident declaration threshold | Compare to background error rate and service requirements; do not mask incorrect-data cases |

**Mandatory limits of this example:** Thresholds are illustrative only and invalid outside the hypothetical service; rates must be **compared against baseline** and checked for sample sufficiency; short incidents under 10 minutes may still require high severity if causing major harm; if fewer than 100 attempts occur or telemetry is lost, use absolute counts, user reports, and responsible judgment rather than defaulting to SEV4. Incorrect charges or data loss must never be routed through a rule checking only failed payment rate.

For healthcare, safety, data, or services with special contracts, scales will differ. The table shows **how to translate an abstract concept into measurable conditions**, not recommended numbers to copy blindly.

### 4.4. Conflict-Resolution Rules Across Multiple Criteria

An incident may match multiple rows of criteria. The runbook should state clearly:

1. **Choose the highest severity supported by evidence** among applicable impact criteria, including global scope, region, tenant, and data consequences.
2. **Never average severity** across affected services or users. A critical data pipeline cannot be "diluted" by several healthy pipelines.
3. **Allow justified upgrades** for exceptional consequences, missing telemetry in high-risk situations, or special obligations; record the approver and rationale.
4. **Do not downgrade merely because rollout/rollback has started.** You must verify actual impact has dropped and recovery criteria are met.
5. **Preserve historical peak severity** even when current severity is re-evaluated. Some organizations keep the incident label fixed until closure; follow organizational policy and preserve the assessment timeline.

## 5. Process for Building Criteria for a Service

### Step 1 — Map Journeys and Dependencies

Together with product owners, system owners, and on-call staff, list key journeys; define what "success" means from the user's perspective. Trace flows from UI to APIs, queues, databases, and third parties. Backend metrics must map to outcomes at each step.

**Outputs:** Journey table, eligible user sets, SLI measurement points, data owners, and cross-service impact propagation paths.

### Step 2 — Collect Baselines and Incident History

Analyze success rate, latency, retries, transaction duration, and background error rates by hour/region/channel. For seasonal or peak-load services, baselines must match observation conditions. Review past incidents to find cases where prior severity was over- or under-classified and why.

**Outputs:** Reliable metric set, estimation methods when telemetry is missing, and evidenced anchor cases.

### Step 3 — Define Consequence Levels

For each journey, describe what constitutes "slow but usable", "incomplete", "incorrect yet fixable outcome", "data loss", and "notification obligation". Business owners must confirm the value and commitments tied to each consequence.

**Outputs:** Definitions of minor/moderate/high/exceptionally severe levels, measurable examples, and special cases requiring separate handling.

### Step 4 — Choose Scope Thresholds, Durations, and Minimum Conditions

Set thresholds per journey and eligible population; document the measurement window, minimum sample size, retry deduplication method, baseline comparison, and sliced evaluation. Explain clearly when insufficient metric data requires falling back to manual triage.

**Outputs:** Per-journey SEV table with at least one boundary example between adjacent levels, plus exception rules.

### Step 5 — Connect Criteria to the Incident Command Workflow

Designate who can declare an incident and provisional severity; when the IC confirms, roles supplying customer, security, and business context; re-evaluation cadence; required fields in the incident record; and who must be notified per policy.

**Outputs:** Runbook with a decision tree, decision authority, upgrade/downgrade rules, and links to the communication workflow.

### Step 6 — Drill and Calibrate

Apply the criteria to historical incidents (retrospective) and simulated scenarios (tabletop): compare results between two independent on-call engineers; test rare cases, missing data, a small region with 100% outage, data loss affecting few users, or multiple concurrent incidents. Record ambiguities and revise criteria.

**Outputs:** Versioned rulebook with an owner and a regular review schedule, rather than a table written once and forgotten.

### Initial Triage Decision Diagram

```mermaid
flowchart TD
    A["Receive signal and identify potentially failing journey"] --> B["Determine denominator, slices, and user consequences"]
    B --> C{"Signs of data loss, data exposure, or safety risk?"}
    C -->|"Yes or suspected"| D["Escalate per dedicated workflow; assign provisional severity"]
    C -->|"None observed"| E["Evaluate scope × consequence × duration"]
    E --> F{"Evidence sufficiently reliable?"}
    F -->|"No"| G["Record provisional level; add measurement, owner, and review deadline"]
    F -->|"Yes"| H["Select highest supported SEV level"]
    D --> I["IC confirms, assigns owners, and communicates"]
    G --> I
    H --> I
    I --> J["Mitigate, verify impact, and re-evaluate"]
    J --> B
```

The goal of the diagram is to **shorten time to evidence-based decisions**, not to force the on-call team to wait for complete data while serious harm is underway.

## 6. Applying to Scenarios to Stress-Test Criteria

### Scenario A — Low Global Error Rate, One Region Cannot Purchase

One region accounts for only 2% of total system checkouts. Over 15 minutes, **97% of eligible checkout sessions in that region fail**, while other regions remain stable.

- **Scope evidence:** Globally nearly 2% of checkouts fail; within the affected region, 97%. Verify denominator, unique users, criticality of the region, and failover options.
- **Consequence:** Customers in the region are almost completely unable to complete payment, with no safe workaround.
- **Illustrative classification:** **SEV2**, or higher if policy dictates full outage of a critical region/customer group must be top tier; never pick SEV3 merely because the global error rate is small.
- **What to verify:** Whether traffic shifting succeeded, whether users in that region can transact again, and whether duplicate orders or backlogs exist.

### Scenario B — Widespread Transaction Failures

Over 10 minutes, 3,200 out of 10,000 eligible checkout sessions fail to complete due to a new deployment. Pre-incident baseline error rate was about 1%.

- **Scope:** 32% of checkout sessions failing, substantially above baseline.
- **Consequence:** Core revenue-generating journey is disrupted, with no verified workaround.
- **Illustrative classification:** **SEV1** per the example payment thresholds in Section 4.3.
- **Actions:** IC mobilizes deployment team for safe rollback, assigns verification of payment metrics, ensures no duplicate refunds/charges occur, and updates stakeholders.
- **Recovery criteria:** Checkout completion rate and transaction data return to expected state; pending volume is safely processed.

### Scenario C — Few Users, Major Data Consequences

A job writes incorrect invoice statuses for 12 accounts; it is not yet verified whether full recovery from backups is possible. The next job run is scheduled in a few minutes.

- **Scope:** 12 accounts confirmed so far; data may be incomplete—do not treat this count as final.
- **Consequence:** Risk of financial data discrepancy and loss of reconcilability; potentially irreversible.
- **Illustrative classification:** Trigger **urgent escalation via the data branch** and assign a conservative SEV level per policy (potentially SEV1/SEV2), even though the customer percentage is tiny.
- **Actions:** Pause the job safely per procedure, preserve evidence, and verify restore capability and invoice scope before declaring damage contained.

### Scenario D — API Succeeds, Real Users Fail to Complete

On the dashboard, HTTP 5xx errors remain low. However, checkout page p95 latency climbs from ~600 ms to 12 seconds; checkout abandonment rises from 3% to 21% across 6,000 measured sessions, sustained for 20 minutes.

- **Scope:** Verify degraded session counts and slices rather than looking only at HTTP 200s.
- **Consequence:** Checkout technically returns responses, yet many users abandon before paying.
- **Illustrative classification:** May reach **SEV2** if evidence shows most impact is on a critical journey and crosses approved thresholds.
- **What to verify:** Correlation between latency and abandonment, external causes, whether users succeed on retry, and latency post-mitigation.

### Scenario E — Short Outage Requiring Historical Record

A 90-second error spike causes 70% of login attempts to fail. The system self-recovers before the on-call team gathers complete data.

- **Scope:** 70% of login attempts over ~90 seconds; calculate unique users as well and check for missed tasks.
- **Consequence:** Unable to log in during a brief window; high impact at the time, limited duration.
- **Classification:** Do not auto-conclude SEV4 because errors stopped; apply dedicated criteria for short incidents, recording **peak severity**, confidence, and IC decision. May differ between real-time trading systems and intermittently used systems.
- **What to verify:** Whether errors recur, the origin of self-recovery, and how many sessions had to retry.

### Scenario F — Full Outage for One Critical Tenant

The system serves 900 tenants. Only one tenant with 40 active users loses access for 30 minutes; however, it is a reporting service tied to a filing deadline and that tenant **has no alternative channel**.

- **Scope:** 1/900 tenants system-wide, yet **100% of eligible users in that tenant** cannot complete the journey.
- **Consequence:** Risk of missing a committed obligation; business owner must confirm harm and deadline.
- **Illustrative classification:** **SEV2** if policy includes a dedicated threshold for full outage of a tenant with critical commitments; other organizations may reach different conclusions.
- **What to verify:** Access restored for that tenant, report data completeness, and whether the deadline can be met or notification is required.

These six scenarios show that **low scope does not mean low consequence**, and **severity does not necessarily scale linearly with failed request count**. Good criteria must also account for justified exceptions.

## 7. Runbook Templates and Classification Records

### 7.1. Reference Rule Structure

The example below is a **policy description for discussion**, not an active production configuration or automated rule:

```yaml
policy_name: checkout-impact-severity-example
scope:
  journey: checkout
  unit: eligible_checkout_attempt
  window_minutes: 10
  slices: [region, platform, tenant]
  minimum_sample_for_rate: 100
baseline:
  compare_to_same_journey_and_equivalent_traffic: true
automatic_suggestion:
  - severity: SEV1
    condition: "failure_rate >= 25%, sustained 10m"
  - severity: SEV2
    condition: "5% <= failure_rate < 25%, sustained 10m"
  - severity: SEV3
    condition: "0.5% <= failure_rate < 5%, sustained 10m"
  - severity: SEV4
    condition: "failure_rate < 0.5%; no material user harm"
overrides:
  - "Suspected irreversible data harm: immediate specialist escalation"
  - "Suspected sensitive exposure or safety risk: specialist escalation"
  - "Full outage of critical region/tenant: examine sliced impact"
  - "Insufficient telemetry: manual provisional classification"
approval:
  severity_owner: "Incident Commander or authorized incident lead"
  record_evidence_and_next_review: true
```

Rule ordering matters: when multiple criteria match, prioritize assessing the most severe impact level. The `condition` strings must be **implemented as verifiable queries** in the service's tooling; never run illustrative YAML directly as a classification engine. Upgrade rules covering data, security, and special groups require separate approval before automation.

### 7.2. Active-Response Record

Example internal update:

> **Incident:** INC-2026-EXAMPLE — APAC-2 Region Checkout Failure
>
> - **Update time:** 09:15 ICT (UTC+07:00)
> - **State:** Mitigating
> - **Current severity:** SEV2 (provisional, confirmed by IC)
> - **Highest severity recorded:** SEV2
> - **Scope:** 97% of checkout sessions failing in APAC-2 over 15 minutes; ~2% system-wide
> - **Consequence:** Users in this region cannot complete payment; no verified workaround
> - **Evidence:** 10-minute checkout SLI, transaction logs, and support reports
> - **Uncertainties:** Unique user count, retries creating duplicate transactions, and mobile telemetry completeness
> - **Actions / Owners:** On-call failing over region per runbook; IC coordinating; payment owner verifying safe transactions
> - **Review conditions:** Impact spreads to another region, data corruption occurs, or checkout completion returns to baseline
> - **Next update:** After verifying failover effectiveness per standard communication cadence

Record **detection time, actual start time, affected user set, current severity, peak severity, nature of consequence, evidence, confidence level, decision maker, and review checkpoint**. Never delete past classifications; the timeline lets the postmortem explain why each decision made sense given the information at that moment.

### 7.3. Provisional Classification with Incomplete Information

In the first few minutes, the on-call team may only have an alert in a downstream service or a report from one user group. Never infer "no metrics = SEV4". Instead:

1. Record **what is certain**: "Payments failing in APAC-2, seen on partner dashboard; overall rate unavailable."
2. Record **what is unknown**: denominator, affected user count, transaction persistence state, spread potential.
3. Assign **provisional severity** based on the largest reasonably evidenced sign of harm and the organization's conservative rule; distinguish this from projected risk.
4. Set **action priority** enabling immediate harm reduction, assign someone to gather missing data, and set a re-evaluation time.
5. If exceptional consequences are confirmed, trigger **escalation** even without a global user percentage.

This keeps SEV levels from turning into an argument that stalls mitigation, while ensuring classification remains grounded and accountable.

## 8. Testing Criteria with Data, Drills, and Postmortems

Criteria must be tested for both **inter-rater consistency** and **accurate reflection of harm**.

| Test | Question to Answer | How to Observe |
|---|---|---|
| **Consistency** | Given the same evidence, do two on-call engineers choose similar SEVs? | Have them classify a blinded set of incidents independently and compare variance |
| **Sensitivity** | Are high-harm incidents upgraded on time? | Replay cases with corrupt data, 100% regional failure, and business deadlines |
| **Specificity** | Are too many minor glitches pushed to SEV1/SEV2? | Review declaration counts and reasons for over-classifying relative to real impact |
| **Usability under missing data** | Can triage reach a provisional conclusion with a review deadline? | Drill telemetry-loss or cross-system failure scenarios |
| **Real-experience alignment** | Are low HTTP errors masking slow checkout and abandonment? | Cross-reference technical metrics with conversion, user counts, and support |
| **Updatability** | When an incident spreads, does the team upgrade and notify promptly? | Drill canary spreading to production and rollback capability |
| **Post-incident transparency** | Are peak severity and upgrade/downgrade reasons preserved in the timeline? | Audit incident records and blameless postmortems |

After an incident, ask: "Why did our criteria table yield SEV3 while a tenant suffered a total outage?", "Which missing slice metric delayed awareness of the consequence?", "Which threshold made SEV1 alerts noisy?" Turn answers into **runbook and telemetry improvements with an owner, due date, and acceptance criteria**. The goal is improving the decision system, not blaming individuals using hindsight.

When changing thresholds, version the criteria set and record the effective date. Historical incidents classified under an older version must keep their original point-in-time record; trend analysis can add a "severity mapped to new rules" column if truly needed, without silently altering original data.

## 9. Approval Checklist Before Production Use

- [ ] Every **critical user journey** has a success/failure definition, owner, and reliable SLI source.
- [ ] **Eligible population**, measurement unit, retry deduplication, baseline, time window, and low-sample rules are documented.
- [ ] Slicing by **region, channel, tenant, or cohort** is in place so concentrated outages are not masked.
- [ ] Consequences are categorized by **unavailability, performance, incorrect outcomes, data, security/safety, and recoverability**.
- [ ] SEV thresholds include **boundary examples**, conflict-resolution rules, and cases requiring immediate escalation.
- [ ] An authorized role is designated to **confirm or change severity**, log rationale and review checkpoints, and preserve peak severity.
- [ ] The runbook connects classification to **Incident Command, communication, mitigation, and recovery verification conditions**.
- [ ] Criteria have been validated against historical incidents and **counterexample drills**, with an owner for the next review.

**Key takeaway:** To build reliable severity criteria, start from the task users want to accomplish, define **scope with the right denominator**, assess **actual consequences and reversibility**, and set measurable thresholds with clear exception mechanisms. This structure enables Incident Commanders to classify consistently, respond promptly, and communicate honestly throughout the entire incident lifecycle.
