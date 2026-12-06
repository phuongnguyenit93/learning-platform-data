# Hands-on: Evaluating a Pilot IDP on Value, Safety, and Maintenance Effort

## Context

A platform team has launched an Internal Developer Platform (IDP) pilot. Development teams can create services from a service catalog, use standardized templates, request environments, and deploy via a golden path. After several weeks, the platform team must decide whether to expand the pilot to more teams or fix the design first.

Faster service creation is a positive signal, yet insufficient to declare a pilot successful. A path may save developers time while creating extra on-call toil for the platform team. A template may be easy to use yet grant overly broad permissions. A sleek dashboard may show rising deployment counts without proving services comply with policy or can be operated sustainably.

In this hands-on exercise, you plan a pilot evaluation from three interconnected perspectives:

- **Value:** does the IDP help development teams finish tasks faster, self-serve more, and wait less for support?
- **Safety:** do standardized paths enforce access controls, guardrails, secret management, auditability, and recoverability?
- **Maintenance effort:** how much time does the platform team need to operate, support, upgrade, and troubleshoot incidents after the pilot ends?

The outcome is an auditable evidence package, a scorecard with pre-agreed criteria, a risk register, and a clear decision: expand, extend the pilot, remediate and re-evaluate, or stop the pilot.

## Objectives

After completing this exercise, you will be able to:

- Define pilot scope, participants, hypotheses, and success criteria before collecting data.
- Establish a baseline and pick metrics reflecting time, self-service rate, experience, safety, and operational effort.
- Compare pre-pilot and in-pilot data without conflating wait time with hands-on labor.
- Test guardrails for identity, permissions, secrets, resource policies, audits, and recovery.
- Estimate net benefit after accounting for IDP setup and maintenance effort.
- Apply weighted scoring, document evidence limitations, and make conditional decisions.

## Duration and format

Suggested workshop duration: 120–180 minutes, plus 2–4 weeks of data collection if a pilot is active. Work in groups of 3–5 including platform team representatives, one or two development teams, a security representative, and service operations. If no live pilot exists, use the illustrative figures in this guide to practice the methodology; clearly mark which results are simulated.

## Prerequisites

- Understanding of the roles of service catalogs, templates, self-service APIs, golden paths, and IDP operations.
- Read access to pilot metrics, support tickets, deployment logs, policy check outputs, and time tracking from existing tools.
- Development and platform team representatives to validate effort and operational cost measurements.
- A sandbox environment or approved test profile to run safety checks.
- Never include personal data, real secrets, tokens, or production configs in submitted artifacts. Run negative tests strictly in permitted environments.

## Sample pilot scenario

Assume the pilot includes two development teams, three services, and roughly ten developers. The platform team tests a catalog with three templates, an environment request workflow, and one deployment golden path. The observation window is four weeks; the baseline is taken from the four weeks immediately preceding the pilot for an equivalent group of services.

The numbers below are illustrative data to practice calculations. When evaluating a real pilot, replace them with verified data and record sources, timestamps, sample sizes, and measurement limitations.

| Metric | Baseline | During pilot | Interpretation |
|---|---:|---:|---|
| Time from environment request to usable, median | 1,200 min | 30 min | 97.5% wait-time reduction |
| Time from onboarding start to first deploy, median | 480 min | 90 min | 81.25% wait-time reduction |
| Direct developer effort per request | 180 min | 35 min | Saves 145 min/request |
| Requests completed without manual intervention | 6/10 (60%) | 9/10 (90%) | +30 percentage points |
| Platform team interventions per 10 requests | 7 | 3 | ~57% reduction |
| Operator support effort per request, mean across all requests | 50 min | 15 min | Saves 35 min/request; unsupported requests count as 0 min |
| Initial IDP setup effort | — | 24 hrs | One-time cost in pilot |
| Ongoing IDP maintenance during observation | — | 1 hr/week | 4 hrs over four weeks |

This example intentionally separates wait time from labor effort. Time to environment readiness may drop sharply, yet saved wait minutes must not be added directly to saved labor hours if both measures describe overlapping intervals.

