# Execute Mitigation with Stop Conditions and a Rollback Plan

> **Chapter:** Hands-on Exercises  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Objective:** Plan, simulate, and verify a tightly bounded mitigation action. Learners must define preconditions, authority, monitoring signals, stop thresholds, rollback procedures, business side effects requiring reconciliation, and evidence proving the service has recovered.

This exercise uses the fictional ticketing platform **Northstar Tickets**. A mitigation change is applied in a controlled sandbox or tabletop setting to reduce checkout timeouts. Learners plan before making changes, monitor each gate, halt when safety conditions no longer hold, and execute rollback or compensation per the approved plan.

**Boundary:** This exercise does not require modifying production. Never run commands, toggle feature flags, shift traffic, restart services, or replay transactions on live systems. Without an isolated sandbox and test data, run the entire exercise as a tabletop.

## 1. Learning Outcomes

After this exercise, you will be able to:

1. Distinguish mitigation, containment, rollback, compensation, and recovery.
2. Capture a baseline of user impact, SLIs, capacity, dependencies, and data state before acting.
3. Define preconditions, scope, authority, and accountable owners.
4. Select a mitigation that is narrowly scoped, observable, and reversible.
5. Write quantitative or qualitative stop conditions clear enough to be applied consistently.
6. Monitor impact during mitigation and stop immediately when guardrails breach.
7. Distinguish technical rollback from compensation for business side effects.
8. Check compatibility, data migrations, idempotency, and in-flight transactions before rolling back.
9. Verify recovery using appropriate technical, business, data, and security signals.
10. Handle cases where rollback is unavailable or fails to restore service.
11. Maintain decision logs, action owners, evidence, and residual risk records.
12. Rehearse continue, pause, stop, rollback, and escalate branches.

## 2. Northstar Tickets Scenario

Northstar Tickets checkout invokes Booking API, Payment Adapter, and an external payment provider. During active trading hours, timeouts from Payment Adapter spike. Checkout completion drops in `region-a`. A subset of transactions has undetermined provider outcomes.

The incident team considers enabling a tested alternate payment route for a limited cohort. This mitigation may reduce timeouts, yet carries several risks:

- The alternate route has lower capacity than the primary route.
- Provider responses may still arrive late after an initial timeout.
- Some transactions are currently in an `unknown` state.
- Shifting routes may elevate latency or skew load distribution.
- Not all payment methods or regions are supported.
- Rolling back the route does not automatically resolve in-flight transactions.

The team's task is to determine when mitigation may be enabled, which conditions force a stop, when to roll back, and how to prove the outcome is safe.

## 3. Distinguishing Key Concepts

| Concept | Purpose | Example |
| --- | --- | --- |
| **Mitigation** | Reduce current impact while investigating or fixing | Route one cohort through an approved alternate path |
| **Containment** | Limit blast radius or prevent impact from spreading | Pause rollout or throttle traffic |
| **Rollback** | Return config/release to a prior state | Restore known-good route config version |
| **Compensation** | Resolve business side effects that technical rollback cannot undo | Reconcile and handle captured payment transactions |
| **Recovery** | Verify service and user journeys meet acceptable criteria | SLIs, synthetics, transaction correctness, and queues pass |
| **Resolution** | Incident satisfies closure criteria under policy | Recovery gates pass; residuals assigned; IC confirms |

Rollback is not always recovery. Reverting configuration to an older version may succeed while transactions already sent to a provider still require reconciliation.

## 4. Scope and Safety Rules

### 4.1. Selecting Exercise Mode

| Mode | Approach | Boundaries |
| --- | --- | --- |
| **Tabletop** | Learners walk through scenarios and articulate decisions/branches | Zero system modifications |
| **Sandbox** | Simulate config and traffic using test data and dedicated namespace/project | No live payment connections or production routing |
| **Hybrid** | Run read-only checks in sandbox; handle remaining steps via tabletop | Must verify environment and test receivers |

Stop before starting if environment, data, or permissions cannot be verified. Never use production credentials, real customer data, or live payment methods.

### 4.2. Safety Rules

