# Managing Owners and Deadlines for Reliability Gaps

## Learning Objectives

After this lesson, learners can:

- Capture reliability gaps from tests, incidents, architectural reviews, and operational observations as trackable work items.
- Assess risk severity and prioritize remediation based on business impact, likelihood, blast radius, and uncertainty.
- Assign a single accountable owner, collaborating roles, and risk-acceptance approvers.
- Set well-founded remediation deadlines accounting for urgency, dependencies, effort, and deployment windows.
- Decompose large gaps into concrete actions with clear deliverables, completion criteria, and verification evidence.
- Track backlog aging, overdue items, blockers, interim risk acceptances, and post-closure effectiveness.
- Integrate action tracking into reliability testing, incident reviews, releases, and SLO reviews.

## 1. What Is a Reliability Gap?

In reliability testing, a gap is the discrepancy between a system's current behavior or capability and defined requirements, objectives, or controls. Gaps can surface through failing tests, fault injection, soak tests, failover/restore drills, incident reviews, SLO reviews, configuration audits, or production observation.

Examples:

- Tests show retries without jitter sharply amplify dependency calls when a dependency slows down.
- Restore drills miss RTO because manual KMS permission grants are required.
- Queues are unbounded and oldest-message age keeps rising when consumers slow down.
- Missing transaction ledgers prevent proving RPO after recovery.
- Runbooks specify writer promotion without proving fencing of the old writer.
- Alerts catch high CPU yet miss business transaction failures or queue age.
- A critical test stays quarantined for weeks without compensating controls.

A finding becomes a manageable improvement action only when described clearly: what is missing, why it matters, what scope is affected, who is accountable, when it must be resolved, and what evidence confirms remediation.

Do not manage findings as generic tasks. "Improve reliability" is too vague to assign or verify. Frame concrete outcomes instead, such as: "Cap fallback concurrency to the level approved by the database owner and prove p99/DB QPS stay within guardrails when the cache is unavailable."

## 2. Gap Sources and Recording Practices

Gaps originate from multiple sources, each carrying different evidence types and confidence levels.

| Source | Example Findings | Evidence to Link |
| --- | --- | --- |
| Load/stress/soak tests | Rising latency, memory leaks, non-draining queues | Scenario version, workload, metrics, logs, and test run ID. |
| Fault injection | Circuit breaker fails to open or blast radius exceeds bounds | Fault profile, targets, timeline, traces, and guardrails. |
| Failover/DR exercises | RTO/RPO missed, missing fencing | Recovery timeline, watermarks, transaction ledger, and runbook. |
| Incidents/postmortems | Retry storms, data mismatches, slow detection | Incident ID, timeline, RCA, and business impact. |
| Production telemetry | Error budget burn, dependency latency, stale data | Dashboards, SLI windows, traces, and alert history. |
| Architecture/security reviews | Shared failure domains, overly broad emergency permissions | Design decisions, threat/risk analysis, and policy references. |
| Maintenance/releases | Non-resumable migrations, missing connection draining | Release ID, deployment logs, migration checkpoints. |
| SLO/capacity reviews | Workload forecasts exceed headroom or new RTOs remain unmet | Forecasts, SLO revisions, capacity models, and test baselines. |

Preserve provenance when recording gaps so anyone can trace back to the source. Do not paste a single meeting takeaway; attach links or IDs to test runs, incidents, dashboards, traces, commits, or operational docs per organizational retention rules.

### 2.1 Distinguishing Confirmed Gaps from Hypotheses

Some findings have direct evidence; others are hypotheses awaiting verification. Use clear statuses:

- **Confirmed:** evidence demonstrates a requirement/guardrail violation or missing capability.
- **Suspected:** signals exist, yet evidence is insufficient to conclude.
- **Accepted limitation:** known limitation formally approved within a defined scope and timeframe.
- **Not applicable:** evaluated with clear justification for why it does not apply.
- **Duplicate:** the same issue is already tracked under another action; link them instead of spawning two independent workstreams.

Do not turn a hypothesis into a confirmed defect merely because it sounds plausible. For suspected gaps, the initial action may be gathering evidence or running a verification experiment, complete with an owner and deadline.

## 3. Writing Actionable Gap Descriptions

A good record contains enough context for the assignee to understand the issue without reconstructing entire conversations.

Minimum fields:

