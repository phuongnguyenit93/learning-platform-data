# Proposing Evidence-Linked Actions Instead of Simply Saying "Be More Careful"

After an incident, a review team might conclude: "On-call needs to be more careful when deploying," "Improve monitoring," or "Teams must coordinate better." Those statements express good intentions, yet fail to specify what the system must change, who is accountable, how we will know the change worked, and what evidence will prove recurrence risk fell.

A valuable postmortem turns findings into actionable, verifiable improvements. If logs show config was not applied uniformly, actions must alter the rollout mechanism or verify effective state. If alerts monitor HTTP success yet miss UNKNOWN transactions, actions must add business invariants and owned paging paths. If responders must remember a hazardous step under intense pressure, design needs guardrails, automation, or safe defaults to reduce reliance on memory.

**Post-incident actions** are concrete changes to products, architecture, telemetry, processes, permissions, runbooks, training, or controls designed to lower failure likelihood, curb impact when failures occur, or speed up detection and recovery. Good actions stem from evidence-backed findings, specify risk-control mechanisms, and define verification criteria.

The lesson **"Proposing Evidence-Linked Actions Instead of Simply Saying 'Be More Careful'"** belongs to the **Post-Incident Analysis** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It walks from evidence and causal findings to control objectives, selecting fitting interventions, writing owned and deadlined action items, separating acceptance criteria from effectiveness tests, prioritizing by risk, managing dependencies and deferrals, verifying post-rollout, and learning at the system level.

> **Principle:** Every action must answer four questions: what evidence reveals the gap; what risk must be reduced; what change mechanism reduces that risk; and what evidence proves the mechanism works under realistic conditions?

Priority levels, deadlines, roles, and examples in this lesson are illustrative. Follow your organization's active processes for action tracking, risk acceptance, change management, security, and compliance.

## 1. Learning Outcomes

After completing this lesson, you can:

1. Distinguish findings, recommendations, action items, and evidence of effectiveness.
2. Link every proposal to concrete evidence, failure modes, and risks.
3. Write control objectives describing desired observable states.
4. Select suitable technical, architectural, detection, process, or training interventions.
5. Avoid vague actions like "be more careful," "add more monitoring," or "improve coordination."
6. Write action items with deliverables, owners, priorities, due dates, and dependencies.
7. Distinguish acceptance criteria from effectiveness criteria.
8. Design tests verifying controls work under relevant failure modes.
9. Prioritize actions by risk reduction, urgency, blast radius, and effort.
10. Manage blocked, deferred, risk-accepted, or obsolete actions.
11. Monitor effectiveness after actions are deployed.
12. Close actions based on evidence rather than ticket status alone.

## 2. From Finding to Action: Four Layers to Separate

### 2.1. Evidence

Evidence consists of data or observations with explicit sources, scope, and timestamps.

Examples:
- Deployment audits show 12% of instances lacked the new config revision after 8 minutes.
- Alert history had zero pages for 74 transactions in UNKNOWN state.
- Retry counts rose 6x while provider latency climbed.
- Runbooks required responders to inspect 4 separate dashboards manually before pausing rollout.

Evidence must note sources, time windows, scope, queries/definitions, and limitations. Recollections or hypotheses can serve as inputs, yet must be labeled with their type and confidence.

### 2.2. Finding

A finding interprets what evidence reveals about failure modes, contributing conditions, or control gaps.

Example:
"The rollout controller reports success once desired revisions are sent, yet lacks a guardrail verifying all instances reached effective config state before advancing promotion."

A finding should explain:
- What happened?
- Which conditions made failure possible?
- Which control was missing, weak, mis-scoped, or hard to use?
- Why didn't existing controls prevent or detect it?
- What are the scope and confidence of the conclusion?

### 2.3. Recommendation

A recommendation proposes a direction of change to address the finding.

Example:
"Permit promotion only when runtime inventory confirms 100% of instances in the cohort run the expected config revision, or policy-approved thresholds and exceptions are explicitly recorded."

A recommendation frames the solution clearly enough for discussion. It is not yet a complete action without an owner, deliverable, priority, deadline, acceptance criteria, and effectiveness test.

### 2.4. Action Item

An action item is a commitment to execute a concrete change with an owner and closure criteria.

Example:
"Platform Owner implements a pre-promotion gate reading runtime config revisions across all instances in the canary cohort; the gate halts promotion if any instance diverges past 2 minutes, logs divergent instances, and alerts Release On-call. Due Dec 15. Acceptance: integration tests prove the gate blocks on one divergent instance and permits promotion when cohorts align. Effectiveness: rollout drill with injected propagation delay confirms zero promotions bypass the gate."

## 3. Traceability Chain from Evidence to Effectiveness

~~~mermaid
flowchart TD
    A["Evidence and source"] --> B["Finding / failure mode"]
    B --> C["Risk and control gap"]
    C --> D["Control objective"]
    D --> E["Candidate interventions"]
    E --> F["Action item with owner and due date"]
    F --> G["Acceptance test"]
    G --> H["Deploy / implement"]
    H --> I["Effectiveness test in relevant conditions"]
    I --> J{"Risk reduced as expected?"}
    J -- "Yes" --> K["Verify and close with evidence"]
    J -- "No" --> L["Rework, add control or accept residual risk"]
    L --> E
~~~

Each step must trace back to the previous step. Without clear evidence or failure modes, proposals may rest on hunches. Without effectiveness tests, teams know only that a change shipped—not whether risk dropped.

## 4. Writing Clear Findings Before Proposing Solutions

### 4.1. Finding Structure

A good finding follows this pattern:

- **Observed condition:** What was observed?
- **Expected control:** What should the system/process have protected?
- **Gap:** Difference between reality and goal?
- **Failure mode:** How can the gap lead to impact?
- **Evidence:** Which sources support it?
- **Scope/confidence:** Boundaries and limitations?
- **Risk:** What could happen if left unchanged?

### 4.2. Finding Example

**Evidence:** During the incident, queue age climbed from 30 seconds to 14 minutes. Active alerts paged only when worker processes went down; workers stayed healthy while throughput fell. Dashboards lacked queue age by priority.

**Finding:** Current detection monitors process availability yet fails to catch backlogs delaying business transactions. Workers can keep passing health checks even as user journeys degrade.

**Risk:** Incidents prolong before recognition; backlogs may expire or breach SLAs.

**Control objective:** Detect early when message age crosses thresholds by priority and route alerts to an owner able to act.

### 4.3. Do Not Overstate Findings

If observed in one incident in one region, do not claim the entire fleet is broken. If alert routing went unchecked, do not declare the paging system non-functional. State boundaries and propose follow-up checks if needed.

### 4.4. One Incident Can Yield Multiple Findings

A failure can involve:
- Technical triggers.
- Architecture and dependencies.
- Detection gaps.
- Response coordination.
- Recovery/rollback.
- Data reconciliation.
- Customer communication.

Never jam all findings into one mega-action. Separate actions by control objective and owner.

## 5. Turning Findings Into Control Objectives

A control objective states the condition the organization wants guaranteed, without locking into one premature solution.

Examples:

| Finding | Control Objective |
|---|---|
| Promotion advanced with inconsistent runtime config | Promotion advances only when effective state meets safety conditions |
| Retries amplified provider latency | Retries have per-dependency budgets, backoff, jitter, and circuit protection |
| UNKNOWN transactions generated no alert | Detect and route undetermined business outcomes to owners |
| Rollback depended on unclear schema compatibility | Each release has verified compatibility contracts and recovery paths |
| Alerts lacked action owners | Every actionable alert has routing, owner, runbook, and escalation |
| On-call had to memorize containment steps | Guardrails or automation reduce reliance on human recall |
| Incident updates lacked cadence | Severity-based owners, audiences, and update cadences exist |
| Evidence vanished post-incident | Snapshotting/provenance processes match retention and access rules |

Control objectives must be measurable or observable. "Improve reliability" is too broad; "block promotion while any cohort instance diverges on config revision" is concrete.

## 6. Choosing Interventions Matching Risk-Reduction Mechanisms

No single action type fits every finding. Select interventions matching the failure mode and where controls can prevent, detect, or bound impact.

### 6.1. Architecture or Design Changes

Use when failure modes stem from tight coupling, single points of failure, lacking isolation, or designs hostile to recovery.

Examples:
- Split queues by priority so background backlogs do not starve critical transactions.
- Add bulkheads so a slow dependency cannot exhaust shared connection pools.
- Design idempotency for retryable side effects.
- Adopt expand/contract schemas to support safe rollouts and rollbacks.
- Isolate blast radius by tenant or region.

### 6.2. Guardrails and Automation

Use when procedures involve repetitive, error-prone, or memory-dependent steps.

Examples:
- Pre-deploy schema compatibility validation.
- Runtime-state promotion gates.
- Automated rollback/pause when canary SLIs breach guardrails.
- Policy-as-code blocking out-of-scope destructive operations.
- Automated permission checks and expiries on break-glass access.
- Automatically logging decision/change metadata in incident records.

### 6.3. Detection and Observability

Use when failures may happen yet signals go unseen or miss the right person.

Examples:
- User-journey business SLIs.
- Alerts for queue age, UNKNOWN transactions, and invariant violations.
- Segmentation by tenant, region, release, and client version.
- Synthetic transactions verifying end-to-end outcomes.
- Alert runbook links and owner routing.

### 6.4. Runbooks and Response Processes

Use when responders lack guidance, authority, or coordination.

Examples:
- Add decision trees for pause vs. rollback vs. fix-forward.
- Explicitly define declaration authority and fallback escalations.
- Create checklists verifying both service and data recovery.
- Add handoff templates and communication cadences.
- Drill specific failure modes with on-call teams.

### 6.5. Training and Coaching

Training fits when skills or knowledge genuinely represent the gap and capability can be verified post-training.

Examples:
- Practicing reading transaction states and deciding when not to replay.
- Drilling Incident Command with role handoffs.
- Learning to separate event time, ingestion time, and effective state.
- Practicing drafting customer updates while root cause remains unknown.

Training accomplishes little if systems deny responders the tools, permissions, or guardrails they need. Never use training to compensate for dangerous designs that automation could block.

### 6.6. Governance and Ownership

Use when controls lack owners, review cadences, or risk-acceptance processes.

Examples:
- Assign service owners for alerts and runbooks.
- Set review expiries for exceptions.
- Require authorized sign-off for risk acceptance.
- Escalate overdue critical actions in reliability reviews.

## 7. Selecting the Right Control Layer

Prefer interventions making failures less likely or bounded, supplemented by detection and response guidance. This is a design orientation, not a rigid rule: strong detection/response controls remain essential when prevention is unfeasible.

| Control Layer | Question | Examples |
|---|---|---|
| **Prevent** | Can the failure mode be blocked upfront? | Schema validation, permission guards, idempotency |
| **Constrain** | If it happens, can blast radius be bounded? | Canaries, bulkheads, tenant isolation |
| **Detect** | Can it be spotted early? | Business SLIs, invariant alerts |
| **Respond** | Can impact be cut rapidly? | Pause automation, safe fallbacks, runbooks |
| **Recover** | Can state be restored and verified? | Reconciliation, tested restores, rollback plans |
| **Learn** | Can weak controls be caught before next time? | Drills, action reviews, recurrence analysis |