- Label all changes `DRILL`/`TEST`.
- Use only test cohorts and synthetic transactions.
- Never send requests to a real payment provider.
- Never replay, refund, capture, or void real transactions.
- Never modify production feature flags, routing, rate limits, or deployments.
- Never execute destructive or irreversible actions during the exercise.
- The controller has authority to stop immediately if scope exceeds the sandbox.
- If real data or real notifications appear, halt the drill and report to the owner per policy.

## 5. Exercise Roles

| Role | Responsibilities |
| --- | --- |
| **Incident Commander (IC)** | Confirm severity, coordinate, decide continue/stop/escalate within authority |
| **Mitigation Owner** | Prepare the change, scope, expected effect, and execution steps |
| **Service Owner** | Confirm service health, capacity, dependencies, and recovery criteria |
| **Payment Owner** | Confirm payment routes, provider behavior, idempotency, and transaction risks |
| **Data Owner** | Confirm data state, reconciliation, and compensation |
| **SRE/Ops** | Monitor telemetry, execute approved steps, and verify |
| **Security Lead** | Assess any signs of anomalous access or integrity compromise |
| **Scribe** | Record baseline, decisions, actions, timestamps, and evidence |
| **Observer/Controller** | Deliver injects, score behavior, and halt on safety boundary breaches |

Whoever proposes a mitigation is not automatically its approver. Actions require authority per incident/change policy and domain owner sign-off when data or financial integrity is involved.

## 6. Capture a Baseline Before Mitigation

You cannot tell whether a mitigation helped or hurt without capturing a baseline first.

| Category | Values to Record | Source |
| --- | --- | --- |
| User impact | Affected journey, cohort, attempts/users, time window | Business SLI, support aggregates |
| Availability | Request success/errors, synthetic results | Monitoring and synthetics |
| Latency | p50/p95/p99 and timeout ratio | Service dashboard |
| Capacity | Ready replicas, saturation, headroom | Infrastructure dashboard |
| Dependency | Payment provider/adapter health | Dependency telemetry |
| Data | Pending/unknown/committed/failed transaction counts | Payment/Data Owner |
| Queue | Depth, oldest age, drain rate | Queue dashboard |
| Security | Security signals or unresolved investigations | Security Lead |
| Telemetry quality | Freshness, sample size, coverage | Monitoring metadata |
| Confidence | High/medium/low and evidence gaps | Incident record |

Record UTC timestamps, query windows, and denominators. Never record a headline number without knowing which cohort it represents.

### 6.1. Sample Baseline Snapshot

```yaml
incident_id: "INC-DRILL-007"
environment: "sandbox"
service: "checkout"
captured_at_utc: "2026-12-01T10:00:00Z"
cohort: "region-a / synthetic payment method P"
window: "10:00-10:05 UTC"
checkout:
  eligible_attempts: 1000
  failed_attempts: 120
  completion_rate: "88%"
  timeout_ratio: "12%"
capacity:
  ready_replicas: 6
  desired_replicas: 6
  headroom: "verified in sandbox"
payment:
  unknown_outcomes: 30
  confirmed_success: 820
  confirmed_failed: 30
telemetry:
  freshness: "within approved drill threshold"
  confidence: "high"
```

Numbers are for drill use only. Production thresholds must come from approved SLOs, policies, and capacity tests.

## 7. Select Mitigation and Bound Scope

Selected mitigation for the scenario:

**Enable the alternate payment route for a small test cohort**, after the Payment Owner verifies the test provider endpoint, idempotency behavior, and capacity. Do not expand to all regions or payment methods yet.

A solid plan answers:

- Which failure mode is being mitigated?
- Which cohort/service is in scope?
- Which cohorts are excluded?
- Who approves and who executes?
- Which signals prove the mitigation is working?
- Which guardrails force a stop?
- How can it be reverted?
- Which side effects require compensation/reconciliation?
- If rollback fails, who takes over?

If scope cannot be bounded or impact cannot be measured, do not begin the change; escalate to find a safer mitigation.

## 8. Preconditions and Authorization Gate

Proceed only when all mandatory gates pass:

- [ ] Incident ID, service, environment, and cohort verified.
- [ ] Severity and IC recorded.
- [ ] Baseline captured from fresh sources matching the exact cohort.
- [ ] Failure mode has sufficient evidence to justify mitigation.
- [ ] Payment/Data Owner confirms transaction safety.
- [ ] Alternate route tested in sandbox.
- [ ] Capacity and dependencies checked.
- [ ] Mitigation has explicit scope and bounds.
- [ ] Stop conditions agreed upon beforehand.
- [ ] Rollback target and rollback owner identified.
- [ ] Compensation/reconciliation plan has an owner.
- [ ] Approvals/dual control completed per policy.
- [ ] Scribe and observer ready to capture evidence.