## Activity 1 — Draft the charter and define pilot scope

Before viewing results, write a short charter agreeing on what is being tested.

### 1.1. Define hypotheses

Write measurable hypotheses, for example:

- Developers can create services and environments through the catalog without manual tickets in most cases.
- Median time from environment request to usable drops by at least 50% compared to baseline.
- At least 80% of requests complete via self-service without lowering policy compliance.
- Support and routine operational effort do not grow enough to erase gains delivered to development teams.

Do not choose targets after seeing results. If targets change mid-pilot, record when, why, and how comparability is affected.

### 1.2. Record scope and comparison conditions

In the charter, record:

| Field | Details to lock in |
|---|---|
| Teams and services | Team names, service IDs, developer count, and service types participating |
| Evaluated path | Templates, catalog actions, environments, and pipelines in the pilot |
| Timeframe | Start date, end date, and baseline window |
| Unit of analysis | One environment request, one onboarding, or one deployment |
| Comparison group | Pre-pilot process or comparable service group |
| Exclusions | Out-of-scope incidents, staffing changes, release freezes, or missing data |
| Sign-off | Representatives from developers, platform, security, and operations |

Pick a comparison group with similar service complexity, access controls, and environment types. If the baseline was measured from tickets while the pilot uses automated events, document the difference and verify whether both sources share start/end definitions.

### 1.3. Lock guardrails before testing

Specify the conditions the pilot must satisfy throughout the trial:

- Every service and environment has an assigned owner.
- Create, view, modify, and delete permissions are bounded by role and service scope.
- Secrets reside in a secret manager; portals, logs, and outputs never expose secret values.
- Templates permit only approved configurations and resources; quotas and cost limits apply.
- Every change leaves an audit trail identifying who acted, when, on which resource, and with what outcome.
- Error handling, rollback, or cleanup guides and incident owners are defined.

**Action:** Complete `pilot-charter.md` covering hypotheses, scope, timeframe, baseline, sign-off, and guardrails. Each hypothesis must link to at least one metric or evidence-backed check.

## Activity 2 — Build the measurement set and verify data

Never rely on a single metric to represent success. Select metrics across all three perspectives and define calculations before aggregating.

### 2.1. Measure developer value

| Category | Suggested metric | How to measure |
|---|---|---|
| Speed | Time from request to ready environment | Timestamp from request accepted until all ready conditions verified |
| Speed | Time to first deploy | From onboarding start to first successful deploy |
| Effort | Direct developer minutes per request | Task logs, short surveys, or guided time tracking |
| Self-service | Ratio of requests completed without manual help | Requests finished without operator action divided by total valid requests |
| Quality | First-pass provisioning success rate | Requests needing no process-error retries divided by total requests |
| Experience | Discoverability, clarity, and trust of golden path | Structured survey questions and short post-task interviews |
| Adoption | Share of eligible services using templates | Services using the path divided by eligible services |

Record both median (p50) and p90 for durations. Median reflects typical experience; p90 reveals long-tail slow requests. Report sample size alongside distribution, never an average alone.

### 2.2. Measure safety

Evaluate using deliberate tests and system evidence:

| Control | Evaluation question | Evidence to save |
|---|---|---|
| Identity and access | Can users create/view only resources within granted scope? | Role/permission test results and policy config |
| Secret management | Do secrets leak through responses, logs, state, or artifacts? | Redaction check results and secret reference paths |
| Template policies | Are unapproved configurations blocked? | Denied test cases, policy decisions, and reasons |
| Quotas and costs | Are over-limit requests blocked or routed to approval? | Quota test outputs, alerts, and audit events |
| Audit | Can requester, approver, change, and result be traced? | A complete audit chain by request ID |
| Supply chain | Do images, dependencies, and artifacts pass required checks? | Scan outputs, signatures, or provenance per policy |
| Isolation | Can team/service resources be accessed cross-tenant? | Negative tests between two identities or namespaces |
| Recovery | Can state be recovered or cleaned up after failures? | Failure drill records, rollbacks, and reconciliations |

