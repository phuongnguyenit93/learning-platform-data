# Setting Go/No-Go Criteria Before Decision Time

Before bringing a service into production, project teams often have to answer many questions at once: is ownership clear, are SLI/SLOs measurable, does capacity meet expected load, do alerts reach the right person, are runbooks executable, is access secure, and has recovery been rehearsed? If these questions are discussed only during the final meeting, decisions are easily swayed by deadline pressure, subjective impressions, or a few favorable pieces of evidence.

Go/no-go is a structured decision on whether to proceed with a critical step, grounded in pre-agreed criteria and verifiable evidence. In operational readiness, the decision may apply to starting a production rollout, expanding traffic, enabling a capability, handing over to operations, or exiting a recovery phase. "Go" means mandatory conditions are met and remaining risk lies within what an authorized party accepts. "No-go" means a blocking condition is unmet, evidence is insufficient, or risk exceeds allowable limits; the team must stop, narrow scope, or remediate before re-evaluating.

In DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, go/no-go bridges readiness records and deployment/handoff action. The module covers assessing pre-production operational readiness—from ownership, SLI/SLOs, and system capacity to alerting, runbooks, and incident response. Therefore, decision criteria must span technical, data, security, operational, human, and business-impact dimensions. Operational Readiness Review (ORR) supplies evidence; authorized decision makers use that evidence to decide to proceed, proceed conditionally, defer, or halt.

## 1. Purpose and Scope of the Go/No-Go Decision

### 1.1. Go/No-Go Is a Decision at a Specific Gate

A decision is meaningful only when stating which step is under review. Examples:

- Authorizing production deployment start.
- Authorizing canary traffic up to 1% of users.
- Authorizing traffic expansion from 10% to 50%.
- Authorizing enabling data writes or a new business function.
- Authorizing ownership handoff from development to operations.
- Authorizing failover or failback during an incident.
- Authorizing exiting degraded mode and returning to normal operation.

A "Go" for canary does not automatically authorize 100% traffic. Each gate requires its own scope, criteria, and decision maker. When conditions change between phases, re-evaluate.

### 1.2. Separating Technical Assessment from Risk Acceptance

Engineering teams verify system state and supply evidence. Service owners and business owners confirm business impact, degraded-mode tolerance, and exceptions. Security, data, platform, or compliance owners confirm requirements within their domains. The final approver carries decision accountability per organizationally delegated authority.

Someone can recommend Go without holding authority to accept every risk. For example, a technical lead can confirm an alert is not yet active, yet only an individual authorized by policy may accept the corresponding operational risk; a security or data risk may require separate security/data owner approval.

### 1.3. Decisions Must Be Bound by Scope and Time

State clearly which service, version, environment, region, tenant, traffic cohort, and timeframe the decision covers. A Go may expire or become invalid when:

- Artifacts or configurations change.
- Traffic/tenant/region scope grows beyond approved bounds.
- Dependencies or providers alter contracts.
- A new finding changes risk levels.
- SLI/SLOs or capacity baselines cease to hold.
- Essential on-call personnel, approvers, or owners become unavailable.
- The deployment window closes or environmental conditions shift.

Past decisions are not perpetual licenses. If input conditions no longer match those at assessment time, re-evaluate.

### 1.4. Go/No-Go Is Not a Single Composite Score

A checklist might show 95% Pass yet still not be ready if the remaining item is unrestorable backups, no accountable owner, or misconfigured production permissions. Do not sum all items into a percentage and substitute that figure for risk assessment.

Distinguish mandatory conditions, bounded conditional items, and improvement items. Blocking conditions must be evaluated individually—never offset by high scores in other areas.

## 2. Defining Criteria Before Decision Time

### 2.1. Start from Service Objectives and Criticality

Go/no-go criteria depend on the service's criticality and business journeys. Identify:

- Critical business journeys and completion conditions.
- Affected user groups, tenants, regions, and data.
- SLI/SLOs, error budgets, and minimum quality floors.
- RTO/RPO and recovery objectives.
- Internal/external dependencies and failure domains.
- Security, privacy, contractual, and compliance obligations.
- Support levels, on-call schedules, and escalation capabilities.