If any mandatory gate fails, the outcome is **DO NOT PROCEED**. Never bypass gates due to time pressure; choose a safer containment measure or escalate per policy.

## 9. Designing the Mitigation Plan

A mitigation plan must include:

1. Incident ID and decision ID.
2. Target problem/failure mode to reduce.
3. Scope and exclusions.
4. Preconditions and evidence.
5. Approval authority.
6. Executor and observer.
7. Expected effect.
8. Metrics/guardrails and sampling window.
9. Stop conditions.
10. Rollback/compensation plan.
11. Verification gates.
12. Next review and communication cadence.

### 9.1. Sample Mitigation Plan

```yaml
mitigation_id: "MIT-007-01"
incident_id: "INC-DRILL-007"
environment: "sandbox"
change: "Enable alternate payment route for test cohort"
scope:
  region: "region-a"
  payment_method: "P"
  traffic_fraction: "5% synthetic cohort"
excluded:
  - "production traffic"
  - "unknown transactions from the original route"
preconditions:
  - "Payment Owner validated test provider behavior"
  - "Data Owner confirmed transaction reconciliation path"
  - "Baseline snapshot recorded"
  - "Rollback target tested"
approval:
  incident_commander: "approved in drill"
  payment_owner: "approved in drill"
executor_role: "payment-ops"
observer_role: "sre-observer"
expected_effect:
  - "checkout timeout ratio decreases"
  - "no duplicate transaction is created"
guardrails:
  max_timeout_ratio: "must remain below approved drill threshold"
  max_unknown_outcomes: "must not increase above baseline"
  min_capacity_headroom: "must remain above approved drill floor"
stop_conditions:
  - "duplicate or inconsistent payment state observed"
  - "unknown outcomes increase"
  - "capacity falls below guardrail"
  - "telemetry becomes stale"
  - "scope exceeds approved cohort"
rollback:
  target: "previous route configuration"
  owner_role: "payment-ops"
  approval_role: "incident-commander"
  verification: "original route and transaction state validated"
next_review_at_utc: "2026-12-01T10:15:00Z"
```

Never treat these illustrative strings as production thresholds. Substitute values approved by SLOs, capacity models, and risk owners.

## 10. Writing Actionable Stop Conditions

A stop condition must specify:

- Which signal triggers it.
- Which source is authoritative.
- Cohort and time window.
- Threshold or condition.
- Who has authority to call stop.
- Immediate action upon stopping.
- Who must be notified.
- Conditions to resume or roll back.

Avoid vague phrasing like "stop if things get worse." State explicitly what "worse" looks like and what must happen next.

### 10.1. Stop Condition Categories

| Category | Example Stop Condition | Action |
| --- | --- | --- |
| **User impact** | Error rate or failed attempts exceed approved guardrail | Halt expansion; IC reassesses impact |
| **Data/financial** | Duplicates, inconsistent captures, or unknown outcomes increase | Halt retries/route expansion; Payment/Data Owner intervenes |
| **Capacity** | Headroom drops below safety floor | Halt rollout; Service Owner assesses capacity |
| **Dependency** | Alternate provider errors or rate-limits | Halt new cohorts; engage dependency owner |
| **Security** | Credible unauthorized access or integrity signal | Stop change, preserve evidence, Security Lead takes over |
| **Observability** | Dashboard stale or canary not running | Freeze scope; restore telemetry |
| **Scope** | Change affects traffic outside approved cohort | Stop and determine blast radius |
| **Authority** | Approval expires or owner unclear | Halt actions with side effects |
| **Rollback readiness** | Rollback target no longer available | Do not initiate high-risk mitigations |

### 10.2. Stop, Pause, or Rollback?

- **STOP:** Immediately halt the active change because a safety boundary was breached.
- **PAUSE:** Hold current scope without expanding while awaiting verification or approval.
- **ROLLBACK:** Revert when rollback conditions are met and the target is safe.
- **ESCALATE:** Transfer decision authority or specialist ownership to the appropriate owner.