One action can strengthen multiple layers, yet must clearly state its primary mechanism and verification method.

## 8. Writing Actionable, Verifiable Action Items

### 8.1. Required Fields

An action item should include at minimum:

1. **Title:** brief action name specifying the change.
2. **Evidence/finding link:** source and linked finding.
3. **Risk/control objective:** risk to reduce and target state.
4. **Deliverable:** concrete artifact or change shipped.
5. **Owner:** one accountable person/role.
6. **Priority:** priority tier and rationale.
7. **Due date:** completion date or checkpoint.
8. **Dependencies:** teams, systems, approvals, or prerequisites.
9. **Acceptance criteria:** conditions confirming deliverable completion.
10. **Effectiveness test:** how to verify risk dropped under relevant conditions.
11. **Residual risk:** remaining risk and risk acceptor if needed.

### 8.2. Sentence Pattern

"`[Owner]` will `[concrete change]` in `[scope/system]` to `[control objective]`, based on `[evidence/finding]`. Due `[date]`. Acceptance: `[test/observable output]`. Effectiveness: `[failure-mode test or operational evidence]`."

### 8.3. One Accountable Owner

Multiple teams may contribute, yet an action requires one accountable owner to coordinate:
- Track progress.
- Unblock dependencies.
- Flag blockers.
- Ensure acceptance/effectiveness tests run.
- Propose scope adjustments if needed.
- Update risk assessments if deadlines slip.

"Platform team" or "everyone" is not a clear enough owner.

### 8.4. Deliverables Must Be Observable

Deliverable examples:
- Deployed and tested guardrail.
- Alert rule with routing and runbook.
- Schema compatibility contract.
- Reconciliation job with audits and idempotency.
- Approved incident role/authority matrix.
- Drill report with pass/fail and follow-ups.
- Dashboard with metric definitions and owners.

"Improve process" describes no concrete deliverable.

## 9. Separating Acceptance Criteria from Effectiveness Criteria

These answer two distinct questions.

### 9.1. Acceptance Criteria: Was the Change Built Correctly?

Queue-age alert example:
- Metric computes by message age and priority.
- Threshold and evaluation window reviewed.
- Alert routes to queue owner.
- Runbook link resolves and includes mitigation steps.
- Test alert reaches paging destination.

Acceptance verifies the deliverable meets technical specs.

### 9.2. Effectiveness Criteria: Did Risk Actually Drop?

- When backlogs grow while workers stay healthy, does the alert page within target time?
- Do on-call responders identify the right queue and execute runbook mitigations?
- Does detection arrive before business SLAs breach?
- Are false positives low enough that on-call does not ignore alerts?

Effectiveness requires testing in realistic failure modes, drills, or representative operational data.

### 9.3. Complete Example

**Action:** Add priority-segmented queue-age alerts routed to Queue On-call.

**Acceptance:**
- Metric includes priority/service labels.
- Test injecting messages past threshold triggers firing alert.
- Paging route and runbook link confirmed.

**Effectiveness:**
- During a controlled backlog drill, alerts page within 2 minutes of sustained threshold breach.
- Queue owner pinpoints the right queue and applies mitigation.
- False positives remain below agreed limits during the observation window.
- Alert reviewed after a representative operational cycle.

## 10. Rewriting Weak Actions Into Strong Actions

| Weak Action | Issue | Stronger Action |
|---|---|---|
| Be more careful deploying | Relies on memory, no control | Add pre-promotion gate verifying runtime revisions and schema compatibility |
| Add more monitoring | Omits signal, threshold, owner | Add business SLI for UNKNOWN transactions, page Payment On-call, test via synthetics |
| Improve retries | Omits failure mode | Add per-dependency retry budgets, exponential backoff, jitter, and circuit breakers; test with latency injection |
| Coordinate better | Lacks mechanism | Define IC/Technical Lead/Scribe, shared change ledger, workstream owners, and update cadence in incident templates |
| Train on-call | Omits target capability | Run drills where responders separate committed/pending/unknown states without blind replays |
| Rewrite runbook | Omits content or outcome | Add pause/rollback/fix-forward decision tree, preconditions, stop conditions, and verification steps |
| Test backups regularly | Lacks restore criteria | Execute restore drills measuring RTO/RPO and verifying data via integrity checks |
| Ensure alerts work | Lacks end-to-end test | Test signal → rule → route → page → acknowledgement → action owner |

Good actions specify control mechanisms and verification evidence. Simply adding adjectives like "proactive," "careful," "regular," or "better" still leaves actions vague.

## 11. Prioritizing Actions by Risk Reduction

Not every action can execute simultaneously. Priorities must reflect residual risk, recurrence likelihood, blast radius, and urgency. Ticket volume or ease of implementation is never the sole criterion.

### 11.1. Prioritization Dimensions

- **Impact:** user, business, data, or security harm if failure recurs.
- **Likelihood/exposure:** frequency, trends, past occurrences, and current exposure.
- **Blast radius:** affected services, tenants, regions, or journeys.
- **Control weakness:** absence or failure of preventive/detective/recovery controls.
- **Time sensitivity:** growing risk over time, external deadlines, or upcoming releases.
- **Risk reduction:** expected drop in risk upon completion.
- **Effort/dependency:** time, capacity, and prerequisites needed.
- **Confidence:** certainty in findings and expected action efficacy.

### 11.2. Reference Priority Matrix

| Level | When Used | Handling |
|---|---|---|
| **P0 / Critical** | Severe open risk; active data/security exposure or failure mode risking immediate large impact | Immediate containment or interim control; owner and executive escalation; short policy-driven deadline |
| **P1 / High** | Failure mode with large blast radius, already occurred, or missing vital control | Schedule in nearest priority cycle; frequent tracking |
| **P2 / Medium** | Notable risk with active workarounds/guardrails | Roadmap item with owner and due date |
| **P3 / Low** | Useful improvement, small risk, or operational optimization | Backlog item reviewed periodically |