1. **Title:** concise summary of the outcome or risk to address.
2. **Observed condition:** what happened and under what conditions.
3. **Expected condition:** which requirement, SLI/SLO, RTO/RPO, or invariant must hold.
4. **Impact:** impact on users, business, data, or recoverability.
5. **Scope:** affected services, endpoints, regions, tenants, versions, and environments.
6. **Evidence:** test run, metric, trace, log, ledger, or incident references.
7. **Uncertainty:** what is confirmed, hypothesized, and missing.
8. **Proposed outcome:** desired state after remediation.

Example insufficient description:

> Retries are broken, fix soon.

Example actionable description:

> In scenario `dependency-latency-v4` at 250 RPS, when the inventory API's latency rises to 2 seconds, the order service averages 4.8 attempts per logical request and queue age exceeds 90 seconds. The p99 SLO is breached on two endpoints that do not call inventory directly. Retries must be bounded to the request deadline, with jitter and an inventory bulkhead added; re-verify under the exact workload/fault profile, measuring attempt ratio, p99, queue age, and business duplicates.

The second description clarifies scope, mechanism, proposed controls, and verification criteria. Owners may propose alternative solutions as long as they satisfy the expected outcome and evidence standards.

## 4. Prioritizing by Risk, Not Just Implementation Ease

Not all gaps carry equal urgency. One bug may be easy to patch yet low impact; a gap in backup decryption keys or fencing may trigger rarely yet cause catastrophic harm.

Evaluate at minimum these dimensions:

- **Impact:** severity of impact on critical journeys, data, revenue, safety, or service obligations.
- **Likelihood/exposure:** probability of occurrence or how often the system encounters the trigger condition.
- **Blast radius:** count of services, regions, tenants, or users potentially affected.
- **Detectability:** ability to detect the issue before impact spreads.
- **Recovery difficulty:** time, effort, and dependencies needed to recover.
- **Evidence confidence:** certainty of supporting evidence and assumptions.
- **Existing controls:** current mitigations and their proven effectiveness.

### 4.1 Simple Prioritization Matrix

An impact-vs.-likelihood matrix serves as a starting point:

| Impact \ Likelihood | Low | Medium | High |
| --- | --- | --- | --- |
| Low | P4 – monitor | P4 – plan | P3 – schedule |
| Medium | P3 – plan | P3 – prioritize | P2 – soon |
| High | P2 – soon | P1 – urgent | P1 – urgent |

This classification is illustrative, not mandatory. Organizations must define each tier and tailor it to their risk appetite. A gap can be elevated in priority despite low likelihood if its consequence is irreversible data loss or breaching a critical obligation.

### 4.2 Do Not Let Scores Mask Special Risks

Composite scores help sort backlogs, yet never replace engineering judgment. Authorization flaws, data corruption, split-brain risks, or unverified backup decryption may warrant immediate action despite low likelihood scores.

Document explicit rationale whenever priority overrides the matrix. If a risk is accepted temporarily, require an authorized approver, defined scope, compensating controls, and an acceptance expiration date.

### 4.3 Connecting Gaps to SLOs and Error Budgets

Gaps that rapidly burn error budgets or threaten critical SLOs typically demand high priority. However, availability error budgets do not fully capture correctness, data loss, or security risks. Evaluate business invariants and recovery objectives in parallel.

Examples:

- p99 breaching SLO during peak hours: prioritize by impact and frequency.
- Unprovable RPO due to missing ledger: assign a clear owner for evidence/recovery risk even if no data loss has occurred yet.
- Duplicate payments in testing: assign high priority for correctness and financial impact even while availability stays green.

## 5. Assigning Clear Ownership

Every gap needs a single **Accountable Owner** ultimately responsible for driving the issue to the agreed outcome. Multiple contributors may assist, yet ultimate accountability must never rest on a vague group.

Common roles:

- **Accountable Owner:** owns the outcome, updates status, coordinates contributors, and escalates blockers.
- **Implementer:** executes code, configuration, infrastructure, or runbook changes.
- **Reliability/Test Owner:** updates scenarios, runs verification, and archives evidence.
- **Service/Business Owner:** validates acceptable system behavior and business impact.
- **Dependency Owner:** addresses dependent components such as databases, networks, brokers, or providers.
- **Risk Approver:** authorized to formally accept residual risk per governance.

One person may wear multiple hats in small teams. What matters is avoiding ambiguity in accountability and decision authority.