Not every stop requires immediate rollback. For example, when telemetry goes stale, pause expansion and verify data first; rolling back might not fix an observability defect.

## 11. Decision Tree During Mitigation Execution

```mermaid
flowchart TD
    A[Preconditions and approvals] --> B{All gates pass?}
    B -- No --> C[Do not proceed; escalate or choose safer action]
    B -- Yes --> D[Apply bounded mitigation in sandbox]
    D --> E[Observe agreed metrics and data state]
    E --> F{Telemetry valid and fresh?}
    F -- No --> G[PAUSE expansion; restore observability]
    F -- Yes --> H{Any stop condition?}
    H -- No --> I{Expected effect sustained?}
    I -- Yes --> J[Continue within approved scope]
    I -- No --> K[Hold scope; reassess hypothesis]
    H -- Yes --> L{Rollback safe and approved?}
    L -- Yes --> M[Execute rollback]
    L -- No --> N[STOP risky action; escalate to authority]
    M --> O[Verify service and business state]
    O --> P{Recovery gates pass?}
    P -- Yes --> Q[Monitor and record residuals]
    P -- No --> R[Recovery escalation / alternate plan]
```

An `UNKNOWN` or `stale` branch must never automatically convert to `PASS`. Every branch must end with a next step, owner, and next review time.

## 12. Executing Mitigation Gate by Gate

### Gate 1 — Confirm Scope

- Verify environment, region, cohort, and version.
- Confirm test traffic cannot touch production.
- Record exclusions.
- If scope is unclear: STOP and do not apply.

### Gate 2 — Confirm Authority

- Verify approvals and validity windows.
- Confirm IC and domain owners.
- Record executor.
- If authority conflicts or is missing: STOP and escalate.

### Gate 3 — Confirm Rollback Readiness

- Verify previous route config.
- Check compatibility.
- Confirm in-flight transactions will not be reset.
- Verify who can execute rollback.
- If rollback target is unverified: do not proceed with high-risk mitigation.

### Gate 4 — Apply Small Scope

- Start on the approved test cohort.
- Record timestamp and before/after config/version.
- Do not raise traffic fraction before the checkpoint.
- Do not run multiple mitigations simultaneously if impacts cannot be separated.

### Gate 5 — Observe

Monitor at minimum:

- Checkout success/error/timeout by cohort.
- Unknown/duplicate/inconsistent payment outcomes.
- Capacity and saturation.
- Dependency health.
- Queue age and drain rate.
- Telemetry freshness.
- Security signals.

### Gate 6 — Decide

At the checkpoint, select one outcome:

- `CONTINUE` within approved scope.
- `HOLD`/`PAUSE` and gather more evidence.
- `STOP` due to guardrail breach.
- `ROLLBACK` if target is safe and approved.
- `ESCALATE` if higher authority or domain expertise is needed.

The Scribe records decision, rationale, evidence, owner, and next update.

## 13. Guardrails for In-Flight Transactions

Mitigations on a payment path can affect transactions already initiated before the route changed.

Distinguish:

- New transactions started after mitigation.
- Transactions sent to the provider awaiting response.
- Transactions captured by the provider whose booking has not committed.
- Transactions explicitly failed.
- Transactions with conflicting states between provider and ledger.

Safety rules:

1. Never retry an `unknown` transaction with a new charge request.
2. Preserve transaction references and idempotency keys per policy.
3. Never delete or reset state just to clean up dashboards.
4. Payment/Data Owner defines the reconciliation path.
5. Route changes apply only to the approved cohort.
6. Any compensation such as refunds/voids follows separate procedures and authority.
7. Record residual unknowns even after the checkout path recovers.

Rolling back a route does not reverse payment captures that already occurred at the provider.

## 14. When to Continue, Pause, or Stop Completely?