P0–P3 labels are illustrative. Apply your organization's priority taxonomy without inventing SLA deadlines.

### 11.3. Avoid Mechanical Point Scoring

An action with low likelihood may still require high priority if potential impact is catastrophic or policy mandates it. Use matrices to structure discussion, not replace professional judgment and risk governance.

### 11.4. Interim Controls While Long-Term Fixes Build

Examples:
- Disable risky promotion paths while building permanent guardrails.
- Add owned, time-boxed manual verification while automated checks are built.
- Cap concurrency pending architectural changes.
- Increase reconciliation frequency while fixing transaction state machines.

Interim controls need owners, review dates, removal conditions, and risk notes if prolonged. Never let workarounds become unmanaged permanent fixtures.

## 12. Managing Dependencies and Sequencing

Actions frequently span teams or require strict ordering.

### 12.1. Dependency Categories

- **Technical:** APIs, schemas, platform capabilities, data migrations.
- **Operational:** rosters, on-call routing, runbook ownership.
- **Security/compliance:** approvals, threat reviews, data access.
- **Vendor:** provider features, contracts, or support.
- **Organizational:** staffing, budgets, product decisions.
- **Validation:** test environments, traffic replay, drill windows.

### 12.2. Writing Actionable Dependencies

Never write simply "depends on Platform." Record:
- Specific team/owner.
- Deliverable needed.
- Needed-by date.
- Actions impacted if delayed.
- Fallback if dependency slips.

### 12.3. Sequencing

Example rollout for retry protection:
1. Define dependency contracts and retry semantics.
2. Measure baseline retries, latency, and business outcomes.
3. Design retry budgets, backoff, jitter, and idempotency.
4. Test in staging/pre-prod.
5. Canary by dependency/tenant.
6. Monitor side effects and SLIs.
7. Expand under guardrails.
8. Run failure drills and update runbooks.

Never roll out a step before safe prerequisites hold.

### 12.4. Resolving Conflicting Actions

If two actions modify the same control or could negate each other:
- Assign one integration owner.
- Define ordering and interfaces.
- Merge acceptance/effectiveness tests where sensible.
- Specify which action supersedes which.
- Close superseded actions with rationale and links.

## 13. Deadlines, Deferrals, and Risk Acceptance

### 13.1. Due Dates Must Have Rationale

Deadlines should reflect:
- Risk exposure while waiting.
- Upcoming release/change windows.
- Dependencies and capacity.
- Policy/compliance obligations.
- Time needed to test and prove effectiveness.

Due dates should never be arbitrary dates chosen just to make tickets look well-managed.

### 13.2. When an Action Is Blocked

Record:
- Specific blocker.
- Owner resolving the blocker.
- Ongoing risk exposure.
- Active interim compensating controls.
- Next review date.
- Escalation path if the blocker exceeds thresholds.

"Blocked" does not end accountability.

### 13.3. When Deferral Is Needed

Deferrals require:
- Rationale and evidence.
- Remaining risk.
- Authorized acceptor.
- Compensating controls or workarounds.
- Expiry/review date.
- Conditions triggering reprioritization.

### 13.4. Risk Acceptance Is Not a Completed Action

If the organization accepts risk:
- Record risk statement and scope.
- Record authorized approver and acceptance date.
- Record rationale, alternatives considered, and residual impact.
- Set expiry or review cadence.
- Monitor shifts in exposure.

Never switch status to Verified/Closed merely because someone accepted the risk. Status must reflect true governance outcomes.

## 14. Safely Rolling Out Actions

### 14.1. Defining Change Boundaries

Before deploying, action owners confirm:
- Affected services, environments, regions, and cohorts.
- Related components and configurations.
- Approvers and executors.
- Change windows and rollback/recovery paths.
- Metrics/logs used to observe rollout.
- Stop conditions.
- Stakeholders to notify.

### 14.2. Testing Before Broad Rollout

Depending on action type, use:
- Unit/integration/contract tests.
- Static policy/config validation.
- Staging or pre-production.
- Canaries and progressive delivery.
- Approved fault-injection/chaos tests.
- Restore/reconciliation drills.
- Tabletops or simulations for process changes.

### 14.3. Post-Rollout Verification

Verify:
- Expected version/config/flag is effective.
- Control activates across the target scope.
- Alert routing and owners work.
- No unintended side effects appear.
- Audit trails and evidence are preserved.
- Acceptance criteria passed.
- Effectiveness test is scheduled or completed.

### 14.4. Action Rollbacks Also Need Governance

If an action increases risk:
- Halt rollout per stop conditions.
- Restore the defined safe state.
- Preserve evidence of why the action failed.
- Update findings and action plans.
- Never mark an action successful merely because code merged.

## 15. Designing Effectiveness Tests

### 15.1. Test the Right Failure Mode

If a finding involved queue backlogs, tests must generate backlogs or simulate falling throughput. If a finding involved config propagation, tests must create divergent instance revisions. A test verifying only the happy code path does not prove the control stops the failure mode.

### 15.2. Types of Effectiveness Evidence

- **Negative tests:** control blocks when hazardous conditions arise.
- **Positive tests:** system keeps operating under valid conditions.
- **Fault injection:** dependency/latency/errors safely simulated.
- **Operational drills:** on-call receives alerts and executes runbooks.
- **Production telemetry:** control works on live traffic over time.
- **Audit reviews:** exceptions, bypasses, and overrides are logged.
- **Recurrence trends:** failure frequency or impact drops.

### 15.3. Defining Baselines and Targets