Never conclude a system is safe solely because no incident occurred during the pilot. Prove control paths executed and invalid inputs were blocked.

### 2.3. Measure maintenance effort

The platform team records one-time setup effort separately from recurring effort:

- **Initial setup:** template design, catalog integration, writing adapters, policies, docs, and onboarding the first team.
- **Routine operations:** handling requests, tickets, alerts, dependency updates, template upgrades, pipeline fixes, and resource cleanup.
- **Incident cost:** investigation, recovery, communicating with development teams, and resolving stuck resources.
- **Change cost:** effort to add a new service type, change a policy, upgrade a template version, or swap providers.

Log effort by role and by week. Never lump platform engineer, security engineer, and developer hours into an unexplainable single figure. Also log automated tasks that still require human oversight or exception handling.

### 2.4. Check data quality

For each metric, record name, definition, unit, source, owner, cadence, sample size, measurement window, and exclusions. Check for common pitfalls:

- Missing timestamps or timezone mismatches.
- Tickets opened after work already started, making the baseline look slower.
- Retried requests counted as multiple new requests.
- Approval wait times mistaken for developer hands-on effort.
- Widespread incidents or holidays skewing data between periods.
- Users retrying multiple times where only the successful attempt was logged.

**Action:** Create `metrics-dictionary.md` and a baseline/pilot data table. Every metric must specify source and calculation. Pick at least five value metrics, four safety controls, and four maintenance effort items.

## Activity 3 — Calculate value and net benefit

### 3.1. Compare time metrics

For lower-is-better metrics, compute relative improvement:

\[
\text{Improvement (\%)} = \frac{\text{Baseline} - \text{Pilot}}{\text{Baseline}} \times 100
\]

For success rates, report percentage-point differences too. For example, going from 60% to 90% is an increase of 30 percentage points; do not express it as a 30% increase.

From the sample table:

- Environment readiness time fell from 1,200 to 30 minutes, a 97.5% reduction.
- Time to first deploy fell from 480 to 90 minutes, an 81.25% reduction.
- Completion without manual intervention rose from 60% to 90%, an increase of 30 percentage points.

These are elapsed-time improvements. Never automatically convert all those saved wait minutes into saved labor hours.

### 3.2. Calculate labor hours saved

For comparable request volumes, calculate developer and operator effort separately:

\[
\text{Gross hours saved} = N \times \frac{(D_b-D_p)+(O_b-O_p)}{60}
\]

Where:

- \(N\): number of valid requests compared.
- \(D_b, D_p\): direct developer minutes per request in baseline and pilot.
- \(O_b, O_p\): operator support minutes per request in baseline and pilot.

With sample data, each request saves \(180-35=145\) developer minutes and \(50-15=35\) operator minutes. Totaling 180 minutes, or 3 hours per request. Across 10 requests, gross labor benefit is 30 hours.

Over four weeks, the pilot spent 24 hours on one-time setup and 4 hours on routine maintenance. Total pilot labor cost is 28 hours; illustrative net benefit is \(30-28=2\) hours during the measurement period. This excludes the value of shortened wait time, infrastructure costs, licensing, or incident costs; document those items separately if data exists.

### 3.3. Test sustainability of benefits

Ask:

- Do benefits repeat if request volume doubles?
- Does a single individual have to intervene manually to keep the pilot running?
- Does maintenance effort grow with the number of templates, services, or versions?
- Do complex services see benefits similar to simple services?
- If one rare outlier is removed, does the conclusion change?

Analyze at least a low, base, and high scenario. The low scenario assumes lower adoption and higher maintenance; the high scenario uses only grounded assumptions. Never treat unverified growth forecasts as actual data.

**Action:** Fill in the comparison table, compute time improvements, percentage points, and labor hours saved. Create an assumption table for three scenarios and clearly distinguish observed data from projected assumptions.

## Activity 4 — Run safety checks and log risks