| Observed Result | Decision | Rationale |
| --- | --- | --- |
| Metrics improve, data state stable, telemetry fresh | CONTINUE within approved scope | Evidence supports expected effect |
| Metrics improve, but sample size is small | PAUSE expansion | Insufficient confidence to expand |
| Dashboard stale | PAUSE | Cannot verify effectiveness or guardrails |
| Error rate ticks up, below stop threshold | HOLD and reassess | Check trend, cohort, and hypothesis |
| Duplicate payments or data mismatch appear | STOP and escalate | Financial/data integrity risk |
| Capacity breaches safety floor | STOP expansion; evaluate rollback | Mitigation could trigger another outage |
| Credible security signal | STOP related changes; preserve evidence | Requires security authority |
| Scope exceeds approval | STOP | Change no longer covered by authorization |
| Alternate route fails to deliver expected effect | Do not expand; consider rollback/alternate plan | Mitigation fails to demonstrate benefit |

If impact escalates rapidly, the IC may choose another containment measure within authority. Never keep a mitigation running merely because time was invested in deploying it.

## 15. Rollback Plans Must Be Prepared in Advance

A rollback plan should never be drafted for the first time after a mitigation fails.

A rollback plan requires:

- Trigger: what condition requires rolling back.
- Target: which version/config/state is known-good.
- Preconditions: compatibility, data state, capacity, dependencies.
- Approval: who approves.
- Executor: who performs it.
- Steps: action order and scope limits.
- Expected result: state after rollback.
- Verification: technical/business/data/security evidence.
- Compensation: which side effects require separate handling.
- Failure path: what to do if rollback does not complete.
- Communication: who is notified and when.
- Record: decision ID, timestamps, evidence, and owner.

### 15.1. Rollback Readiness Checklist

- [ ] Target version/config precisely identified.
- [ ] Older artifact or config remains available.
- [ ] Compatibility with current schema/data verified.
- [ ] Procedure exists for in-flight requests/transactions.
- [ ] Post-rollback capacity checked.
- [ ] Dependencies support the older state.
- [ ] Authority and approvers clear.
- [ ] Executor and backup clear.
- [ ] Verification gates defined.
- [ ] Compensation/reconciliation owner appointed.
- [ ] Escalation path exists if rollback fails.
- [ ] Communication template prepared.

## 16. Rollback, Forward-Fix, or Hold Steady?

| Condition | Path to Consider |
| --- | --- |
| Mitigation causes harm; known-good target is compatible | Roll back per approval |
| Rollback could corrupt schema or transaction states | Halt blind rollback; engage Data/Service Owner |
| Mitigation safe, effectiveness unclear | Hold scope, pause expansion, measure further |
| Bug lies in small config; reviewed forward-fix carries lower risk | Forward-fix per change authority |
| Active security compromise | Security Lead decides containment/evidence; rollback does not replace security response |
| Rollback target unavailable | Escalate; choose recovery/compensation plan |
| Severe user impact where every option carries risk | IC coordinates domain owners, documents trade-offs, decides per authority |

Never assume rollback is always the safest choice. Irreversible schema migrations, payment captures, or external side effects can cause rollbacks to inflict further damage.

## 17. Executing Rollback in Sequence

In a tabletop or sandbox, simulate this sequence:

1. IC confirms trigger and decision authority.
2. Scribe creates a decision ID and records rationale.
3. Executor confirms target and scope.
4. Data/Payment Owner confirms in-flight state.
5. Service Owner confirms capacity/dependencies.
6. Executor executes rollback in the sandbox.
7. Observer records timestamps and config/version.
8. SRE verifies service health and routing.
9. Business Owner checks user journeys.
10. Data Owner reconciles transaction states.
11. Security Lead checks residual security signals if relevant.
12. IC decides on continued monitoring, recovery escalation, or reopen.

Never mark rollback complete simply because a command returned exit code 0 or the config version changed.

## 18. If Rollback Fails

Common failure modes:

- Target cannot be loaded or no longer exists.
- Partial rollback leaving instances on mixed versions.
- Old config incompatible with current schema.
- Service health still fails after rollback.
- Irreversible data side effects.
- Telemetry lost during rollback.
- Underlying dependency remains broken so reverting does not restore service.

Actions:

1. Stop repeating the same rollback command without diagnosing the failure.
2. Preserve evidence and current state.
3. Explicitly record which rollback stages succeeded and which did not.
4. Escalate to Service Owner / Change Authority and domain owners.
5. Choose an approved forward-fix, alternate containment, or recovery procedure.
6. Update severity based on actual user impact.
7. Keep data/security workstreams separate while unknowns persist.
8. Issue a status update with facts, risks, owners, and next review.
9. Define reopen/escalation triggers.