Record:
- Pre-action baseline.
- Target or threshold.
- Measurement window.
- Population/cohort.
- Data source.
- Calculation method.
- Known limitations.

Example:
- Baseline: p95 queue age hit 12 minutes before alerts fired.
- Target: alert pages within 2 minutes of threshold staying breached for 5 minutes.
- Test: generate controlled backlog; verify signal → rule → route → page.
- Production check: review real backlog events over 30 days and false-positive rates.

Targets must match risk and SLOs, not be picked simply to be easy to hit.

### 15.4. Avoid Confusing Correlation with Effectiveness

Zero repeat incidents over 30 days after an action does not automatically prove effectiveness; the failure mode might simply not have triggered. Combine proactive tests, operational telemetry, and recurrence trends.

### 15.5. Checking Side Effects

An action can lower one risk while raising another:
- Fewer retries, yet more requests dropped early.
- More alerts, yet higher paging fatigue.
- Stricter canaries, yet stalled rollouts.
- Tighter access, yet slower emergency break-glass.
- Queue isolation protecting payments, yet starving low-priority jobs.

Effectiveness reviews must inspect both primary goals and side effects.

## 16. Managing Action Lifecycles

### 16.1. Reference Statuses

| Status | Meaning |
|---|---|
| **Proposed** | Suggested intervention under evaluation |
| **Accepted** | Owner, scope, and priority agreed |
| **In progress** | Actively being implemented |
| **Blocked** | Blocker logged with resolution owner |
| **Implemented** | Deliverable deployed, effectiveness evidence still incomplete |
| **Verified** | Acceptance and effectiveness evidence meet criteria |
| **Deferred** | Formal deferral and risk acceptance recorded |
| **Rejected** | Not pursued, with rationale and approver |
| **Superseded** | Replaced by another linked action |
| **Closed** | All governance and required evidence completed |

Status names may vary across tools. What matters is separating code merged, deployed, effective, and verified.

### 16.2. Do Not Close Just Because Ticket Is Done

Before closing, verify:
- Deliverable matches scope?
- Acceptance tests have evidence?
- Effectiveness tests ran?
- Residual risks documented?
- Runbooks/alerts/owners updated?
- Exceptions/interim controls have expiries?
- Evidence links are traceable?

### 16.3. Reopening Actions

Reopen when:
- Effectiveness tests fail.
- Controls are bypassed or fail to run.
- Failure mode recurs.
- Deployment scope was incomplete.
- Metrics/targets turn out wrong.
- New side effects increase risk.

Reopening is a healthy part of the learning loop, not something to hide.

## 17. Tracking Actions at the System Level

### 17.1. Do Not Count Tickets Alone

Completed action counts do not prove risk fell. Track:
- Share of actions with evidence/finding links.
- Share with accountable owners and due dates.
- Share with acceptance criteria.
- Share with effectiveness tests.
- Overdue actions by priority.
- Time from finding to verified.
- Reopened action counts.
- Recurrence and impact of linked failure modes.
- Expired exceptions/risk acceptances.
- Side effects from new controls.

### 17.2. Analyzing Trends by Failure Mode

Cluster findings by theme:
- Deployment/config propagation.
- Dependencies, retries, and capacity.
- Data integrity/reconciliation.
- Detection/paging.
- Access/security.
- Incident command/handoffs.
- Recovery/restores.
- Customer communication.

If multiple services hit the same pattern, a platform-level action or engineering standard may be needed.

### 17.3. Reliability Reviews

In periodic reviews:
- Inspect open P0/P1 items.
- Check blocked/deferred actions.
- Review expiring risk acceptances.
- Check implemented-but-unverified actions.
- Review recurrence and effectiveness signals.
- Decide on escalations or reprioritizations.
- Record decisions and follow-up owners.

## 18. Detailed Example: From Retry Storm to Verified Actions

### 18.1. Evidence

- Provider p99 latency climbed from 400 ms to 2.8 s.
- Retry count surged 5.5x over 6 minutes.
- Connection pool hit 95% capacity.
- Checkout success fell 11% in region A.
- 63 transactions ended in UNKNOWN state.
- Current alerts tracked only process health and HTTP 5xx.

### 18.2. Findings

1. Retry policies lacked per-dependency budgets and amplified load when the provider slowed.
2. Process-health alerts missed business degradation and UNKNOWN transactions.
3. Runbooks failed to specify when to pause replays and who confirms transaction state.

### 18.3. Control Objectives

- Cap retry count and total retry load per dependency.
- Detect UNKNOWN business outcomes and route to Payment On-call.
- Block replays until transaction states are verified.
- Provide responders clear decision paths and authority.

### 18.4. Action Set

| Action | Owner | Priority | Acceptance | Effectiveness |
|---|---|---|---|---|
| Add per-provider retry budget, backoff, jitter, and circuit breaker | Payment Engineering | P1 | Integration tests verify retry caps and circuit transitions | Latency injection produces zero retry amplification past budget |
| Add alert for UNKNOWN transaction age/count | SRE | P1 | Signal and paging route tested | Controlled unknown-state drill pages right owner before SLA |
| Add replay guard while unreconciled | Data Platform | P1 | Test blocks replay on UNKNOWN state | Drill proves zero duplicate side effects |
| Update pause/reconcile/resume runbook | Payment Operations | P2 | Tabletop hits all decision checkpoints | On-call drill follows flow without blind replays |

### 18.5. Post-Implementation Tracking

- Record baselines and targets for retry rates, queue age, and UNKNOWN transactions.
- Run fault injection in an approved environment.
- Roll out via canary and watch side effects.
- Check alert routing and response times.
- Review transaction reconciliation.
- Close each action on its own evidence; never lump everything into one Done ticket.

## 19. Sample Action Register