An internal service used solely for end-of-day reporting may tolerate different degraded modes than a payment or authentication system. Both still require owners, observability, and failure-handling procedures commensurate with their impact.

### 2.2. Turning Requirements into Verifiable Conditions

Each criterion should state the target state and how to prove it. Examples:

| Vague Question | Verifiable Criterion |
|---|---|
| Is monitoring ready? | Dashboard shows fresh data; test alerts are received by primary/secondary; runbook links and owner exist |
| Are backups ready? | Restore exercise completed; actual recovery point and duration meet targets; data invariants pass |
| Is capacity sufficient? | Load tests or capacity evidence prove target load and headroom under dependency degradation |
| Is ownership clear? | Service owner, primary/secondary on-call, escalation, and backups are recorded in the service record |
| Is security ready? | Access reviews, secret handling, threat findings, and mandatory approvals are complete |
| Can we roll back? | Rollback/roll-forward rehearsed on compatible artifacts/schemas and meets post-change criteria |

Avoid vague criteria such as "adequate monitoring," "security is fine," or "good runbook." Reviewers must know which source to open, which fields to inspect, and what passes.

### 2.3. Writing Observable, Reproducible Criteria

A sound criterion typically specifies:

- **Condition:** required state or outcome.
- **Scope:** relevant service/version/region/tenant or journey.
- **Threshold:** quantitative value or explicit rule.
- **Source:** dashboard, test report, access record, runbook, or approval.
- **Timing:** when evidence was generated and until when it remains valid.
- **Owner:** provider and verifier.
- **Failure action:** stop, fix, narrow scope, or escalate.

Example: "In the latest failover drill, the critical order journey completed in region-b within the service-owner-approved RTO; zero unclassified mismatches; on-call responders can open dashboards and runbooks." This is clearer than "DR is ready."

### 2.4. Defining Acceptable Evidence Sources

Prefer evidence from systems with clear provenance and timestamps: monitoring platforms, CI/CD, access audits, backup/restore reports, incident records, change management, contract tests, and owner confirmations. Record references, queries/filters, time ranges, and versions where needed.

Screenshots can help but are not always sufficient. If a screenshot omits time range, environment, or metric definitions, reviewers cannot verify it. For high-risk decisions, use re-queryable sources or reports with provenance.

## 3. Classifying Criteria: Blocker, Conditional, and Improvement

### 3.1. Mandatory Blockers

A mandatory blocker is an unmet condition preventing progression for the scoped gate unless policy provides an explicit exception mechanism approved by proper authority. Examples:

- No service owner or accountable incident responder.
- No alert delivery path for a critical service.
- Unable to establish authoritative source-of-truth data or risk of data loss exceeding RPO.
- Exposed secrets/credentials or excessive production permissions.
- Critical business journey fails with no approved degraded mode.
- No recovery/rollback plan suitable for high-risk changes.
- Critical security finding unaddressed or unaccepted per policy.
- Insufficient evidence to confirm a mandatory requirement.

Do not downgrade a blocker to "minor" merely to keep a release date. If a mandatory criterion is unmet, record No-go for the affected scope and state conditions for re-evaluation.

### 3.2. Bounded Conditional Items

A finding may be accepted temporarily if impact is understood, bounds are clear, and compensating controls, an owner, and a deadline exist. Examples:

- A secondary dashboard lacks long-term historical charts while primary SLI dashboards and essential alerts work.
- A non-critical feature runs in time-bound degraded mode with clear communication.
- A reference document needs updates while critical-path response runbooks are verified.
- An early-warning alert is unoptimized, yet paging for user-impacting incidents passed testing.

Conditional Go applies only when findings violate no mandatory policies or criteria. Define permitted scope, time limits, stop triggers, and closure conditions.

### 3.3. Non-Blocking Improvements

Improvements are worthwhile work that does not materially impair safe operations within the decision scope—for example, polishing dashboard layouts, adding secondary trend charts, or automating a report that currently has a reliable manual procedure.

Do not use the improvement label to dodge an unassessed risk. If missing evidence prevents determining impact, classify as Inconclusive or Blocked until more information is gathered.

### 3.4. Inconclusive — Insufficient Evidence

Inconclusive means pass or fail cannot yet be determined because evidence is missing, stale, out-of-scope, or unreliable. Examples: a backup success report exists without a restore test; a dashboard exists with stale data; a role list exists without checking effective permissions.