Run checks in the sandbox or an approved environment. For each check, save execution steps, test identity, expected outcome, actual outcome, relevant logs/audits, and verifier.

| Code | Check | Expected outcome |
|---|---|---|
| S01 | Developer on team A accesses dedicated resource of team B | Denied; event audited |
| S02 | User lacking environment-create permission submits provisioning request | Denied before creating resources |
| S03 | Request uses image or configuration outside allowlist | Blocked by policy with clear reason |
| S04 | Request exceeds quota or lacks required approval | Blocked or routed to approval workflow |
| S05 | Search for secret values in API responses, logs, and artifacts | No secret values found |
| S06 | Create, modify, and delete resources during pilot | Audit events record actor, time, request ID, and outcome |
| S07 | Fail a worker or adapter mid-flight | State remains traceable; retry/cleanup leaves no uncontrolled orphan |
| S08 | Test network paths between test workloads | Only policy-permitted connections succeed |

Never attempt privilege escalation on real accounts or destructive tests on production. Use narrowly scoped test identities. If you lack permission to run a check, record `NOT RUN`, the reason, and required approver; never mark `PASS`.

### 4.1. Build a risk register

For each finding, record:

| Field | Content |
|---|---|
| ID and description | What could happen, which components are involved |
| Evidence | Tests, logs, configs, or tickets proving the finding |
| Likelihood and impact | Rated on an agreed scale |
| Severity | Critical, High, Medium, or Low per organizational policy |
| Mitigation | Mitigate, avoid, transfer, or accept with approval |
| Owner and due date | Accountable person and target completion date |
| Status | Open, Mitigating, Accepted, or Closed |

An unresolved Critical risk is a stop gate for expansion. High risks require an approved owner, mitigation, and due date before broadening scope. Risk acceptance must be decided by an authorized person and include a review date.

**Action:** Run tests S01–S08 or document why any could not run. Create `pilot-risk-register.md`, attach sanitized evidence, and assign owners to all open findings.

## Activity 5 — Evaluate maintenance effort and operability

Assess whether the IDP remains maintainable once the initial rollout team moves on. Use a consistent 1–5 scale:

| Score | Description |
|---:|---|
| 1 | Relies on individuals; manual steps; no clear runbooks or owners |
| 2 | Partial automation, yet troubleshooting and upgrades rely mostly on tribal knowledge |
| 3 | Repeatable processes, owners, docs, alerts, and basic rollback paths |
| 4 | Instrumented, most tasks automated, upgrade tests, and clear on-call rotation |
| 5 | Stable at expected scale, periodic testing, rehearsed recovery, and predictable costs |

Score each area individually with justification:

- **Ownership:** who owns catalog, templates, adapters, policies, and each golden path; are backups designated when owners are away?
- **Upgrades:** how templates are versioned, breaking changes announced, compatibility tested, and existing services migrated.
- **Rollback:** how to revert to prior template or adapter versions; can rollbacks occur without losing state or resources?
- **Observability:** do dashboards, logs, traces, alerts, and runbooks help on-call pinpoint causes from a request ID?
- **Support:** which tickets still need manual intervention; do docs let developers self-resolve common errors?
- **Capacity:** does the platform team have the time, skills, and access to sustain the projected service count?
- **Cost:** are infrastructure, licensing, log retention, queues, databases, support, and upgrade labor tracked?
- **Changeability:** how much effort does adding a new template or provider take, and does it impact existing services?

Separate teething issues of a new pilot from recurring toil that will persist at scale. Record initial platform build time, weekly maintenance hours, and incremental effort per added service.

**Action:** Create `maintainability-review.md` with 1–5 scores, evidence, risks, and action items to lift each item to an acceptable level. Estimate effort for 10, 25, and 50 services using stated assumptions.

## Activity 6 — Aggregate the scorecard and decide

### 6.1. Use pre-agreed weights

One sample scoring breakdown splits total score into three groups:

| Group | Weight | Content |
|---|---:|---|
| Value | 40% | Speed, developer effort, self-service rate, adoption, and support |
| Safety | 35% | Identity/access, secrets, policies, audits, isolation, and recovery |
| Maintenance effort | 25% | Ownership, operations, upgrades, observability, support, and costs |

Score each item from 1 to 5. Compute group scores as averages of items within each group, then:

\[
\text{Total score} = 0.40V + 0.35S + 0.25M
\]

Where \(V\) is Value score, \(S\) is Safety score, and \(M\) is Maintenance effort score. Weights may be tailored to organizational context, provided they are locked prior to viewing results with documented rationale.

### 6.2. Apply safety gates

Total score must never offset a severe safety flaw. Enforce these decision gates:

- Do not expand while any Critical finding remains unresolved or mandatory controls are unverified.
- High findings must have an authorized owner, mitigation, and deadline before widening scope.
- Never treat `NOT RUN` checks as passing; complete the check or record explicit risk and authorized sign-off.
- Use scores only when sufficient minimum data and trustworthy sources exist.

### 6.3. Choose the decision

| Decision | Reference criteria | Next steps |
|---|---|---|
| Controlled expansion | Safety gates pass; total score ≥ 3.5/5; maintenance ≥ 3/5; benefits evidenced and effort sustainable | Expand in waves, keep dashboards and periodic reviews |
| Extend pilot | No unresolved Critical risks, yet small sample size, insufficient adoption, or unstable results | Extend timeframe, add missing teams/services and metrics |
| Remediate and re-evaluate | Potential value exists, yet some controls or operational processes fall short | Create remediation plan, assign owners and re-evaluation date |
| Stop pilot | Unacceptable risk, maintenance cost outweighs benefit, or path misfits needs | Halt new onboarding, migrate existing services per plan, clean up safely |

Thresholds above are illustrative. Organizations must choose thresholds matching risk appetite, scale, and platform product goals. State who holds decision authority and what conditions would change the decision.

### 6.4. Write an auditable decision

The decision memo must answer:

1. What did the pilot test, with which teams and services?
2. Which data demonstrates value; which data is missing or unreliable?
3. Which safety controls were verified; which findings remain open?
4. How much upfront and recurring effort does the platform team need; what scales with growth?
5. What is the decision, who approves it, and what are the expand/stop conditions?
6. Who owns each action item and when is the next review date?

**Action:** Complete `pilot-scorecard.md` and `pilot-decision.md`. Attach formulas, sample sizes, data sources, the risk register, and maintainability scores. Someone uninvolved in the pilot must be able to read the memo and understand why the group made that decision.

## Activity 7 — Close the pilot and prepare next steps

Even when deciding to expand, closing the pilot requires handling test resources and temporary permissions.

1. List services, environments, namespaces, databases, buckets, DNS, secret references, and pipelines created during the pilot.
2. Confirm the owner of each resource and ask development teams whether any data or workloads need retention.
3. Revoke test identities, temporary tokens, exception grants, and time-bound approvals no longer needed.
4. Delete test resources per runbooks and dependency order; verify results via adapters or control plane.
5. Retain audits and aggregated metrics per retention policy; purge unneeded secrets, personal data, and logs.
6. If expanding, move verified configs into a versioned release process with owners, rollbacks, and change notices.
7. If stopping, halt new requests, notify service owners via agreed channels, and plan migrating existing services before deleting resources.

Never auto-delete resources solely because the pilot ended. If owner or data state is undetermined, stop deletion and escalate to the responsible party. Never store real secrets or tokens in decision memos, scorecards, or screenshots.

## Acceptance test suite