~~~yaml
postmortem_actions:
  - id: ACT-042
    title: "Block promotion when runtime config is inconsistent"
    incident_id: INC-EXAMPLE-2026
    finding_id: FIND-03
    evidence:
      - EV-DEPLOY-12
      - EV-RUNTIME-08
    risk: "Mixed config can expose users to incompatible behavior"
    control_objective: "Promotion requires verified effective state"
    deliverable: "Pre-promotion runtime revision gate"
    owner: platform_owner
    priority: P1
    due_date: "2026-12-15"
    dependencies:
      - runtime-inventory-api
      - release-pipeline-owner
    acceptance_criteria:
      - "Gate blocks when any required instance is on an unexpected revision"
      - "Gate permits promotion when the configured threshold is met"
      - "Exception is auditable and time-bounded"
    effectiveness_test:
      - "Drill with delayed config propagation"
      - "Verify no promotion passes while the guard condition is false"
    status: accepted
    residual_risk: "Emergency override remains available under approved policy"
    risk_acceptance:
      owner: null
      expires_at: null
    evidence_of_completion: []
    next_review: "2026-12-08"
~~~

Schema is illustrative. Map fields and statuses to your organization's action tracker; never leave null owners or open-ended risk acceptances when accountability is required.

## 20. Sample Action Brief for Implementers

~~~text
POSTMORTEM ACTION BRIEF

Action ID / title:
Incident and finding:
Evidence references:
Failure mode:
Risk if unchanged:
Control objective:
Scope / affected services:
Deliverable:
Accountable owner:
Contributors:
Priority and rationale:
Due date / checkpoints:
Dependencies:
Implementation plan:
Acceptance criteria:
Effectiveness test:
Baseline / target:
Side effects to monitor:
Rollback / stop condition:
Residual risk:
Risk acceptance authority / expiry:
Evidence links:
Status:
Next review:
~~~

Action owners need to understand why an action exists and which failure mode it addresses. When implementers see only a generic technical ticket stripped of evidence and risk, they struggle to make the right trade-offs if scope or implementation shifts.

## 21. Pre-Acceptance Action Review Checklist

Before moving from Proposed to Accepted, facilitators/service owners can check:

1. Does evidence have clear sources and scope?
2. Does the finding describe a failure mode or control gap?
3. Is risk concrete enough to prioritize?
4. Is the control objective measurable or observable?
5. Does the action target the mechanism driving risk?
6. Are there stronger interventions or options with fewer side effects?
7. Is the deliverable verifiable?
8. Is there one accountable owner?
9. Do priority and due date have rationale?
10. Are dependencies and approvals identified?
11. Are acceptance criteria testable?
12. Does the effectiveness test represent the failure mode?
13. Do residual risks and exceptions have owners/expiries?
14. Can it roll out safely with side-effect monitoring?
15. Does it link to runbooks, alerts, or training needing updates?

If answers are missing, keep the action in Proposed or run further investigation. Never accept actions just to make a postmortem look busy.

## 22. Runbook: Turning Findings Into Verified Actions

~~~text
RUNBOOK — Evidence-based post-incident actions

TRIGGER
  A finding, control gap, recurring failure mode or near miss has been reviewed.

1. VALIDATE THE FINDING
   - Confirm evidence, scope, timestamp and confidence.
   - Separate fact, hypothesis and unknown.
   - Describe the failure mode and current control gap.

2. DEFINE RISK
   - State user/business/data/security consequence.
   - Estimate exposure and blast radius.
   - Record residual risk if no action is taken.

3. SET CONTROL OBJECTIVE
   - Describe the observable safe state.
   - Avoid choosing a tool before understanding the objective.

4. SELECT INTERVENTION
   - Consider architecture, guardrail, detection, response,
     recovery, governance and training.
   - Compare risk reduction, side effects and effort.

5. CREATE ACTION ITEM
   - Write deliverable, owner, priority, due date and dependencies.
   - Add acceptance and effectiveness criteria.
   - Record risk acceptance and expiry where relevant.

6. APPROVE AND PLAN
   - Confirm authority and change controls.
   - Set implementation checkpoints and stop conditions.
   - Identify temporary compensating controls.

7. IMPLEMENT AND ACCEPT
   - Test in a suitable environment.
   - Verify correct scope and effective state.
   - Capture deployment and acceptance evidence.

8. TEST EFFECTIVENESS
   - Reproduce or simulate the failure mode safely.
   - Check primary risk reduction and side effects.
   - Compare against baseline and target.

9. TRACK AND REASSESS
   - Update status, blockers, risk and dependencies.
   - Reopen or redesign when effectiveness fails.
   - Escalate overdue critical actions.

10. CLOSE WITH EVIDENCE
    - Link acceptance/effectiveness results.
    - Record residual risk and owner.
    - Update runbook, alerts, standards and training.
    - Review recurrence and control performance.
~~~

This runbook is a guiding framework; formal organizational change, security, risk-acceptance, and approval workflows still apply.

## 23. Workshop Drill: Actions Must Target the Right Failure Mode

### 23.1. Eight Tabletop Turns

**Turn 1 — Vague action:** Finding is inconsistent config propagation. Team proposes "remind everyone to double-check." Learners convert this into a control objective and tested gate.

**Turn 2 — Alert missing business signal:** HTTP success is green while UNKNOWN transactions rise. Learners define the metric, owner, routing, and effectiveness drill.

**Turn 3 — Retry storm:** Provider latency rises and retries amplify. Learners specify retry budgets, idempotency, circuit protection, and fault-injection tests.

**Turn 4 — Training instead of guardrails:** A destructive command could run in the wrong namespace. Learners evaluate policy-as-code and permission boundaries before suggesting training.