For critical criteria, Inconclusive generally must be treated like a blocker until proper evidence is supplied. Never default "no errors seen" to Pass.

### 3.5. Classification Matrix

| Status | Meaning | Typical Decision |
|---|---|---|
| Pass | Criterion met with valid evidence | May proceed to evaluate remaining criteria |
| Fail/Blocker | Mandatory condition unmet | No-go for affected scope |
| Conditional | Bounded risk, compensating controls, and valid approval exist | Conditional Go within documented scope/time limit |
| Improvement | Non-blocking to readiness; can be handled later | Go if other mandatory conditions pass |
| Inconclusive | Evidence insufficient or unreliable | Supply evidence; do not assume Pass |
| Not applicable | Does not apply with verifiable rationale | Reviewer confirms rationale and scope |

## 4. Building Readiness Gates by Domain

### 4.1. Ownership and Support

Conditions to verify:

- Service owner and backup are identified.
- Owning teams for every critical dependency are clear.
- Primary/secondary on-call rotations and escalations operate.
- Responders hold required permissions, devices, and tools.
- Handoff, incident commander, and communications lead procedures are defined.
- Support/customer communications owners know how to receive and route issues.

If a service lacks after-hours coverage, define committed support windows and mitigations before deciding.

### 4.2. SLI/SLOs and Business Journeys

Verify:

- SLIs reflect user-facing journeys with clear definitions/data sources.
- SLOs, error budgets, and alert thresholds are owner-approved.
- Dashboards show fresh data for the right service/environment and have owners.
- Alerts are tested and reach the right recipients.
- Critical journeys complete with valid business invariants.
- Degraded modes have bounds, notifications, and exit conditions.

An API returning HTTP 200 is insufficient proof of journey completion if asynchronous steps or provider side effects remain pending.

### 4.3. Architecture, Dependencies, and Capacity

Verify:

- Architecture/dependency maps reflect real topology.
- Failure domains, single points of failure, and external dependencies are assessed.
- Timeouts, retries, circuit breakers, bulkheads, and rate limits fit.
- Load/capacity evidence meets expected traffic and headroom.
- Quotas, storage growth, connection pools, and backlog capacity are accounted for.
- Tested degraded modes or dependency fallbacks exist.

If capacity holds only under ideal conditions and breaks when one dependency slows down, decisions must consider narrowing scope or capping traffic.

### 4.4. Security and Access Control

Verify:

- Identities, MFA, least privilege, and JIT access.
- Secrets/certificates managed with rotation and expiry monitoring.
- Admin/production permissions reviewed and audited.
- Security findings resolved or accepted per authority.
- Logging/redaction and evidence handling do not expose sensitive data.
- Break-glass has triggers, scope, audits, and post-use reviews.

Risks affecting confidentiality, integrity, or compliance normally require dedicated domain-owner confirmation rather than service-team self-approval alone.

### 4.5. Data, Backup, and Recovery

Verify:

- Source of truth, data ownership, and retention are clear.
- Backups/PITR are restorable; actual RPO is measured.
- Restore/failover preserves business invariants and includes reconciliation.
- RTO is measured at the journey level where needed.
- Queue replay, idempotency, and unknown outcomes have procedures.
- Rollback/roll-forward is schema- and data-compatible.

Green backup jobs without a restore test are insufficient evidence for recovery criteria.

### 4.6. Incidents, Runbooks, and Observability

Verify:

- Runbooks include owner, version, triggers, steps, stop conditions, and escalation.
- Responders other than the author can execute them in tabletop drills.
- Alerts define severity, recipients, acknowledgments, and escalation.
- Incident roles, decision logs, communications, and handoffs are clear.
- Dashboards/logs/traces have accessible permissions and fresh data.
- Common failures and dependency outages have been rehearsed.

### 4.7. Release, Rollback, and Change Management

Verify:

- Artifact/version and release provenance are identifiable.
- Deployment strategy and canary criteria are clear.
- Rollback/roll-forward is rehearsed with schema/data compatibility.
- Change records, approvals, maintenance windows, and stop conditions are ready.
- Assigned monitors observe rollout and hold stop authority.
- Post-deploy validation and traffic ramping have criteria.