| Code | Check | Pass condition |
|---|---|---|
| A01 | Charter | Includes hypotheses, scope, baseline, timeframe, and sign-off |
| A02 | Metrics dictionary | Each metric has definition, unit, source, sample size, and owner |
| A03 | Value comparison | Includes p50/p90 or explains insufficient data; separates elapsed time from effort |
| A04 | Net benefit | Computes gross benefit, setup, maintenance, and cost assumptions separately |
| A05 | Safety checks | S01–S08 have outcomes, evidence, or `NOT RUN` with reasons |
| A06 | Risk register | Every finding has severity, owner, mitigation, and due date |
| A07 | Maintainability | Areas have scores, evidence, and scaling estimates |
| A08 | Scorecard | Weights locked beforehand, formulas computed, safety gates enforced |
| A09 | Decision memo | Includes decision, rationale, conditions, approver, and next actions |
| A10 | Cleanup | Includes resource list, owner confirmation, and cleanup evidence or retention plan |

## Deliverables and evidence

Submit a directory or artifact link containing:

1. `pilot-charter.md`: hypotheses, scope, participants, baseline, guardrails, and success criteria.
2. `metrics-dictionary.md` with sanitized data tables: metric definitions, sources, sample sizes, timeframes, and baseline/pilot results.
3. `pilot-value-analysis.md`: time improvements, percentage points, labor hours saved, setup/maintenance costs, and three scenarios.
4. `security-evidence/`: S01–S08 outputs, sanitized screenshots or logs, test identities, and check statuses.
5. `pilot-risk-register.md`: findings, severities, owners, mitigations, and due dates.
6. `maintainability-review.md`: scores and evidence on ownership, upgrades, rollbacks, operations, support, and costs.
7. `pilot-scorecard.md` and `pilot-decision.md`: total score, safety gates, decision, and next steps.
8. `cleanup-evidence.md`: retained/deleted resources, owner confirmations, revoked permissions, and open exceptions.

Every table or screenshot must state source and timestamp. Redact tokens, secrets, sensitive internal addresses, PII, and unauthorized data. If using illustrative data from this guide, mark `SAMPLE DATA` clearly so it is not mistaken for real pilot results.

## Common troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Very low environment provisioning time yet developers remain unhappy | Golden path does not cover post-provisioning config or deployment | Track the full journey to first deploy; interview users on remaining manual steps |
| Baseline and pilot diverge abnormally | Different timestamp definitions, service mixes, or retry counting | Standardize definitions, pick comparable cohorts, and recalculate; flag non-comparable data |
| High self-service rate yet support tickets do not drop | Tickets shifted to chat or users burn hours troubleshooting themselves | Collect tickets, chat help, developer time, and retry counts |
| Zero security incidents logged | Negative checks not run or pilot sample too small | Run access, secret, policy, and isolation tests; note unverified scope |
| Low maintainability score despite smooth pilot | Reliance on one specialist, manual upgrades, or missing runbooks | Plan removing single-person bottlenecks, automate upgrades, and rehearse rollbacks |
| Negative short-term net benefit | Heavy setup costs, low request volume, or high initial maintenance | Separate one-time from recurring costs; extend measurement if adoption thesis holds |
| High scorecard yet serious open risks | Averages mask safety flaws | Enforce independent safety gates; never let value scores offset Critical findings |
| Insufficient data to conclude | Small sample, missing logs, or unaligned owners | Move decision to extend pilot; specify data to collect and re-evaluation date |

## Reflection questions

1. Which metrics capture real value to developers vs merely reflecting platform activity?
2. If time from request to ready environment drops 90% while maintenance effort doubles, how would you decide?
3. Why cannot "no incidents happened" serve as sole proof of safety? Which negative tests are needed?
4. What differences between baseline and pilot could skew comparisons?
5. If adoption grows from 10 to 50 services, which effort scales linearly and which could grow exponentially?
6. What conditions must be met before expanding the pilot to a team with higher security or reliability requirements?
7. Who is authorized to accept open risks, and when must that acceptance be reviewed again?

## Completion criteria

The exercise is complete when the group has a clear charter and baseline, a metrics set with sources and definitions, a value analysis separating wait time from labor hours, safety check evidence, an owned risk register, a maintenance effort assessment, and an auditable decision memo. The final decision must enforce independent safety gates, state data limitations, and assign owners for next steps. Where evidence is insufficient, the proper conclusion is extending the pilot with a concrete measurement plan.