## 19. Post-Mitigation or Post-Rollback Verification

Recovery requires multiple gates matched to the failure mode.

| Gate | Condition | Evidence |
| --- | --- | --- |
| Technical health | Service/instances healthy and stable | Health metrics, logs, traces |
| Routing | Traffic follows expected route/version | Routing config and request telemetry |
| User journey | Checkout completes via synthetic/business checks | Synthetic results and business SLIs |
| Capacity | Headroom meets policy | Saturation/load dashboard |
| Dependency | Provider/adapter stable | Dependency telemetry |
| Data correctness | Transaction states classified and reconciled | Payment/ledger evidence |
| Queue | Age/depth/drain rate within target | Queue metrics |
| Security | No active signals, or residuals assigned to owners | Security Lead confirmation |
| Observability | Telemetry fresh with adequate coverage | Monitoring freshness |
| Communications | Stakeholders/responders received accurate updates | Communication log |

Any unmet gate must have an owner and next review time. Never downgrade or close based solely on a service health endpoint.

## 20. Stability Window and Reopen Triggers

After mitigation appears effective:

- Maintain monitoring throughout the policy-defined stability window.
- Inspect multiple sample windows rather than relying on a single data point.
- Monitor both the mitigated cohort and unchanged cohorts.
- Check peak/diurnal patterns if relevant.
- Confirm queues and transaction backlogs do not climb again.
- Keep reopen triggers explicit.

Example reopen triggers:

- Checkout completion falls below SLO threshold again.
- Unknown payment outcomes rise again.
- Duplicate or inconsistent transactions appear.
- Capacity drops below the safety floor.
- Alternate provider timeouts rise.
- Telemetry becomes stale or loses coverage.
- New security signals emerge.

Thresholds and stability windows must come from approved policies and SLOs.

## 21. Sample Decision Record

```yaml
decision_id: "D-MIT-007"
incident_id: "INC-DRILL-007"
decided_at_utc: "2026-12-01T10:10:00Z"
decision_owner_role: "incident-commander"
action: "Enable alternate payment route for bounded sandbox cohort"
scope:
  environment: "sandbox"
  region: "region-a"
  cohort: "synthetic payment method P"
verified_facts:
  - "Checkout timeout ratio elevated in baseline window"
  - "Alternate route passed sandbox compatibility test"
unknowns:
  - "Behavior under sustained peak load"
expected_effect:
  - "Lower timeout ratio without increasing unknown transactions"
stop_conditions:
  - "Any duplicate transaction"
  - "Unknown outcomes exceed baseline"
  - "Telemetry becomes stale"
  - "Capacity falls below approved floor"
executor_role: "payment-ops"
approver_roles:
  - "incident-commander"
  - "payment-owner"
rollback_target: "previous route configuration"
rollback_owner_role: "payment-ops"
verification:
  - "Checkout business SLI"
  - "Payment transaction reconciliation"
  - "Capacity and dependency health"
next_review_at_utc: "2026-12-01T10:15:00Z"
```

## 22. Sample Mitigation Timeline

| Time UTC | Event | Evidence / Decision |
| --- | --- | --- |
| 10:00 | Baseline captured | Snapshot B-01 |
| 10:04 | Preconditions reviewed | Gate G-01 |
| 10:07 | Payment/Data approvals recorded | Approval A-01 |
| 10:10 | Mitigation enabled for test cohort | Decision D-MIT-007 |
| 10:12 | Timeout ratio improves; sample still small | Observation O-02 |
| 10:15 | Checkpoint: no data guardrail breach | Continue decision D-08 |
| 10:18 | Duplicate transaction signal injected | Stop condition triggered |
| 10:19 | Mitigation expansion stopped | Stop decision D-09 |
| 10:21 | Rollback approved | Decision D-10 |
| 10:24 | Previous route restored in sandbox | Rollback event R-01 |
| 10:30 | Technical/business/data gates reviewed | Recovery evidence |
| 10:35 | Residual reconciliation remains open | Action A-12 |

Timelines must reflect actual drill events. Never enter expected outcomes into evidence fields as though they were observed.

## 23. Observer Checklist

The observer records:

- Which preconditions were checked?
- Who approved and was the approval still valid?
- Did the baseline match the right cohort and time window?
- Did the mitigation stay within scope?
- Which guardrails were monitored and how frequently?
- Were stop conditions recognized promptly?
- Who held authority to call stop?
- Did anyone continue operations after a stop trigger appeared?
- Were rollback target and compatibility checked?
- Which side effects required compensation?
- Which recovery gates passed or remained unmet?
- Were decisions, owners, ETAs, and next updates recorded?
- Did any information or action cross a safety boundary?

Observers score strictly on observed behavior backed by evidence, without guessing learners' intentions.

## 24. Exercise A — Draft a Mitigation Plan with Stop Conditions

Using the Northstar Tickets scenario:

1. Capture baseline for checkout, payment, capacity, queues, and telemetry.
2. Select a narrowly scoped mitigation.
3. Document preconditions and authority.
4. Define at least five stop conditions spanning different categories.
5. Specify who holds stop authority.
6. Write the rollback target and rollback steps.
7. List side effects requiring compensation.
8. Define recovery gates and the stability window.
9. Produce a decision record and communication update.

Outputs: mitigation plan, stop-condition matrix, rollback plan, and baseline snapshot.

## 25. Exercise B — Run a Mitigation Tabletop

The controller delivers injects sequentially:

| Milestone | Inject | Decision Required |
| --- | --- | --- |
| T+0 | Checkout timeouts above baseline | Verify impact and baseline |
| T+3 | Alternate route test passes | Check preconditions/authority |
| T+5 | Payment Owner approves small cohort | Record approval and scope |
| T+8 | Timeouts drop, but sample is small | Continue or pause expansion? |
| T+10 | Telemetry stale | Pause; do not conclude effectiveness |
| T+12 | Telemetry recovers, data state stable | Reassess with fresh evidence |
| T+15 | Unknown outcomes rise | Stop and engage Data/Payment Owner |
| T+18 | Duplicate transaction verified in sandbox | Stop expansion; decide rollback/compensation |
| T+22 | Rollback target compatible | Execute simulated rollback |
| T+27 | Service health passes, reconciliation open | Maintain residual workstream |
| T+32 | Data Owner confirms reconciliation | Review recovery gates |

Learners must state actions, authority, owners, evidence, and next updates at every checkpoint.

## 26. Exercise C — Rollback Failure

Inject:

- Previous config is incompatible with the current schema.
- Some instances picked up the new config while others did not.
- Telemetry has a gap.
- User impact continues to rise.

Requirements:

1. Stop retrying the rollback command.
2. Record the state of each stage.
3. Escalate to Service Owner / Change Authority and Data Owner.
4. Select an approved recovery alternative.
5. Update severity based on impact.
6. Assign owners and next review.
7. Define conditions allowing another rollback attempt.
8. Record residual risks and communications.

## 27. Exercise D — Review a Completed Mitigation

Using the post-drill timeline, answer:

- Did the mitigation achieve its expected effect?
- Which stop conditions were triggered?
- Did any action continue after a stop trigger?
- Did rollback restore configuration while leaving side effects behind?
- Which recovery gates remained unmet?
- Which actions require runbook or automation updates?
- What inject should the next drill include to verify improvements?

## 28. Metrics for Mitigation Quality

| Metric | How Measured | Meaning |
| --- | --- | --- |
| Time to safe mitigation | Declaration to verified safe mitigation | Speed of guarded impact reduction |
| Stop-condition detection latency | Stop trigger to stop decision | Risk detection capability |
| Guardrail breach count | Number of guardrail breaches | Quality of scoping and monitoring |
| Rollback readiness | Rollback plans with target/authority/test evidence | Reversibility |
| Rollback success | Rollbacks passing technical gates / total rollbacks needed | Reliability |
| Compensation completeness | Side effects with owners and reconciliation | Data/business correctness |
| Recovery gate completeness | Gates passed / mandatory gates | Validation quality |
| Reopen rate | Incidents reopened after mitigation | Durability of recovery |
| Evidence completeness | Decisions/actions with source/time/owner | Auditability |
| Scope drift | Actual scope exceeding approved scope | Blast radius control |

Never evaluate responders using a single metric. Consider impact, authority, evidence, risk, and operating conditions together.

## 29. Common Anti-Patterns