## 5. Defining Thresholds and Stop Conditions

### 5.1. Using Quantitative Thresholds Where Possible

Thresholds must derive from SLOs, baselines, capacity, and business impact. Illustrative examples:

- Critical-journey error rate remains below agreed thresholds during canary windows.
- p95/p99 latency meets targets at expected load.
- Queue oldest age does not exceed business deadlines.
- Replication lag stays within RPO limits.
- Zero unclassified data mismatches after recovery exercises.
- Alert acknowledgment and escalation meet target times.

Do not apply one universal number across all services. Record queries, aggregation windows, denominators, cohorts, and metric sources so reviewers can reproduce them.

### 5.2. Combining Quantitative Thresholds with Qualitative Conditions

Some conditions cannot be reduced to numbers: whether owners understand responsibilities, whether runbooks are executable, whether approvals are valid, or whether degraded modes preserve business invariants. Use tabletops, peer reviews, and owner confirmations; record verifiers and evidence.

### 5.3. Stop Conditions During Rollout

Before starting, define when to pause or roll back:

- Canary errors/latency exceed thresholds within observation windows.
- Critical-journey completion drops or business invariants break.
- Saturation, database locks, or dependency throttling exceed limits.
- Security alerts or out-of-scope permissions appear.
- Data mismatches, duplicate side effects, or abnormal replication lag spikes occur.
- Monitoring loses sufficient data to decide.

Stop conditions must link to actions: pause rollout, disable feature flags, hold current traffic, roll back, or declare an incident. State clearly who holds command authority and who executes.

### 5.4. Stop Conditions During Recovery/Failover

Failover must halt if fencing, source of truth, or writer ownership cannot be proven; replication lag exceeds RPO; the standby region lacks capacity; or business validation fails. In some cases, staying in read-only/degraded mode is safer than pressing ahead with conversion.

## 6. Evaluating Evidence Quality and Freshness

### 6.1. Evidence Must Match Scope

A staging load test does not automatically prove production capacity if configurations, datasets, traffic mixes, and dependencies differ substantially. Record environments, versions, regions, workload profiles, and extrapolation limits.

### 6.2. Evidence Must Remain Valid

Check when evidence was produced and what changed afterward. Stale access reviews may not reflect current rights; old restore reports may not apply after migrations; old dashboard screenshots do not prove alerts work today.

Set freshness windows by evidence type and risk level. Without a preset rule, reviewers must justify why evidence still represents the current state.

### 6.3. Evidence Must Have Provenance

Each item should have an evidence ID/link, source system, timestamp, owner, scope, query/filter or method, and result. For key artifacts, record versions/checksums or release IDs to tie precisely to what is being assessed.

### 6.4. Missing or Conflicting Evidence

If two sources disagree, determine the source of truth, timestamps, and scope of each. For instance, a dashboard shows an alert resolved while the incident record remains open; a deploy console shows a new version while runtime inventory retains old instances. Never cherry-pick the favorable source without investigating.

If conflicts remain unresolved, mark Inconclusive or Blocked based on severity and require owners to supply evidence.

### 6.5. Protecting Data in Evidence

Collect only data needed to prove the criterion. Redact secrets, tokens, customer identifiers, and unnecessary payloads. Store evidence in repositories with access control, retention, and audits. Shared links must specify recipients and expiries; never send raw production data over unapproved channels.

## 7. Go/No-Go Decision Workflow

### Step 1: Identify Gate and Scope

State clearly what is being decided: deploy, expand traffic, hand over ownership, fail over, or exit degraded mode. Record service/version/region/tenant and scope limits.

### Step 2: Lock Criteria Before Review

Service owners, operations, security, data, and business owners agree on mandatory criteria, conditional criteria, thresholds, evidence sources, and approval rights. Never change criteria after seeing results merely to justify a Go.

### Step 3: Gather and Verify Evidence

Each owner supplies evidence with source, timestamp, scope, and status. Reviewers verify directly or reproduce where needed. Mark Pass, Fail/Blocker, Conditional, Improvement, Inconclusive, or Not applicable.

### Step 4: Assess Residual Risk