**Turn 5 — Unowned action:** Ticket says "Platform/SRE will handle." Learners assign one accountable owner and separate contributors.

**Turn 6 — Acceptance passes, effectiveness fails:** Alert unit tests pass, yet paging routes fail to reach on-call. Learners keep the action unverified and open follow-ups.

**Turn 7 — Deferred action:** Vendor dependency unavailable for months, risk stays open. Learners document compensating controls, authority, expiry, and review dates.

**Turn 8 — Recurring failure mode:** Action was Closed, yet the same incident pattern returns. Learners reopen, inspect test coverage, and check for control bypasses.

### 23.2. Hands-On Exercise

- Provide an incident finding with source, scope, and confidence.
- Present three proposed actions, two of which are empty slogans.
- Require writing a control objective before picking a solution.
- Build an action register with owners, due dates, and dependencies.
- Write separate acceptance criteria and effectiveness tests.
- Run a failure-mode simulation test.
- Inject a side effect for the team to evaluate.
- Decide Verified, Blocked, Deferred, or Reopened based on evidence.

### 23.3. Passing Criteria

| Competency | Evidence |
|---|---|
| Evidence linkage | Action points to sourced evidence/findings |
| Risk definition | Clearly states failure mode and impact |
| Control objective | Describes observable safe state |
| Intervention | Picks measure matching the mechanism |
| Ownership | Single accountable owner |
| Delivery | Clear deliverable, priority, due date, and dependencies |
| Acceptance | Tests confirm accurate deployment |
| Effectiveness | Tested under relevant failure mode |
| Governance | Blockers/deferrals/risk acceptance have authority and expiries |
| Follow-through | Closed/reopened based on evidence and recurrence |

### 23.4. Debrief Questions

- Which actions merely told humans to be more careful?
- Were any findings short on evidence?
- Were control objectives defined before picking solutions?
- Was acceptance confused with effectiveness?
- Who is the accountable owner?
- Which risks persist during deferral?
- What evidence gives confidence to close an action?
- What would trigger reopening an action?

## 24. Applied Exercises with Solutions

### Exercise A — "Be More Careful Deploying"

An incident showed 8% of instances lacked new config yet promotion proceeded.

**Question:** Rewrite the action.

**Guidance:** Add a gate verifying effective config revision across the cohort before promotion; block on revision mismatches; test with propagation delays; owner is Release/Platform Owner.

### Exercise B — "Improve Monitoring"

HTTP 200 did not drop, yet ledgers showed 40 UNKNOWN transactions.

**Question:** What must the action measure?

**Guidance:** Business invariant for UNKNOWN transactions by age/count and scope; route to Payment On-call; controlled drill verifying pages and runbook actions.

### Exercise C — "Train On-Call"

Responders replayed unverified transactions because the runbook didn't clarify UNKNOWN states.

**Question:** Is training alone enough?

**Guidance:** Need clear state machines, replay guards, reconciliation sources of truth, and runbooks. Training/drills supplement to test execution capability.

### Exercise D — "Improve Retries"

Retries surged 6x during high provider latency.

**Question:** Write the control objective and test.

**Guidance:** Bound retry amplification per dependency; apply retry budgets, backoff, jitter, and circuit breakers; fault injection verifies retries stay under budget and idempotency protects side effects.

### Exercise E — "Coordinate Better"

Three teams modified production during an incident unaware of one another's changes.

**Question:** Concrete action?

**Guidance:** Establish IC/Technical Lead/Scribe, a shared change ledger, workstream owners, and action approvals. Drill simulating two competing changes to verify coordination.

### Exercise F — Team-Wide Owner

Action "SRE/Platform add alert" lacks an accountable person.

**Question:** How to fix?

**Guidance:** Assign one accountable owner; list contributors and dependencies separately. The owner is accountable for delivery and effectiveness evidence.

### Exercise G — Ticket Merged

Alert code merged, yet paging route remains untested.

**Question:** Status?

**Guidance:** Implemented, not yet Verified. Acceptance requires end-to-end signal → rule → route → page → acknowledgement.

### Exercise H — Zero Recurrence

30 days after an action, no similar incident has occurred.

**Question:** Can you conclude the action is effective?

**Guidance:** Not enough. Run controlled failure-mode tests or drills, check telemetry, and verify exposure/population.

### Exercise I — P1 Action Blocked by Vendor

Vendor will not support a required API for 3 months.

**Question:** What must be recorded?

**Guidance:** Blocker, vendor owner, residual risk, compensating controls, risk-acceptance authority/expiry, review checkpoints, and fallback options.

### Exercise J — Risk Accepted

Service owner accepts keeping manual approvals for 6 months.

**Question:** Should the action close?

**Guidance:** Close only as risk-accepted if governance allows; record approver, rationale, scope, compensating controls, and expiry. Never mark Verified.

### Exercise K — One Action Addresses Multiple Findings

A new alert can cover both queue backlogs and transaction delays.

**Question:** Should they be merged?

**Guidance:** Yes, if they share the same control, owner, and effectiveness test; preserve traceability to each finding without dropping distinct acceptance criteria.

### Exercise L — Action Creates Side Effects

Circuit breaker cuts provider load yet increases fail-fast request drops.

**Question:** How to assess effectiveness?

**Guidance:** Inspect both retry/provider load and user success/latency; tune thresholds/fallbacks. Never declare success just because one metric improved.

### Exercise M — Low-Confidence Finding

A responder recalls the alert never arrived, yet paging audits are gone.

**Question:** Can you create a P1 action?

**Guidance:** Create an investigation action to check routing/retention; mark low confidence and avoid hard claims. If risk is large, apply scoped interim checks.

### Exercise N — Action Without Deadline

"Improve restore drills in the future."

**Question:** Rewrite?