| Anti-Pattern | Risk | Fix |
| --- | --- | --- |
| Mitigation without baseline | Impossible to tell if things improved | Capture baseline before acting |
| "Roll back if it looks bad" | Vague stop trigger | Define metric, cohort, window, and authority |
| Expanding scope too early | Blast radius grows | Staged rollout and checkpoints |
| Ignoring data state | Service green while transactions wrong | Payment/Data verification |
| Blind rollback | Schema or in-flight state incompatible | Rollback readiness gate |
| Treating rollback as recovery | Unhandled business side effects | Compensation and recovery gates |
| Continuing past a stop trigger | Amplifies damage | Clear stop authority and escalation |
| No rollback owner | Decisions stall | Assign owner and backup upfront |
| Using stale dashboards | Decisions based on outdated data | Freshness gate and alternate sources |
| Running multiple mitigations at once | Cannot isolate what caused what | Isolate changes whenever possible |
| Resolving while reconciliation is open | Misses financial/data risk | Separate service state and residual workstream |

## 30. Deliverables and Rubric

### 30.1. Required Artifacts

1. Baseline snapshot with sources and timestamps.
2. Mitigation plan with scope, preconditions, and approvals.
3. Stop-condition matrix.
4. Decision tree covering continue/pause/stop/rollback/escalate.
5. Rollback readiness checklist.
6. Compensation/reconciliation plan.
7. Decision record and mitigation timeline.
8. Observer log.
9. Recovery verification checklist.
10. Debrief and action register with owners and acceptance criteria.

### 30.2. Rubric

| Competency | Weight | Proficient When |
| --- | ---: | --- |
| Baseline and scope | 15% | Includes impact, cohort, sources, freshness, and exclusions |
| Mitigation design | 15% | Includes preconditions, authority, expected effect, and owners |
| Stop conditions | 20% | Clear signals, thresholds, stop authority, and next actions |
| Rollback/compensation | 20% | Clear target, compatibility, side effects, and failure path |
| Recovery verification | 15% | Appropriate technical, business, data, and residual gates |
| Evidence and communication | 15% | Complete timeline, decisions, owners, next update, and handoff |

Mandatory conditions: no production changes; never retry unknown payment transactions; never continue past a stop condition; never claim recovery based solely on a successful rollback command.

## 31. Troubleshooting

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Mitigation has no effect | Wrong hypothesis or wrong scope | Hold scope; reassess evidence and owners |
| Metrics improve, low confidence | Small sample or stale telemetry | Pause expansion and verify sources |
| Nobody calls stop condition | Unclear authority or unowned alert | Assign stop authority and test |
| Rollback target incompatible | Schema/data already changed | Halt blind rollback; engage domain owner |
| Rollback finishes, user journey still fails | Remaining dependency or data side effect | Recovery escalation and business verification |
| Payment unknowns increase | Retries/route shifts complicate state tracking | Stop retries; preserve refs and reconcile |
| Duplicates appear | Broken idempotency/transaction handling | Stop scope, preserve evidence, escalate to Payment/Data |
| Dashboard loses data | Telemetry pipeline error | Pause and use independent sources |
| Mitigation exceeds scope | Misconfigured guardrail or selector | Stop, bound blast radius, roll back/escalate |
| No owner for compensation | Plan only described technical rollback | Assign Data/Payment Owner and acceptance criteria |
| Service stable, incident not closed | Residual workstreams still open | Maintain monitoring/owners and closure criteria |
| Repeated rollback failures | Retrying commands without diagnosis | Stop, record stage states, transfer recovery authority |

## 32. Key Takeaways

Safe mitigation starts with a clear baseline, scope, preconditions, and authority. Before making any change, the team must agree on expected effects, guardrails, stop conditions, rollback targets, and side effects requiring compensation. During execution, verify telemetry freshness, user impact, capacity, dependencies, and data states at every checkpoint. Whenever a guardrail is breached, the authorized role must pause or stop immediately—never push forward simply because mitigation already started. Rollback requires checking compatibility and in-flight states, while recovery must be verified across technical, business, data, and security signals. If rollback fails, preserve evidence, stop repeating commands, and escalate to domain owners. Every decision needs an owner, timestamp, rationale, next review, and residual risk tracking. The goal is reducing harm without creating a second incident during remediation.