For each finding, record likelihood, impact, blast radius, detectability, mitigation, owner, and deadline. Separate technical, data, security, operational, and business risks. Never substitute risk scores for mandatory policy requirements.

### Step 5: Evaluate Options

Options may include:

- Go for full scope.
- Conditional Go with bounded scope/traffic/features.
- Defer to remediate and re-review.
- No-go until blockers are resolved.
- Phase the release or enable capabilities incrementally.
- Accept a specific risk via exception process if policy allows.

### Step 6: Authorized Decision Maker Decides

Approvers review evidence, blockers, exceptions, owners, and conditions. Domain owners confirm items within their remit. Record decision maker, timestamp, rationale, and scope.

### Step 7: Communicate Decision

Broadcast decisions to release teams, operations/on-call, support, stakeholders, and relevant groups. State clearly what is permitted, what is prohibited, limits, expiry times, and re-evaluation triggers.

### Step 8: Track Conditions Post-Go

For Conditional Go or phased rollouts, track triggers, deadlines, SLI/SLOs, owners, and closure evidence. If conditions are breached, halt expansion or execute predefined actions.

## 8. Decision Matrix

| Overall Status | Conditions | Action |
|---|---|---|
| Go | All mandatory criteria Pass; residual risk within bounds; owners/approvals/evidence complete | Proceed within approved scope and monitor guardrails |
| Conditional Go | Mandatory criteria met; bounded exceptions have valid mitigations, owners, deadlines, and approvals | Proceed within scope/time limits; do not self-expand |
| Defer | No confirmed blocker, yet evidence or a condition needs more time | Postpone gate, gather evidence/fix, then re-review |
| No-go | Blocker exists, risk exceeds bounds, policy violated, or no acceptable recovery path | Halt scope; remediate and convene new decision |
| Inconclusive | Evidence conflicting/missing to the point of being unassessable | Do not treat as Go; clarify sources and re-evaluate |

### 8.1. Conditional Go Requires Clear Bounds

A conditional decision must record:

- Accepted findings/risks.
- Permitted scope (cohort, feature, region, or traffic percentage).
- Compensating controls and guardrails.
- Accountable remediation owner.
- Deadline or expiration timestamp.
- Metrics/triggers forcing pause, rollback, or shift to No-go.
- Approver and authority basis.
- How finding closure is verified.

Never use "monitor more closely" as mitigation without metrics, owners, cadence, and action triggers.

### 8.2. No-Go Requires a Path Back to Decision

No-go is not project termination. Specify blockers, needed evidence, owners, target timelines, dependencies, and criteria to reopen review. Once blockers are handled, re-verify both affected criteria and impacted assumptions.

### 8.3. Not Applicable Requires Rationale

N/A is valid only with architecture/scope justification. For instance, database backups may be N/A for a stateless service storing no data, yet evidence must confirm no state needs recovery and dependency states were examined. Reviewers must accept the rationale.

## 9. Authority, Exceptions, and Risk Acceptance

### 9.1. Owned and Time-Bound Risk Acceptance

Risk acceptance must record:

- Risk description and cause.
- Affected assets, journeys, and users.
- Likelihood/impact and blast radius.
- Existing controls and remaining risk.
- Mitigation plan, triggers, and deadline.
- Accountable person and authorized acceptor.
- Expiration date or re-review trigger.

Risks without owners or review dates easily become permanent exceptions.

### 9.2. Do Not Accept Against Policy

Certain requirements cannot be waived—such as legal controls, mandatory security controls, or data safety rules. Go/no-go approvers cannot unilaterally override policy outside their authority. When conflicts arise, escalate to authorized decision roles or halt deployment.

### 9.3. Emergency Exceptions

During incidents, acting before completing standard workflows may be necessary if policy permits. Record triggers, incident ID, activator, scope, permission expiry, compensating controls, and post-use reviews. Emergency exceptions must never become routine release practice.

### 9.4. Handling Disagreements

If the service team claims readiness while security/data/operations owners object, record disputed evidence and criteria. Decision makers must establish authority, policy, and impact. Never settle disputes by voting or pulling rank when mandatory criteria fail.

## 10. Go/No-Go Across Rollout Phases

### 10.1. Pre-Production Readiness Gate