**Guidance:** Assign Restore Owner, service scope, drill date, RTO/RPO targets, integrity checks, evidence report, and review date.

### Exercise O — Old Action Superseded

A platform-level guardrail replaces three service-level actions.

**Question:** How to handle old actions?

**Guidance:** Mark Superseded, link the replacing action, verify scope coverage, and retain linked risks/evidence.

### Exercise P — Failure Mode Recurred After Verified

A new incident shows the gate was bypassed via an emergency override lacking expiry.

**Question:** What to do?

**Guidance:** Reopen or create a new action tied to the finding; inspect audits, override policies, owners, and expiries; test both normal and emergency paths.

### Exercise Q — Action Has Only Acceptance Tests

Unit tests pass, yet delayed dependencies were never tested.

**Question:** Can it close?

**Guidance:** Not Verified for effectiveness. Add appropriate failure-mode tests and check side effects.

### Exercise R — Unsourced Recommendation

Team proposes "migrate to a new database," yet the postmortem has no evidence of database failures.

**Question:** Accept the action?

**Guidance:** Require findings/evidence and control objectives first. Open an investigation or architecture assessment if warranted, rather than committing unsubstantiated mandates.

## 25. Common Mistakes When Managing Actions

| Mistake | Why It Fails | Appropriate Practice |
|---|---|---|
| "Be more careful" | Leaves controls and work environments unchanged | Automate guardrails and reduce memory reliance |
| "Improve monitoring" | Omits signals, thresholds, owners, or actions | Define SLIs/alerts, routes, runbooks, and tests |
| Picking solutions before understanding findings | May fix the wrong symptom or add side effects | State evidence, failure mode, and control objective first |
| One action for all findings | Overly broad owner and criteria | Split by control objective and traceability |
| No accountable owner | Nobody feels final responsibility | Assign one owner and separate contributors |
| Arbitrary due dates | Ignores risk and dependencies | Document rationale, checkpoints, and escalation |
| Acceptance tests only | Proves code runs, not that risk dropped | Add failure-mode effectiveness tests |
| Closing when ticket is Done | Tool status does not prove control efficacy | Require evidence and residual-risk reviews |
| Training instead of safe design | Errors recur under high human load | Prioritize guardrails, safe defaults, and automation |
| Deferrals without expiries | Workarounds turn into permanent risk | Record approvers, compensating controls, and review dates |
| Unauthorized risk acceptance | Unclear governance accountability | Only authorized leads may accept risk |
| Measuring actions by ticket counts | Drives busywork without reducing failures | Measure risk reduction, control effectiveness, and recurrence |
| Ignoring side effects | One risk drops while another spikes | Track both targets and unintended outcomes |
| Not reopening on recurrence | Ignores evidence of weak controls | Reopen, update findings, and redesign tests |

## 26. Checklist: Is the Action Evidence-Linked and Verified?

### 26.1. Before Accepting an Action

- [ ] Finding has evidence, sources, scope, and confidence.
- [ ] Failure mode and risk are concretely described.
- [ ] Control objective is observable or measurable.
- [ ] Selected intervention targets the risk mechanism.
- [ ] Considered prevent, constrain, detect, respond, and recover layers.
- [ ] Action has a visible deliverable.
- [ ] Single accountable owner assigned.
- [ ] Priority and due date have rationale.
- [ ] Dependencies, approvals, and sequencing are clear.
- [ ] Acceptance criteria are testable.
- [ ] Effectiveness test represents the failure mode.
- [ ] Residual risk and side effects are documented.

### 26.2. During Implementation

- [ ] Scope and change boundaries are clear.
- [ ] Appropriate tests ran prior to rollout.
- [ ] Stop/rollback conditions are defined.
- [ ] Effective state verified post-rollout.
- [ ] Alerts, routing, runbooks, and owners work end-to-end.
- [ ] Rollout and test evidence preserved.
- [ ] Blockers have owners and escalations.
- [ ] Deferrals/risk acceptances have authority and expiries.

### 26.3. Before Closing an Action

- [ ] Deliverable matches scope and passes acceptance.
- [ ] Effectiveness test completed or approved monitoring plan active.
- [ ] Side effects examined.
- [ ] Baselines and targets compared.
- [ ] Residual risk has an owner and management plan.
- [ ] Runbooks/alerts/standards/training updated as needed.
- [ ] Evidence links are traceable.
- [ ] Status accurately reflects Implemented, Verified, Deferred, or Risk Accepted.
- [ ] Reopen triggers defined if the failure mode recurs.

Five quick questions before closing:

> **Which finding and evidence does this action address?**
> **Which control actually changed, and which failure mode is covered?**
> **How were acceptance passed and effectiveness tested?**
> **Which risks or side effects remain, and who owns them?**
> **What evidence enables an independent reviewer to confirm the action worked?**

## 27. Practical Conclusion

A postmortem does not create value merely by listing lessons or opening tickets. Value emerges when every finding ties to evidence, failure modes, and risks; when control objectives define observable safe states; and when actions specify deliverables, owners, priorities, deadlines, and verification criteria.

Write actions that alter conditions enabling failures, strengthen detection, bound blast radius, or make recovery more reliable. Use training where genuine capability gaps exist, while improving tooling, permissions, and safe defaults so on-call can succeed under pressure. Never let "be more careful" serve as the sole control.

Acceptance tests prove a deliverable was built right. Effectiveness tests prove the control mitigates the failure mode without unacceptable side effects. Actions should only move to Verified/Closed once evidence is sufficient, residual risks are owned, and governance statuses match reality. When tests fail or incidents recur, reopen actions and learn from new evidence.

**Good actions do not demand that humans remember to be more careful; they make systems safer, signals clearer, and right decisions easier to take.**