### 5.1 Using RACI Across Multiple Teams

RACI clarifies who executes, who holds final accountability, who must be consulted, and who should be informed.

| Activity | Service Owner | Implementer | Test/Reliability | Dependency Owner | Risk Approver |
| --- | --- | --- | --- | --- | --- |
| Define impact and outcome | A | C | R/C | C | I |
| Design solution | A | R | C | C | I |
| Implement changes | A | R | C | C | I |
| Verify via testing | A | C | R | C | I |
| Accept residual risk | C | I | C | C | A/R |

`R` is Responsible, `A` is Accountable, `C` is Consulted, `I` is Informed. Each action should have exactly one Accountable Owner; if multiple teams own distinct deliverables, split them into linked actions.

### 5.2 Owners Must Have Appropriate Authority and Capability

Never assign a gap to someone lacking access, change authority, or ability to coordinate required dependencies. When an owner depends on another team, record the dependency and point of contact; the primary owner remains responsible for tracking until completion.

During staffing or organizational changes, transfer ownership via an explicit handoff covering context, evidence, prior decisions, remaining work, deadlines, and artifact links. Never leave actions "unassigned" indefinitely.

## 6. Setting Evidence-Based Deadlines

Deadlines must reflect actual risk and engineering effort. Avoid labeling everything "ASAP" or picking dates purely to turn dashboards green.

When estimating deadlines, weigh:

- Priority tier and ongoing risk exposure window.
- Implementation, review, rollout, and rollback effort.
- External dependencies and approval lead times.
- Maintenance windows, release freezes, and peak traffic calendars.
- Time required to gather baselines and run verification tests.
- Availability of interim mitigations while awaiting a permanent fix.
- Owner capacity and competing priorities.

### 6.1 Priority-Tier Deadlines

An internal policy might specify:

| Tier | Meaning | Response / Target Guidance |
| --- | --- | --- |
| P1 | Critical risk, severe impact, or missing vital control | Immediate owner, instant containment plan, and fix deadline approved by incident/risk owner. |
| P2 | High risk threatening SLOs or recovery | Plan and owner promptly; prioritized in the nearest sprint/release. |
| P3 | Moderate risk with workarounds or bounded scope | Scheduled into an agreed sprint/release plan. |
| P4 | Minor improvement or low risk | Tracked in backlog with scheduled review so it is not lost. |

Exact timelines must be agreed upon by the organization based on scale and risk appetite. Never enforce sample SLA tables as defaults without formal approval.

### 6.2 Separating Implementation Due Dates from Verification Due Dates

Merging a change does not close a gap. Separate milestones:

- **Containment due:** interim impact-reduction controls live.
- **Implementation due:** primary fix deployed.
- **Verification due:** tests or measurements prove the outcome.
- **Review/expiry date:** re-evaluation date for temporarily accepted risks.

For instance, a team might cap retries the same day to contain blast radius while taking another sprint to implement deadline propagation and run fault tests. Tracking separate dates clarifies whether the system has interim protection or full root-cause remediation.

### 6.3 Using Explicit Dates and Tracking Forecast Changes

Record dates with clear timezones or calendar conventions. Whenever deadlines slip, preserve the original date, new date, rationale, and approver. Never silently push dates out to hide overdue items.

If a reliable deadline cannot yet be set, assign a short deadline for investigation/estimation with an owner. "TBD" must never become an open-ended state.

## 7. Breaking Large Gaps into Completable Actions

A gap may span multiple teams and phases. Decompose by verifiable deliverables rather than merely by team names.

For example, the gap "Database restore RTO exceeds target" can be broken into:

1. Measure each restore stage to pinpoint bottlenecks.
2. Automate backup catalog/KMS permission provisioning.
3. Optimize instance provisioning and network paths.
4. Tune parallel restore or log replay within supported guidance.
5. Add a transaction ledger and reconciliation automation.
6. Re-run the restore drill with a representative dataset.
7. Update runbooks and train on-call responders.

Each action carries its own owner, deadline, dependencies, and acceptance criteria. The parent gap closes only once mandatory actions complete or residual risk is formally accepted by an authorized approver.

### 7.1 Acceptance Criteria Must Be Measurable

Completion criteria should state outcomes rather than activities:

| Weak Description | Stronger Acceptance Criteria |
| --- | --- |
| Add circuit breaker | In the versioned fault scenario, breaker trips at the defined threshold, new requests stay within retry budget, and recovery avoids bursts. |
| Improve backups | Restore drill recovers data to the recorded recovery point, transaction ledger reconciles, and RTO/RPO meet targets. |
| Fix queue | Queue enforces bounded capacity, oldest age triggers alerts, and backlog drains within bounds post-overload. |
| Update runbook | An on-call engineer other than the author executes the drill using the runbook and finishes within the target window. |
| Stabilize test | Test flake rate is measured, failure artifacts are complete, and correctness checks are never quarantined. |

### 7.2 Definition of Done for Reliability Actions

An action may require:

- Changes reviewed and deployed to the target environment.
- Configs, feature flags, and rollback paths documented.
- Corresponding tests executed under agreed workload and fault profiles.
- Metrics, traces, or ledgers proving criteria are satisfied.
- Runbooks, alerts, or dashboards updated where relevant.
- Business or service owner sign-off on the outcome.
- Residual risks and applicability limits explicitly documented.

Never close an action merely because a PR merged or a ticket moved to Done without verification evidence for its acceptance criteria.

## 8. Managing Dependencies and Blockers

Actions can be blocked by other teams, vendors, security reviews, procurement, maintenance windows, or test environments. Track blockers as structured management data:

- Description of what is blocked and why.
- Dependency owner or decision-maker.
- Blocker start date and last update timestamp.
- Impact on deadlines and interim risk exposure.
- Temporary workaround and expiration date.
- Escalation date if unresolved.

Never set an action to "blocked" and forget it. The Accountable Owner continues tracking, updating forecasts, and escalating per policy.

### 8.1 Action Dependency Graphs

For example, a restore drill may depend on:

```text
Backup catalog access
          |
          v
KMS / recovery identity ready
          |
          v
Recovery environment provisioned
          |
          v
Database restore + log replay
          |
          v
Cross-system reconciliation
          |
          v
Business validation and RTO/RPO report
```

If an upstream step slips, downstream steps slip too. Mapping dependencies yields realistic deadlines and exposes critical paths. Independent steps—such as provisioning environments and verifying ledger queries—can run in parallel, but prerequisite gates must never be bypassed.

### 8.2 Escalation

Escalate when:

- A P1/P2 lacks an owner or containment plan.
- A blocker exceeds its agreed resolution window.
- A deadline risks slipping while interim risk exposure grows.
- A dependency owner fails to commit to a plan.
- Accepting residual risk exceeds the service owner's authority.
- New evidence shows a larger impact or blast radius.

Escalations must carry data: gap, impact, deadline, blocker, remediation options, risks of each option, and the exact decision needed. Avoid sending bare "we are blocked" notices.

## 9. Managing Interim Risk and Risk Acceptance

Not every gap can be fixed immediately. While waiting, apply compensating controls to limit exposure.

Examples:

- Missing circuit breaker: lower dependency concurrency limits and enable queue-age alerts.
- Restore exceeds RTO: keep DR capacity warmer or increase drill cadence until optimized.
- Flaky correctness test: retain an independent reconciliation check and run the test in a dedicated owner-monitored job.
- Manual fencing: require dual verification and lock the old write path via policy.

A formal risk acceptance decision must document:

- Specific risk and scope of applicability.
- Reason remediation is deferred.
- Authorized approver.
- Compensating controls and monitoring method.
- Expiration or review date.
- Conditions triggering early re-evaluation.

Risk acceptance is never permanent gap closure. Upon expiration, the team must remediate, renew with formal approval, or escalate risk severity. If operating conditions shift—such as traffic growth or new dependencies—prior acceptances may become invalid.

## 10. Tracking Status, Aging, and Deadlines

A straightforward workflow can look like:

```text
New
  |
  v
Triaged
  |
  v
Assigned
  |
  v
In progress ------> Blocked
  |                    |
  |<-------------------+
  v
Ready for verification
  |
  +---- Fail ----> In progress
  |
  v
Verified
  |
  v
Closed
```

Each state needs a crisp definition. `Verified` means acceptance criteria have passing evidence; `Closed` means the owner/approver accepted results and artifacts are archived. If a leaner workflow omits separate states, the verification step before closure remains mandatory.

### 10.1 Aging and Overdue Tracking

Monitor:

- **Age:** elapsed time from gap creation to now or closure.
- **Time in state:** duration spent in each workflow stage.
- **Overdue:** past deadline without reaching the required state.
- **Blocked age:** continuous duration spent blocked.
- **Reopen count:** how often an action reopened after verification.
- **Risk exposure time:** operational duration elapsed while the gap persisted.

A 2-day-old P1 gap demands different escalation than a 60-day-old P4 gap. Dashboards should filter by priority, critical service, and risk category rather than showing raw ticket totals alone.

### 10.2 WIP Limits and Completion Throughput

Too many concurrent in-flight actions reduce completion rates. Enforce work-in-progress limits per team or work stream, prioritize closing near-complete high-risk items, and avoid spawning duplicate tickets.

Do not game "Done" counts by over-splitting tasks or closing unverified actions. Verification quality matters far more than raw ticket throughput.

## 11. Dashboards and Gap Management Metrics

A reliability action dashboard can track:

| Metric | How to Read It | Management Question |
| --- | --- | --- |
| Open gaps by priority | Count of open P1/P2/P3/P4 gaps | Which critical risks remain exposed? |
| Overdue rate | Overdue actions divided by actions due | Are plans realistic and owners adequately resourced? |
| Median/p90 age | Median and tail backlog age | Are specific gap cohorts being neglected? |
| Time to assign | Elapsed time from triage to owner assignment | Are gaps picked up promptly? |
| Time to verify | From assigned to passing evidence | Is the bottleneck in implementation or verification? |
| Blocked age | Duration actions spend blocked | Which dependencies need escalation? |
| Reopen rate | Share of actions reopened post-verification | Are acceptance criteria or fixes incomplete? |
| Risk acceptances expiring | Count of risk acceptances nearing expiry | Which interim controls need review? |
| Verification coverage | Share of actions linking test/evidence references | Are closures grounded in proof? |
| Repeat incidents/gaps | Similar issues recurring | Did improvements actually address the root mechanism? |

Never use single KPIs to evaluate individuals. These metrics expose bottlenecks in the improvement system and lingering risks—not incentives to rush ticket closures.

## 12. Example: Managing Gaps from a Failover Test

Suppose a database failover test yields:

- Actual RTO is 11 minutes against a 5-minute target.
- 7 confirmed transactions are missing after recovery.
- The runbook requires manual KMS permission granting.
- Replication lag lacks alerts tuned to business thresholds.
- Transaction ledger evidence exists only inside the test runner.

### 12.1 Creating Separate Gaps

| Gap | Illustrative Priority | Appropriate Owner | Acceptance Criteria |
| --- | --- | --- | --- |
| RTO exceeds target due to manual KMS grant | P1/P2 per criticality | DR/Platform Owner | Recovery identity pre-provisioned per policy; new drill meets target RTO. |
| 7 confirmed transactions unreconciled | P1 | Database/Business Service Owner | Every transaction classified and resolved; zero unknowns in ledger. |
| Missing replication lag alert | P2 | Database Observability Owner | Alert fires at approved threshold with a valid runbook. |
| Ledger tied to test runner | P2 | Reliability Test Owner | Ledger stored in independent source with transaction IDs and reconciled post-restore. |

Do not lump all four into one "fix DR" ticket. They involve distinct owners, dependencies, and verification methods. Group them under a parent gap or incident action group instead.

### 12.2 Setting Deadlines and Interim Controls

Before KMS automation finishes, mandate pre-drill verification of recovery identities, an assigned on-call owner, and audited access checklists. Set an expiration date on this interim measure and never treat it as a permanent fix.

For the seven unreconciled transactions, prioritize investigation immediately due to correctness risk—do not wait for RTO tuning before resolving data integrity. Independent actions can run in parallel under one overall coordinating owner.

### 12.3 Closing Verification

After implementation:

1. Re-run the exact scenario version or document any deviations.
2. Measure each RTO phase and confirm total elapsed duration.
3. Reconcile confirmed transactions using the independent ledger.
4. Validate replication lag alerting and runbook execution.
5. Archive logs, metrics, watermarks, and reports.
6. Service owner confirms outcomes; risk approver reviews remaining limitations.

Close only gaps whose acceptance criteria pass. If RTO passes while data reconciliation still leaves unknowns, the data gap remains open.

## 13. Gap and Action Record Template

Use the following structure in an issue tracker or risk register:

```text
Gap ID:
Title:
Source / evidence reference:
Service / environment / release:
Observed condition:
Expected condition (SLI/SLO/RTO/RPO/invariant):
Business and technical impact:
Scope / blast radius:
Confidence: confirmed / suspected / accepted limitation
Priority and rationale:

Accountable owner:
Implementer(s):
Test / verification owner:
Dependency owner(s):
Risk approver (if needed):

Containment action:
Implementation action:
Acceptance criteria:
Verification scenario / evidence:
Dependencies / blockers:
Implementation due:
Verification due:
Risk review / expiry date:
Status:
Last update:
Decision log:
```

Child actions can use a tailored record linked back to the parent gap. Never store secrets, tokens, or sensitive payloads; use IDs and access-controlled references.

## 14. Review Meetings and Update Cadence

Gap reviews should focus on decisions and risks rather than reading task lists aloud.

A review agenda can cover:

1. New P1/P2 items and changes in impact.
2. Gaps missing owners or deadlines.
3. Overdue actions and blockers needing escalation.
4. Expiring risk acceptances.
5. Actions awaiting verification or reopened.
6. New incidents/tests uncovering duplicates or new gaps.
7. Decisions requiring service owner or risk approver sign-off.

Review frequency matches criticality and rate of change. P1s may require daily tracking during incident windows; P3/P4 backlogs fit sprint or periodic reliability reviews. Avoid forcing one cadence across every tier.

Owners update records whenever meaningful changes occur: progress, blockers, revised forecasts, fresh evidence, or risk decisions. A ticket sitting "in progress" for weeks with zero notes tells stakeholders nothing.

## 15. Common Pitfalls in Gap Management

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Assigning a team instead of a person | Nobody feels ultimately accountable. | Designate one Accountable Owner plus contributors. |
| Overly vague descriptions | Impossible to estimate, implement, or verify. | Capture observed/expected conditions, impact, and evidence. |
| Marking every deadline ASAP | Blurs urgency and ruins capacity forecasting. | Prioritize by risk; separate containment/implementation/verification due dates. |
| Closing on PR merge alone | Unproven reliability improvement. | Require tests, metrics, ledgers, or drills passing acceptance criteria. |
| Ignoring dependencies and blockers | Deadlines slip without escalation. | Track dependency owners, blocked age, and escalation dates. |
| Open-ended risk acceptances | Temporary workarounds become permanent. | Record approver, compensating controls, and expiry/review dates. |
| Bundling unrelated issues in one ticket | Unclear ownership and verification per issue. | Split actions by outcome and link to a parent gap. |
| Pushing deadlines silently without history | Masks slippage and prior commitments. | Preserve old/new dates, rationale, and approvers. |
| Measuring success by closed ticket counts | Encourages hasty closures leaving risk intact. | Track verification coverage, reopen rates, and repeat incidents. |
| Failing to revisit after workload/SLO changes | Stale priorities or invalid risk acceptances. | Re-evaluate whenever context and exposure shift. |

## 16. Pre-Closure Checklist for Reliability Gaps

- [ ] Gap states concrete observed/expected conditions and impact.
- [ ] Discovery source and evidence are traceable.
- [ ] Priority reflects risk/exposure, not effort alone.
- [ ] Single Accountable Owner and supporting roles are clear.
- [ ] Implementation and verification deadlines are justified.
- [ ] Dependencies, blockers, and escalations are actively managed.
- [ ] Interim controls have owners and expiration dates where needed.
- [ ] Acceptance criteria are measurable and tied to relevant SLIs/SLOs/RTO/RPO/invariants.
- [ ] Changes are deployed across the target scope.
- [ ] Reliability tests or independent measurements verify outcomes.
- [ ] Artifacts, metrics, logs, traces, or ledgers are saved and linked.
- [ ] Zero unresolved unknown transactions or overlooked critical risks remain.
- [ ] Risk approver has signed off on any residual limitations.
- [ ] Parent gaps and linked actions are updated consistently.
- [ ] Next review date is set if any risk remains temporarily accepted.

## Conclusion

Reliability gap management turns findings from tests, incidents, and operations into actions with explicit owners, deadlines, dependencies, and completion criteria. Prioritize by impact and exposure, assign one accountable owner, separate containment from permanent fixes and verification, and track aging, blockers, and risk acceptances. A gap should close only when evidence proves system behavior meets objectives or residual risk is formally accepted within a bounded scope and timeframe.