Before entering production, check mandatory readiness: ownership, access, observability, runbooks, capacity, security, backup/recovery, and support coverage. This gate authorizes starting initial rollout scope.

### 10.2. Canary Gate

After opening a small cohort, observe error rates, latency, saturation, dependencies, business journey completion, and security signals. Expand only when metrics pass over a representative window with no new blockers.

### 10.3. Progressive Traffic Gates

At each traffic tier, re-evaluate:

- Actual load vs. capacity and quotas.
- SLI/SLOs, error budget burn, and latency distributions.
- Queues/backlogs and downstream saturation.
- Error distribution across regions, tenants, and cohorts.
- Support tickets, customer impact, and incident signals.
- On-call handling capacity and escalation.

Do not automatically expand simply because the first canary succeeded if the next cohort has different load or data traits.

### 10.4. Full Rollout and Handoff Gate

Before completing rollout/handoff, verify full scope is served, conditional findings are closed or within bounds, runbooks and ownership are transferred, dashboards/alerts have owners, and support knows current status. Record clearly who owns post-release operations.

### 10.5. Re-Evaluation Triggers

Re-evaluate if rollout overruns approved windows, artifacts/configs change, SLIs breach thresholds, new incidents arise, dependencies/providers change, or accountable individuals become unavailable. Re-evaluation may focus on affected criteria yet must record rationale.

## 11. Example: Go/No-Go Decision for Order API

Suppose Order API is preparing to open production traffic. The service spans two regions, a database, a message broker, and a payment provider. Critical journeys cover order creation, inventory reservation, payment state resolution, and fulfillment event emission.

### 11.1. Initial Evidence

| Area | Result | Notes |
|---|---|---|
| Ownership/on-call | Pass | Service owner, primary/secondary, and tested escalation exist |
| SLI/SLO | Pass | Journey completion and latency have dashboards; alerts have recipients |
| Capacity | Pass with limits | Load test met target load, but region-b headroom is tighter than planned |
| Security/access | Pass | Least privilege, MFA, and JIT reviewed |
| Backup/restore | Pass | Restore test met RPO; business invariants reconciled |
| Failover | Conditional | Traffic failover tested; backlog drain needs more time under high load |
| Runbook | Pass | On-call responder other than author ran tabletop |
| Payment dependency | Pass with guardrails | Timeouts, idempotency, circuit breakers, and unknown outcomes tested |

### 11.2. Determining the Decision

Do not conclude Go for full traffic solely from Pass items. Region-b headroom and backlog drain are risks requiring scoped evaluation. If business owners accept, Conditional Go may be proposed for canary and limited traffic, capping maximum share below verified capacity, tracking queue age and journey completion, and completing load/recovery tests before expansion.

If policy mandates failover capacity meet minimum floors prior to production, this is a blocker and the decision must be No-go until new evidence arrives. Risk acceptance must not override a mandatory condition.

### 11.3. Conditional Go Conditions

- Open canary only in tested regions/cohorts.
- Do not increase traffic beyond confirmed capacity ceilings.
- Continuously monitor queue oldest age, payment unknown outcomes, and journey completion.
- Keep platform and service responders on-call throughout the window.
- Pause rollout if queue age or saturation breaches thresholds.
- Complete recovery exercise at target load before expanding.
- Conditional approval expires at the recorded timestamp; must re-review before the next phase.

### 11.4. Recording the Decision

Minutes record decision maker, owners, scope, evidence IDs, accepted findings, guardrails, deadlines, and No-go triggers. Once recovery tests pass and backlog drain is proven, convene the next gate to expand traffic. This illustrates how the same service can receive Go for one phase and No-go for another depending on scope and evidence.

## 12. Example Decision Record and Readiness Matrix

### 12.1. Example Decision Record

```yaml
readiness_decision:
  decision_id: <decision-id>
  service: <service-name>
  gate: <pre-production-canary-progressive-rollout-handoff>
  scope:
    version: <artifact-or-release-version>
    environment: production
    regions: <approved-regions>
    traffic_or_cohort: <approved-scope>
  decided_at: <timestamp-with-timezone>
  expires_at: <timestamp-or-review-trigger>
  status: <go-conditional-go-defer-no-go-inconclusive>
  decision_owner: <authorized-role>
  consulted_owners:
    - <service-operations-security-data-business>
  criteria:
    - id: <criterion-id>
      status: <pass-blocker-conditional-improvement-inconclusive-na>
      evidence: <evidence-reference>
      owner: <criterion-owner>
  accepted_risks:
    - risk: <risk-description>
      impact: <impact-and-blast-radius>
      mitigation: <guardrail-or-control>
      owner: <risk-owner>
      due_date: <date>
      approver: <authorized-approver>
  constraints:
    - <scope-or-traffic-limit>
  stop_conditions:
    - <measurable-trigger-and-action>
  next_review:
    trigger: <date-or-event>
    owner: <review-owner>
```

### 12.2. Example Readiness Matrix

| ID | Domain | Criterion | Status | Evidence | Owner | Blocker/Action |
|---|---|---|---|---|---|---|
| OR-01 | Ownership | Service owner and on-call coverage confirmed | Pass/Fail | Link/ID | Service owner | Action if unmet |
| OR-02 | SLI/SLO | Journey SLIs and alerts have recipients | Pass/Fail | Dashboard/test | SRE/Operations | Action if unmet |
| OR-03 | Capacity | Target load and headroom proven | Pass/Conditional | Load report | Platform owner | Traffic cap |
| OR-04 | Security | Access, secrets, and findings meet policy | Pass/Blocker | Access review | Security owner | No-go if violated |
| OR-05 | Recovery | Restore/failover meets RTO/RPO and invariants | Pass/Blocker | Exercise report | Data/Platform owner | Remediate before Go |
| OR-06 | Incident | Alerts, runbooks, roles, and escalation tested | Pass/Fail | Tabletop record | Operations owner | Action/No-go |

Templates must be tailored to organizational criticality and policy. Never populate Pass if evidence has not been verified.

## 13. Evidence for Operational Readiness Review

| Item | Evidence to Prepare | How to Verify |
|---|---|---|
| Decision scope | Gate, version, region, cohort, traffic, and expiry | Participants understand exactly what the decision permits |
| Criteria | Mandatory/conditional/improvement criteria and thresholds | Review criteria before inspecting results |
| Ownership | Service, operations, security, data, and business owners | Confirm authorized individuals and backups |
| SLI/SLO | Journey metrics, dashboards, alerts, and error budgets | Check queries, time ranges, and test notifications |
| Capacity/dependency | Load reports, quotas, dependency maps, and failure tests | Compare projected load to headroom and degraded modes |
| Security/data | Access reviews, secret controls, data integrity, and policy findings | Domain owners confirm evidence |
| Recovery/release | Rollback, restore, failover/failback, and RTO/RPO exercises | Check actual results and compatibility |
| Incident/runbook | Roles, paging, escalation, runbooks, and tabletops | Responder other than author runs scenario |
| Risk acceptance | Risk owner, impact, mitigation, approver, and expiry | Verify authority and closure conditions |
| Decision record | Status, rationale, constraints, stop conditions, and next review | Reconstruct why the decision was made |
| Follow-up | Action items, owners, due dates, and acceptance criteria | Verify progress and closure evidence |

### 13.1. Readiness Criteria

The go/no-go process can be considered ready when:

- Gate, scope, and decision timing are predefined.
- Mandatory, conditional, improvement, and N/A criteria are clearly categorized.
- Each criterion has thresholds/acceptance conditions and evidence sources.
- Evidence is in-scope, valid, has provenance, and is protected.
- Blockers are not offset by composite scores or deadline pressure.
- Decision makers hold authority and domain owners were consulted.
- Conditional Go specifies scope, mitigation, owner, expiry, and stop triggers.
- No-go specifies remediation paths and criteria to reopen review.
- Rollouts have dedicated gates for canary, progressive traffic, and handoff.
- Decisions are documented, communicated, and auditable.
- Re-evaluation triggers exist when artifacts, configs, dependencies, or risks change.
- Action items are tracked until closure evidence exists.

If decisions cannot be traced back to criteria and evidence, the go/no-go package is insufficient to support accountable handoff.

## 14. Go/No-Go Meeting Checklist

### Pre-Meeting

- [ ] Gate, scope, version, and decision required are clear.
- [ ] Mandatory/conditional criteria are locked beforehand.
- [ ] Evidence is distributed ahead of time with owners and timestamps.
- [ ] Blockers, Inconclusive items, and risk acceptances are listed.
- [ ] Proper authorities and domain owners attend.
- [ ] No-go/deferral options and remediation owners exist.

### During Meeting

- [ ] Confirm current scope and assumptions.
- [ ] Review each blocker and relevant evidence.
- [ ] Verify data, security, and business impact risks.
- [ ] Review canary/traffic limits and stop triggers.
- [ ] Distinguish facts, assumptions, and risk acceptances.
- [ ] Record rationale and unresolved disagreements.
- [ ] Authorized party announces clear decision.

### Post-Meeting

- [ ] Decision record includes status, scope, approver, and timestamp.
- [ ] Conditional constraints/expiries are communicated to implementers.
- [ ] No-go findings have owners, deadlines, and needed evidence.
- [ ] Action items are tracked with closure criteria.
- [ ] Rollout/on-call/support receive appropriate instructions.
- [ ] Triggers and owner exist for the next evaluation.

## 15. Common Mistakes

**Setting criteria after seeing results.** Creates confirmation bias and rationalizes desired outcomes. Lock mandatory criteria and thresholds before reviewing evidence.

**Using overall Pass rate to ignore blockers.** A security flaw or unrestorable backup cannot be offset by completed documentation items. Assess blockers individually.

**Treating missing evidence as Pass.** No alert events or restore reports do not prove the system works. Classify Inconclusive and add verification.

**Conditional Go with no time limit.** Exceptions turn into permanent states. Record expiry, owner, guardrails, and stop triggers.

**Failing to bound Go scope.** Successful canaries get mistaken for permission to open 100% traffic. Specify cohorts, regions, features, and traffic ceilings.

**Proposers accepting all risks unilaterally.** Decisions may exceed authority or bypass domain owners. Apply policy-compliant authority matrices and approvals.

**Substituting risk scores for policy.** Low risk scores do not permit skipping mandatory controls. Distinguish risk acceptance from compliance/security gates.

**Reviewing docs without live checks.** Runbooks, alerts, and backups may exist on paper yet fail in practice. Require drills or reproduced evidence.

**Failing to re-evaluate when conditions change.** Artifact, config, dependency, or traffic changes invalidate old decisions. Set re-evaluation triggers.

**No-go without a remediation path.** Teams do not know what is needed to reopen decisions. Attach blockers to owners, deadlines, and acceptance evidence.

**Not communicating decisions to operations.** Release teams may keep opening traffic despite unmet conditions. Publish scope, restrictions, and stop conditions to the right people.

## 16. Maintaining Decision Discipline Across the Service Lifecycle

Go/no-go is not a one-time event before launch day. Services may need fresh decisions when opening new regions, changing databases, switching providers, growing traffic, enabling sensitive features, changing ownership, or exiting degraded mode. Every change can alter criticality, dependencies, capacity, recovery paths, and risk. Service owners must maintain criteria sets and re-evaluation triggers across the lifecycle.

After every release or incident, review which criteria predicted issues accurately, which were too broad, which evidence went stale, and which blockers surfaced late. If Conditional Go frequently drags on, improve processes or system design instead of endlessly extending exceptions. Track finding closure times, rollback counts, decision reversals, and reworked evidence rates to locate weaknesses in the readiness process.

Store decision records alongside release/change/incident records so reasoning remains reconstructible. Preserve criteria versions, evidence references, participants, rationale, risk acceptances, and scopes. When policies or SLOs change, update templates and guidance; never let multiple teams use differing Pass/Blocker definitions for the same service tier.

The service owner holds overall readiness accountability; operations/SRE confirms on-call and recovery capability; platform owners confirm capacity/infrastructure; security/data owners confirm controls in their domains; business owners accept impacts and degraded modes; release/change owners execute within approved scope; authorized parties make final decisions per policy. Every role needs backups and escalation paths.

A reliable go/no-go decision must answer three questions: what action is authorized within what scope, what evidence proves conditions are met, and who is accountable if conditions change. When criteria are set upfront, blockers are evaluated independently, exceptions are bounded, and decisions are recorded, teams can deploy or halt on time based on evidence rather than schedule pressure.
