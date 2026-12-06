# Turning Lessons into Action Items with Owners and Due Dates

A postmortem can deliver thorough analysis: accurate timelines, clear failure mechanisms, quantified impact, and sensible improvement proposals. Yet weeks later, those proposals remain stuck in the write-up. One ticket reads "improve retries" with no specific owner; another reads "add monitoring" without defining what signal to measure; splitting a queue spans three teams with no coordinator. At review time, everyone assumes another team is handling it.

That is the gap between **learning something** and **actually changing the system**. Lessons create value only when turned into work clear enough to execute, backed by one end-to-end accountable owner, a deadline grounded in real capacity and dependencies, clear acceptance criteria, and someone verifying the outcome.

This lesson focuses on operating the post-incident action item lifecycle:

1. Turn findings and risks into concrete changes.
2. Slice work small enough to assign and finish.
3. Designate an accountable owner, contributors, reviewer, and approver.
4. Commit deadlines based on capacity, critical path, and cost of delay.
5. Define acceptance criteria, effectiveness evidence, and rollback plans.
6. Track progress, dependencies, blockers, escalations, and residual risk.
7. Close work only when evidence proves the change works as intended.

This topic belongs to the **Prevention and Improvements** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact classification, and Incident Command through investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvements, and response drills.

**After this lesson, you can:**

- Turn a finding into an action item with an outcome, scope, and evidence.
- Distinguish an accountable owner from an assignee, contributor, reviewer, and risk approver.
- Break large actions into milestones delivering independent value.
- Set realistic due dates grounded in capacity, dependencies, and review checkpoints.
- Design a workflow from `proposed` through `verified/done`, including `blocked` and `accepted risk`.
- Run reviews, escalations, and handovers so actions never lose ownership.

## 1. From Lessons to Verifiable Changes

Postmortems produce several types of outputs. Not every line under "lessons learned" should immediately become a ticket.

| Output | Example | Next Step |
|---|---|---|
| **Observation** | Alert fired after queue oldest age already breached the deadline. | Check evidence and identify detection gaps. |
| **Finding** | Dashboard shows only aggregate queue depth without per-tenant breakdown. | Confirm this condition masked impact. |
| **Risk statement** | A tenant burst can starve other tenants before on-call notices. | Evaluate scope/residual risk and choose controls. |
| **Decision** | Add per-tenant oldest-age signals and paging for critical queues. | Record owner, priority, deadline, and approval. |
| **Action item** | Instrument per-tenant queue age; alert when deadline budget breaches; test with burst load. | Enter workflow and assign execution. |
| **Evidence** | Dashboard, alert test, game day, and service-owner review. | Verifier confirms acceptance. |

### 1.1. Do Not Turn Every Observation into a Ticket

An observation may simply provide context rather than a defect to fix. Before creating an action, ask:

1. Does the observation have clear evidence or a reliable source?
2. Does it reveal a failure mechanism, control gap, or unmanaged impact?
3. Does a risk owner own this risk?
4. Is there a concrete action that alters likelihood, impact, detection, or recovery?
5. Can the action be verified via tests, metrics, exercises, or audits?

If unclear, open a **timeboxed investigation/spike task** with specific questions. Never pretend you already know the solution.

### 1.2. Preserve Provenance Links

Action items should link to:

- Incident ID and postmortem.
- Finding ID or evidence references.
- Risk statement and failure mechanism.
- Decision record, if trade-offs were decided.
- Parent initiative/epic and related actions.

When merging an action with another postmortem's action, retain all source links. Otherwise, the organization loses visibility into **which risks are being addressed and which incidents still depend on that work**.

## 2. Write Action Items by Outcome, Not Slogans

An action item must describe an observable change. A helpful structure:

> **Verb + object + scope + desired outcome + verification method.**

Examples:

| Vague Statement | Clearer Action Item |
|---|---|
| Improve retries. | Enforce per-logical-operation retry budget for payment calls honoring deadlines and idempotency; test timeout/429 so attempts stay within limit. |
| Add monitoring. | Emit oldest pending age by queue/priority and alert before jobs miss deadlines; verify alert routing in a game day. |
| Increase resilience. | Isolate payment worker pools from recommendation workloads using concurrency budgets; inject provider latency and confirm checkout keeps headroom. |
| Improve runbook. | Add steps to check accepted/pending/unknown payment outcomes, reconciliation owner, and rules against telling users to retry. |
| Train on-call. | Run drills for dependency timeout and payment unknown scenarios; responders must identify Incident Commander, keep stable references, and escalate per rubric. |

### 2.1. One Action Item, One Primary Outcome

Avoid tickets bundling unrelated goals:

> "Optimize DB, swap broker, add dashboards, update runbooks, and train on-call."

Split into separate actions linked under one parent risk/epic. Each action then has:

- An owner with matching expertise.
- Its own estimate and deadline.
- Its own acceptance criteria.
- Explicit dependencies.
- Independent status and evidence.

### 2.2. Use Verifiable Verbs

Strong verbs include:

- **Instrument:** add metrics/events/tracing with explicit semantics.
- **Enforce:** apply a guard, config, or policy.
- **Isolate:** bound resources or failure domains.
- **Validate:** verify contracts, configs, or invariants.
- **Automate:** automate a step with clear inputs and outputs.
- **Reconcile:** cross-check two specified data sources.
- **Exercise:** rehearse a scenario against a rubric.
- **Document:** record decisions/runbooks with owners, triggers, and procedures.
- **Measure:** establish baselines, targets, and data sources.

Words like "improve," "optimize," or "harden" belong only in initiative-level titles where descriptions specify concrete outcomes.

## 3. Complete Structure of an Action Item

An action record needs enough fields so assignees understand the work, managers can track it, and verifiers can confirm it.

| Field | Required Content |
|---|---|
| **ID/title** | Unique ID and verb-led title. |
| **Source** | Incident, finding, evidence, and decision links. |
| **Problem/risk** | Conditions, failure mechanism, impact, and residual risk. |
| **Objective** | Prevention, mitigation, detection, recovery, or operational readiness. |
| **Scope** | Service, region, tenant, route, dataset, environment. |
| **Outcome** | System/user state required after the action. |
| **Owner** | One accountable owner. |
| **Contributors** | People/teams executing dependent parts. |
| **Reviewer/approver** | Technical reviewer or impact approver. |
| **Priority/due date** | Priority tier and committed milestone. |
| **Estimate/dependencies** | Effort, calendar time, blockers, and predecessors. |
| **Acceptance criteria** | Testable completion conditions. |
| **Effectiveness measure** | How risk reduction is confirmed. |
| **Evidence** | PRs, tests, dashboards, game days, audits, or sign-offs. |
| **Residual risk** | Unaddressed remainder, accepting owner, and review date. |

### 3.1. Short Title and Detailed Description

**Title:** "Alert on overdue payment outcomes by provider and region."

**Description:**

- Source: `INC-PAY-184`, `FIND-07`.
- Risk: accepted payments can stay pending past deadline while dashboards only watch HTTP 5xx.
- Outcome: on-call sees count, age, and cohort of unknown outcomes before support escalates.
- Scope: payment service, provider, region, and logical operation.
- Acceptance: metric has explicit denominator/semantics; alert has owner/runbook; test producing an overdue operation triggers the right alert.
- Verifier: payment service owner + observability reviewer.

### 3.2. Never Put Sensitive Data in Tickets

Evidence links must point to access-controlled systems. Never paste raw payment tokens, passwords, secrets, customer PII, or sensitive log lines into descriptions. Use incident IDs, authorized trace IDs, aggregate evidence, and protected links.

## 4. Breaking Large Actions into Tasks and Milestones

Oversized actions are hard to estimate, hard to assign ownership, and prone to dragging on. Break work down by **verifiable outcomes**, not merely by files or coding steps.

### 4.1. When to Break Work Down

- Effort exceeds one iteration or spans multiple teams.
- Multiple deliverables can release independently.
- Risk can be lowered incrementally in phases.
- One part awaits vendor/approval while another can start immediately.
- Different parts carry different acceptance criteria.
- Progress cannot be tracked meaningfully beyond a single "80% done" ticket.

### 4.2. Example: Improving Payment Reconciliation

Parent initiative: **Ensure timed-out payment transactions reach a final determined state**.

| Milestone | Outcome | Dependency | Verifier |
|---|---|---|---|
| M1 — Stable reference | Every logical payment operation carries a stable reference across retries. | API/data contract | Payment owner |
| M2 — Durable pending state | Timeout after submit transitions to pending/unknown rather than auto-failing. | M1, schema review | Data owner |
| M3 — Reconciliation worker | Queries provider and updates final state idempotently. | M1, M2, provider contract | Payment/data owner |
| M4 — Detection | Alerts on overdue unknown outcomes by provider/region. | M2, M3 telemetry | Observability owner |
| M5 — Operational readiness | Runbook and game day for timeout-after-capture. | M1–M4 | Reliability lead |

Each milestone can have its own ticket, owner, and due date. The parent initiative keeps one accountable owner coordinating the whole effort.

### 4.3. Slice Vertically When Possible

A vertical slice delivers one small end-to-end flow—say, one provider/region with stable reference, reconciliation, and alerts. It produces evidence sooner than finishing the entire schema, then the entire worker, then all dashboards before any flow runs end-to-end.

### 4.4. Milestones Do Not Hide Incomplete Actions

If M1 finishes while M2–M5 remain open, the parent initiative stays open. Report clearly which slice of risk fell and what remains. Never mark the parent Done because the first milestone shipped.

## 5. Drawing Boundaries Between Task, Milestone, Epic, and Risk

| Type | Use When | Example |
|---|---|---|
| **Risk** | Describing what can go wrong and its impact. | Payment timeout can leave transactions in an unknown state. |
| **Action/task** | A single change with its own owner and acceptance. | Add stable operation reference to payment requests. |
| **Milestone** | An intermediate outcome in a larger plan. | Reconciliation worker resolves provider timeouts idempotently. |
| **Epic/initiative** | Grouping multiple actions sharing one goal. | Payment outcome correctness. |
| **Program** | Coordinating multiple initiatives/cross-service outcomes. | Transaction-processing reliability improvement. |

A single task should not stand in for an entire risk when it addresses only one slice. Use links and parent-child relations to preserve structure and roll up progress.

## 6. Designating an Accountable Owner

Every action item requires **one end-to-end accountable owner**. This person ensures the work has a plan, stays coordinated, receives updates, and reaches verification. They do not necessarily write or execute every change themselves.

### 6.1. What the Owner Is Responsible For

- Understanding the risk/finding and target outcome.
- Confirming scope, estimates, and dependencies.
- Securing needed contributors and reviewers.
- Getting the work into capacity plans.
- Proactively updating progress and blockers.
- Seeking decisions when scope, priority, or deadlines shift.
- Assembling evidence and engaging the verifier.
- Formally handing over ownership if stepping away.

### 6.2. Pick Owners by Control Authority

Select someone/role with:

- Access and coordination authority over the relevant systems.
- Enough technical/domain knowledge to understand the outcome and risk.
- Ability to mobilize contributors.
- Time/capacity to track progress.
- Escalation paths to decision makers.

Do not default to assigning every action to the postmortem author, Incident Commander, or whoever applied the mitigation. Owners should sit in the group **capable of sustaining the long-term control**.

### 6.3. One Owner, Many Contributors

For example, changing a retry contract might involve:

- Payment service owner: accountable owner.
- API gateway engineer: contributor.
- Mobile team: contributor for client retries.
- SRE: reviewer for deadlines/budgets and observability.
- Data owner: approver if transaction states change.
- Reliability lead: verifier in the game day.

Specify real names/roles and teams in the tracker. "Backend team" can be a contributor group, yet there must be one named accountable owner.

### 6.4. Owners Are Not Persons at Fault

Accountability here means **responsibility to get the change implemented and verified**. It is never a punitive label on someone involved in the incident. Postmortems still examine systemic conditions, tooling, processes, workloads, and decisions at the time.

## 7. Distinguishing Owner, Assignee, Contributor, Reviewer, and Approver

Work-tracking tools use varying field labels, yet roles must be consistent.

| Role | Answers the Question | Responsibility |
|---|---|---|
| **Accountable owner** | Who ensures the action finishes? | One person accountable end-to-end. |
| **Assignee/implementer** | Who is executing a specific piece of work? | Code, config, tests, documentation. |
| **Contributor** | Who supplies a component or dependency? | Domain/implementation support. |
| **Reviewer** | Who checks technical quality and risk? | Reviews design, PRs, tests, rollouts. |
| **Approver** | Who has authority to approve changes/impact? | Business, data, security, change authority. |
| **Verifier** | Who confirms acceptance/effectiveness? | Independent evidence verification as needed. |
| **Risk owner** | Who holds authority to accept residual risk? | Accepts, monitors, and reviews risk. |

One person can wear multiple hats on small actions, yet **the accountable owner must be unique**. For critical changes, separate the implementer from the verifier for independent checks.

## 8. RACI and Decision Rights

RACI helps when actions span multiple teams:

- **R — Responsible:** executes the work.
- **A — Accountable:** ultimately accountable; ideally one `A` per deliverable.
- **C — Consulted:** consulted before decisions.
- **I — Informed:** updated on progress/results.

### 8.1. Example RACI for a Payment Retry Action

| Work Package | Payment Owner | API Platform | SRE | Data Owner | Product |
|---|---|---|---|---|---|
| Finalize retry contract | A/R | R | C | C | I |
| Gateway propagation | A | R | C | I | I |
| Retry budget metrics/alerts | A | C | R | C | I |
| Unknown state/reconciliation | A | C | C | R | C |
| Game day | A | R | R | R | I |
| Accept residual business risk | C | I | C | C | A/R per policy |

RACI must reflect real organizational authority. Never assign `A` to a group lacking power to allocate capacity or accept risk.

### 8.2. Clarify Decision Rights Before Blockers Hit

Record upfront:

- Who approves scope and technical design?
- Who can change deadlines?
- Who allocates capacity when reliability competes with features?
- Who approves data/security/business impacts?
- Who accepts residual risk?
- When teams disagree, who resolves escalations and in how long?

Without clear decision owners, actions stall even when implementers are ready.

## 9. Assigning with Confirmation, Not Just Tagging a Name

Assigning a ticket does not mean the recipient committed. Before moving work to committed status:

1. Owner understands risk, outcome, and scope.
2. Owner confirms authority and coordination capability.
3. Estimates and unknowns are discussed.
4. Contributors and reviewers are identified.
5. Capacity and due date are agreed upon.
6. Acceptance criteria and verifier are agreed upon.
7. Blocker and decision paths are clear.

If the proposed owner lacks capacity, renegotiate owner, priority, or deadline. **Never use ticket assignment to offload management risk onto an individual.**

## 10. Estimating Effort and Calendar Time

An action might take three days of coding yet four calendar weeks due to reviews, release windows, vendors, or migrations. Separate:

- **Effort:** total active working time across roles.
- **Elapsed/calendar time:** time from start until ready for acceptance.
- **Wait time:** waiting for approvals, dependencies, vendors, or release windows.
- **Validation time:** time for tests, canaries, game days, and observation.
- **Ongoing effort:** upkeep required after completion.

### 10.1. Work-Breakdown Estimates

Example: adding an overdue-payment alert:

| Work Package | Role | Effort | Dependency |
|---|---|---:|---|
| Finalize metric semantics & deadline | Payment owner + product | 1 day | Business rule |
| Instrument event/counter | Payment engineer | 2 days | Metric contract |
| Dashboard/query | Observability engineer | 1 day | Metric available |
| Alert rule and routing | SRE | 1 day | Owner/on-call route |
| Integration test/game day | Payment + SRE | 1.5 days | Alert deployed |
| Review and rollout | Service owner | 0.5 days | Tests pass |

Total effort is 7 person-days, yet with parallel work and an early metric contract, calendar time could be under 7 days. If agreeing on the business rule takes a week, calendar time stretches longer.

### 10.2. Do Not Sum Effort as If Everything Runs Serially

When two contributors work in parallel, total effort does not equal elapsed time. Conversely, one bottlenecked contributor handling many actions creates queues that inflate calendar time. Use work breakdowns and dependency graphs to find the critical path.

### 10.3. Estimate Ranges and Confidence

Record:

- Best case: if dependencies/assumptions hold.
- Most likely: based on current understanding.
- Worst credible case: if migration/compatibility issues arise.
- Confidence: high/medium/low and why.
- Spike: open questions to resolve before tightening estimates.

Example: 5–8 engineer-days, 2–4 calendar weeks, medium confidence because provider API support for lookup by idempotency reference is unverified.

## 11. Setting Committable Due Dates

Due dates should never be set by adding an arbitrary offset to the postmortem date. Weigh:

1. Risk/priority and cost of delay.
2. Actual capacity of owner and contributors.
3. Estimate ranges and uncertainty.
4. Dependencies and critical path.
5. Change/release windows.
6. Test, validation, and monitoring time.
7. Business events or mandatory deadlines.
8. Other already-committed work.

### 11.1. Target Date, Due Date, and Review Date

| Milestone | Meaning |
|---|---|
| **Target date** | Planning target, adjustable as estimates evolve. |
| **Committed due date** | Deadline confirmed by owner/team after checking capacity and dependencies. |
| **Milestone date** | Intermediate verifiable outcome date. |
| **Review date** | Date to revisit residual risk, priority, or accepted risk. |
| **Expiry date** | End date for a temporary control or risk acceptance. |

Never substitute a review date for a due date. A risk may need review next week while the systemic action completes in a month.

### 11.2. Risk-Based Due Dates

An urgent action may require:

- Temporary mitigation within days.
- Alerts/visibility within a week.
- Systemic fix over one or more iterations.
- Game day before removing the temporary guard.

Specify each milestone rather than a single distant due date that leaves risk unmitigated while waiting.

### 11.3. Avoid Fake Deadlines

If vendor lead times or migration risks are unknown:

- Assign a timeboxed spike.
- Set a decision checkpoint.
- Record an estimate range.
- Place an interim guard.
- Lock the committed date once dependencies are confirmed.

A clean-looking date unsupported by capacity or dependency plans is not a credible commitment.

## 12. Capacity Planning and WIP Limits

Post-incident actions compete with feature work, maintenance, and operational support. When every action is marked urgent, nothing is truly prioritized.

### 12.1. Checking Owner Capacity

Account for:

- On-call/incident rotations.
- Operational support and planned maintenance.
- Leave/availability.
- Review load.
- Concurrent initiatives.
- Specialized skills held by only a few engineers.
- Testing/release time.

Never plan 100% of capacity for delivery when teams also carry operational duties. Use real historical throughput and reserve buffers for variance.

### 12.2. WIP Limits

Limiting concurrent `In Progress` actions cuts context switching and cycle time:

- One owner should not run too many high-priority actions simultaneously.
- Keep a separate queue for `Proposed`/`Planned` so capacity is not overcommitted.
- Push nearly finished work through verification before starting new items.
- Bring blockers to review instead of letting stagnant tickets pile up "in progress."

WIP limits manage flow—they are never an excuse to ignore mandatory risks.

### 12.3. Reserving Capacity for Reliability

Organizations can allocate quarterly capacity or reserve by service risk profile based on:

- Residual risk and high-priority actions.
- Incident recurrence and blast-radius trends.
- Overdue/blocked action counts.
- Platform/shared controls unlocking multiple services.
- Peak seasons or release calendars.

If an action lacks capacity, escalate the trade-off or log formal risk acceptance per policy—never leave a ticket sitting `Planned` forever.

## 13. Dependency Mapping and Critical Path

Actions can depend on:

- Business/data contract decisions.
- APIs or schemas from other services.
- Platform capabilities.
- Vendor support or quotas.
- Security/privacy reviews.
- Change windows.
- Telemetry pipelines.
- Test environments or sandboxes.

### 13.1. Dependency Record

Every dependency needs:

| Field | Example |
|---|---|
| Dependency | Provider must support status lookup by stable reference. |
| Owner | Vendor integration lead. |
| Needed by | Dec 15. |
| Status | Requested / confirmed / blocked. |
| Impact if late | Reconciliation worker cannot complete. |
| Workaround | Quarantine unknown outcomes and run controlled manual reconciliation. |
| Escalation | Vendor manager after 3 days with no response. |

### 13.2. Predecessors and Successors

- **Predecessor:** work that must finish first.
- **Successor:** work depending on the current action's outcome.
- **Parallelizable work:** tasks that can advance concurrently without rework.
- **Critical path:** the chain dictating earliest possible completion.

Never log a generic dependency like "waiting on platform." Record the exact deliverable, owner, due date, and acceptance criteria.

### 13.3. Breaking Dependency Cycles

If A waits on B, B waits on C, and C waits on A:

1. Identify which decision is genuinely blocking.
2. Create a minimal contract or prototype.
3. Designate a decision owner.
4. Separate parts deployable independently.
5. Set short checkpoints to break the cycle.

### 13.4. Interim Controls When Dependencies Slip

If a long-term fix awaits a vendor or migration:

- Define a temporary control.
- Assign an owner operating the control.
- Set an expiry/review date.
- Define rollback/escalation triggers.
- Evaluate side effects and residual risk.

Track interim controls as real work items, not buried comments.

## 14. Acceptance Criteria: Defining Done Before Starting

Action items must state **what must hold true to pass acceptance**. Writing criteria near the end invites relaxing them just to close tickets.

### 14.1. Acceptance Template

> When **[condition/event]**, the system must **[behavior]** across **[scope]**, within **[threshold/time window]**, without violating **[guardrail]**. Evidence is **[test/metric/exercise]**, confirmed by **[verifier]**.

Example:

> When the provider returns 429 or times out, the payment service sends no more than the approved retry budget per logical operation; the stable idempotency reference persists across attempts; unknown outcomes are recorded durably and reconciliation can determine final state. Integration tests and a game day must prove zero duplicate payment effects.

### 14.2. Acceptance Layers

| Layer | Question | Evidence |
|---|---|---|
| **Functional** | Does new logic honor the contract? | Unit/integration/contract tests. |
| **Data correctness** | Zero lost, duplicate, or invalid state? | Ledger reconciliation, invariants, audits. |
| **Performance/capacity** | Are latency and headroom preserved? | Load tests, saturation metrics, benchmarks. |
| **Security/privacy** | Are permissions and data protected? | Security reviews, access tests, audits. |
| **Operational** | Can on-call use it? | Runbook exercises, alert routing tests. |
| **Rollout/recovery** | Can it canary and roll back safely? | Deployment tests, rollback drills. |
| **Effectiveness** | Did the underlying risk shrink? | Game days, production observation, trends. |

Not every action needs all layers. Select layers matching the risk statement and explain why.

### 14.3. Acceptance Criteria Differ from Task Checklists

Checklists describe steps taken; acceptance describes the final outcome. "Create dashboard," "merge PR," and "write runbook" are deliverables—they do not prove the dashboard is accurate, the code is safe, or the runbook works.

### 14.4. Do Not Use "No More Incidents" as Sole Acceptance

Incidents can be rare. Acceptance should verify controls via tests, game days, and leading indicators. Recurrence trends provide lagging evidence tracked over time.

## 15. Effectiveness Evidence and Verifiers

Implementation complete does not mean risk reduced. Someone qualified must confirm appropriate evidence.

### 15.1. Types of Evidence

- Test outputs showing scenario, expected/actual, and environment.
- PR/config/deployment references.
- Before-and-after dashboards/metrics.
- Alert tests and notification routes.
- Game day reports.
- Reconciliation/audit results.
- Runbook exercises and rubrics.
- Business/security/data sign-offs.
- Production observations over a representative window.

### 15.2. Verifiers Need Appropriate Independence

For minor actions, owners can verify unit tests themselves. For changes with data, security, or financial impact, assign an independent verifier/approver and stronger evidence. Avoid letting the sole implementer decide every criterion passed.

### 15.3. Questions Evidence Must Answer

1. What changed?
2. Where and to which cohorts did it apply?
3. Under what conditions was it tested?
4. Expected vs. actual results?
5. Any side effects or uncovered scope?
6. What residual risk remains?
7. Who verified and on what date?

### 15.4. When Evidence Is Insufficient

Keep the state in `Verifying` or move back to `In Progress`. Document what remains unverified, the owner, and next review. Never weaken acceptance after a test fails just to close the action; if scope or approach changes, log a decision record with approval.

## 16. Action Item State Workflow

A clear workflow distinguishes proposals, committed work, deployed changes, and verified outcomes.

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Triaged: Risk / scope reviewed
    Triaged --> Planned: Owner + due date + acceptance
    Planned --> InProgress: Capacity committed
    InProgress --> Blocked: Dependency / decision unavailable
    Blocked --> InProgress: Blocker resolved
    InProgress --> Implemented: Change deployed
    Implemented --> Verifying: Acceptance evidence collected
    Verifying --> Done: Verifier approves
    Verifying --> InProgress: Criteria not met
    Triaged --> AcceptedRisk: Authorized risk decision
    Planned --> AcceptedRisk: Authorized risk decision
    AcceptedRisk --> Triaged: Reassessment / risk changes
    Done --> [*]
~~~

### 16.1. State Definitions

| State | Meaning | Entry Condition |
|---|---|---|
| **Proposed** | Finding generated a proposal, uncommitted. | Initial source/finding exists. |
| **Triaged** | Risk, scope, objective, and priority confirmed. | Rationale and decision recorded. |
| **Planned** | Owner, due date, estimate, acceptance, and dependencies set. | Capacity/roadmap reviewed. |
| **In Progress** | Active work underway. | Owner/contributors started. |
| **Blocked** | Cannot progress due to a concrete blocker. | Blocker, owner, and next review recorded. |
| **Implemented** | Change deployed to intended scope. | Implementation evidence recorded. |
| **Verifying** | Testing acceptance/effectiveness. | Tests/metrics/game day running. |
| **Done** | Acceptance met and verifier confirmed. | Evidence stored, residual risk recorded. |
| **Accepted Risk** | Authorized decision to defer/not execute action. | Rationale, approver, expiry/review recorded. |
| **Cancelled/Merged** | No longer separate or replaced. | Link and rationale recorded. |

### 16.2. Do Not Skip States

- `Proposed` does not mean committed.
- `Planned` does not mean started.
- `Implemented` does not mean effectiveness verified.
- `Blocked` does not mean stop tracking.
- `Accepted Risk` does not mean risk vanished.
- `Done` does not mean all related follow-ups finished.

### 16.3. States Need Timestamps

Maintain timestamps:

- `created_at` / `triaged_at` / `planned_at`.
- `started_at` / `blocked_at` / `unblocked_at`.
- `implemented_at` / `verifying_at` / `verified_at`.
- `due_at` / `completed_at` / `accepted_risk_until`.

Timestamps enable analyzing lead time, cycle time, blocked duration, and aging. Use a consistent timezone; log who changed state and why.

## 17. Review Cadence and Tracking Mechanisms

Action items need reviews matched to their risk level, not just when the next postmortem happens.

| Cadence | Review Content | Typical Participants |
|---|---|---|
| **Daily during incident/critical follow-up** | Containment, urgent actions, owners, blockers, 24–72h risks. | IC / service owner / SRE. |
| **Weekly** | High-priority actions, due dates, blocked items, capacity, escalations. | Action owners / team leads. |
| **Monthly** | Portfolio, overdue risk, dependency conflicts, evidence verification. | Reliability lead / engineering managers. |
| **Quarterly** | Recurrence, control effectiveness, accepted risks, roadmap/capacity. | Service owners / leadership / risk owners. |
| **After major changes/new incidents** | Reassess assumptions, scope, priorities, and controls. | Owner + relevant reviewers/approvers. |

### 17.1. Weekly Review Agenda

1. P1/high actions due before the next review.
2. Overdue or soon-to-be-overdue actions.
3. Blockers and pending decisions.
4. Owner/contributor capacity and WIP.
5. Acceptance/evidence needing a verifier.
6. Expiring interim controls.
7. New risks or incident recurrences.
8. Actions eligible to merge, close, or re-triage.

### 17.2. Review by Exception

Do not read every ticket aloud in meetings. Dashboards/list views should highlight:

- High/critical priority.
- Due soon or overdue.
- Blocked past policy limits.
- Stale with no recent updates.
- Unconfirmed owner.
- `Implemented` yet not `Verifying`.
- Expiring accepted risks.

Keep meetings focused on **decisions, dependencies, and risk**, not reading descriptions.

### 17.3. Asynchronous Updates

A concise update should answer:

~~~text
Action:
Owner:
State:
Completed since last update:
Next deliverable:
Due date:
Blocker / decision needed:
Risk while waiting:
Evidence:
Next review:
~~~

Never write "80% complete" without milestones or evidence. State completed deliverables and remaining work explicitly.

## 18. Managing Blockers and Escalation

`Blocked` is a state to manage actively, not a reason for an action to drop off the radar.

### 18.1. Blocker Categories

| Blocker Type | Example | How to Handle |
|---|---|---|
| **Technical unknown** | Unsure whether provider supports idempotency lookup. | Timeboxed spike/POC with an assigned owner. |
| **Dependency** | Awaiting schema/API from another team. | Log deliverable, owner, needed-by date. |
| **Capacity** | Owner pulled into another incident. | Replan, swap owner, or escalate priority trade-off. |
| **Approval** | Awaiting security/business sign-off. | Identify decision owner and decision deadline. |
| **Environment** | Missing sandbox or load-test environment. | Create safe test alternative or request capacity. |
| **Vendor** | Awaiting support, quota, or contract. | Vendor owner, escalation path, interim control. |
| **Scope conflict** | Two teams disagree on behavior. | Decision record and escalation to service/product owner. |

### 18.2. Blocker Record

Each blocker records:

- What is blocking?
- Since when?
- Who can unblock it?
- Which decision/deliverable is required?
- By when is an answer needed?
- Consequence of delay?
- Which interim control is active?
- Next escalation/review time?

### 18.3. Time- and Risk-Based Escalation

Example policy:

- Critical blocker threatening a hard deadline: escalate immediately to the decision owner.
- High-risk action blocked across one review cycle: escalate to engineering/service lead.
- Dependency unresponsive within internal SLA: escalate to manager/partner owner.
- Due date at risk of slipping: warn before missing it, with options and impact.

Exact intervals are defined by the organization; never apply one identical SLA to every action.

### 18.4. Escalation Is Not Blame

An escalation message should state:

1. Affected risk/action.
2. Blocker and evidence.
3. Schedule impact on the due date.
4. Options (re-scope, capacity, alternate design, interim guard).
5. Who must decide and by when.

Never send just "team X is slow." The goal is removing obstacles and clarifying trade-offs.

## 19. Handling Scope, Priority, and Deadline Changes

Estimates can evolve during execution. Update transparently rather than letting old deadlines quietly go overdue without explanation.

### 19.1. When Scope Expands

- Split added scope into a new action or milestone.
- Update risk/benefit and estimates.
- Check whether the original action's acceptance changes.
- Request approval if contracts, data, or business outcomes change.
- Retain links to the parent risk/initiative.

### 19.2. When Deadlines Must Move

The owner proposes before the due date when possible, detailing:

- Rationale and new evidence.
- Work already completed.
- Remaining effort and calendar time.
- Dependencies/blockers.
- Risk during the extension.
- Interim controls.
- New date and approver.

Never quietly overwrite due dates. Change history is part of the audit trail.

### 19.3. When Priority Drops

Record:

- Which risk decreased?
- Did another action replace the control?
- Which assumptions changed?
- Who accepts the residual risk?
- Which items moved ahead?

Lower priority does not mean the original finding was wrong; risk context may have evolved.

### 19.4. When an Action Is No Longer Appropriate

Cancel or merge when:

- The finding is proven invalid.
- Another action already addressed the same risk.
- A new design renders the action unnecessary.
- Risk is formally accepted by an authorized owner.

Always log rationale and replacement links. Never delete actions just to tidy up dashboards.

## 20. Closing Action Items with Evidence

An action should move to `Done` only when:

1. The change deployed to the exact scope.
2. Acceptance criteria passed.
3. The designated verifier confirmed.
4. Evidence is stored and retrievable.
5. Runbooks, monitoring, and ownership are updated if needed.
6. Rollback or fallback was tested where appropriate.
7. Residual risk and ongoing control owner are recorded.

### 20.1. Closing an Action Differs from Closing a Risk

An action can finish while residual risk remains. For instance, an overdue-job alert is deployed; queue backlogs can still happen, yet the team catches them sooner. The risk register should reflect **risk reduced in detectability**, not "risk resolved" when likelihood and impact did not change.

### 20.2. Closing Parent Initiatives

A parent initiative is `Done` only when:

- All mandatory milestones pass.
- Dependencies integrate cleanly.
- End-to-end acceptance passes.
- Required business/data/technical sign-offs are collected.
- Residual risk is recorded and accepted by proper authority.
- Ongoing ownership is handed over.

If a milestone is deferred, keep the parent open or formally re-scope it via a decision record.

### 20.3. Post-Completion Handover

Hand over:

- Control owner and on-call owner.
- Runbook, dashboard, and alert links.
- Maintenance, renewal, and review cadence.
- Known limitations and residual risk.
- Rollback/disable procedures.
- Expiries of temporary controls.

Never leave the original implementer as the only person who knows how to run the control.

## 21. Accepted Risk and Temporary Controls

Not every action can finish immediately. When the organization decides to accept residual risk, create a formal record.

### 21.1. Risk Acceptance Record

- Risk statement and scope.
- Existing controls and residual risk.
- Reason for deferring/not executing the action.
- Authorized acceptor.
- Risk tracker/monitor.
- Expiry/review date.
- Reopen triggers.
- Interim controls and owner.

### 21.2. Temporary Controls Need a Lifecycle

Example: pausing batch jobs during peak hours:

- Who can toggle it on/off?
- What conditions permit removal?
- When must it be reviewed?
- Are there backlog side effects?
- Who owns draining the queue?
- What alert fires if the control expires?

A temporary control lacking an expiry turns into operational debt.

### 21.3. Do Not Turn Blocked into Accepted Risk

`Blocked` means an action is stuck and needs unblocking. `Accepted Risk` is an authorized decision to defer or skip the action for a period. These are distinct states with distinct governance.

## 22. Measuring Action Item Execution Quality

An action program can produce many tickets while delivering little real change. Track **flow, ownership, aging, verification, and risk outcomes** to gauge execution health.

| Metric | Question | Interpretation |
|---|---|---|
| **Owner coverage** | How many actions have an accountable owner? | Low ratio indicates unready work. |
| **Acceptance coverage** | How many actions define acceptance criteria? | Without criteria, verification fails. |
| **Due-date coverage** | How many committed actions have due dates? | Measure only triaged/planned actions. |
| **Action aging** | How long do actions sit in each state? | Separate proposed age from committed work age. |
| **Cycle time** | How long from `In Progress` to `Done`? | Segment by objective, priority, and size. |
| **Blocked time** | How long are actions `Blocked`? | Reveals dependency or decision bottlenecks. |
| **Overdue rate** | Share of committed actions past due? | Weight by risk and priority. |
| **Verification rate** | Share of `Done` actions with evidence/verifier? | Never rely on `Done` state alone. |
| **Reopen rate** | Share reopened after failing acceptance? | Can indicate weak criteria or implementation. |
| **Time to first risk reduction** | How soon is the first guard active? | Useful when systemic fixes take long. |
| **Residual risk trend** | Is remaining risk dropping? | Requires linking actions to a risk register. |

### 22.1. Explicit Denominator Definitions

Example owner coverage:

\[
\text{Owner coverage}=
\frac{\text{Committed actions with accountable owner}}
{\text{Total committed actions}}
\]

Do not mix un-triaged proposed ideas into the denominator if measuring commitment quality. Report unowned proposed items separately to monitor intake.

### 22.2. Cycle Time vs. Lead Time

- **Lead time:** from finding/action creation to `Done`.
- **Cycle time:** from starting active work to `Done`.
- **Blocked time:** total time spent in `Blocked`.
- **Verification time:** from `Implemented` to `Done`.

Long lead time with short cycle time points to triage/capacity queues. Long verification time points to acceptance/evidence or test-environment bottlenecks.

### 22.3. Do Not Use KPIs to Punish Owners

Action items vary widely in complexity and dependencies. Use metrics to find systemic bottlenecks, not to rank individuals or create perverse incentives to:

- Downgrade priority of hard tasks.
- Set unrealistic due dates.
- Shuffle states to hide aging.
- Close tickets without evidence.
- Skip recording findings to protect KPIs.

### 22.4. Measure Risk-Weighted Backlogs

Raw overdue counts equate minor cleanup tasks with data-integrity risks. Also report:

- Count/score of overdue high-risk actions.
- Exposure duration while waiting.
- Risk owners and interim controls.
- Escalation/review dates.
- Actions blocked by the same dependency.

## 23. Illustrative PromQL for Action Workflows

Metric names below are **hypothetical**. Export them from an issue tracker or reporting pipeline and verify labels, update cadence, state semantics, and denominators. Prometheus does not natively understand ticket lifecycles.

### 23.1. Action Counts by State and Priority

~~~promql
sum by (state, priority, objective) (
  action_items
)

sum by (owner_team, priority) (
  action_items_overdue
)

sum by (owner_team, blocker_type) (
  action_items{state="blocked"}
)
~~~

If `action_items` is a state gauge, count each action exactly once in its current state. Never export both current and historical states into the same series.

### 23.2. Owner and Acceptance Coverage

~~~promql
sum by (objective) (
  action_items{committed="true", accountable_owner="assigned"}
)
/
clamp_min(
  sum by (objective) (
    action_items{committed="true"}
  ),
  0.000001
)

sum by (objective) (
  action_items{acceptance="defined"}
)
/
clamp_min(
  sum by (objective) (
    action_items{state=~"planned|in_progress|blocked|implemented|verifying|done"}
  ),
  0.000001
)
~~~

Denominators must share exact scope and snapshot timing. When zero, display no-data. Individual owner names increase cardinality; prefer teams or roles.

### 23.3. Cycle Time and Blocked Duration

~~~promql
histogram_quantile(
  0.50,
  sum by (le, priority, objective) (
    rate(action_cycle_time_seconds_bucket[30d])
  )
)

histogram_quantile(
  0.90,
  sum by (le, blocker_type) (
    rate(action_blocked_duration_seconds_bucket[30d])
  )
)
~~~

Histograms must emit accurate transition events with one observation per completed cycle. For reopened actions, decide consistently whether to start a new cycle or preserve original lead time.

### 23.4. Verification Backlog

~~~promql
sum by (objective, owner_team) (
  action_items{state="implemented"}
)

sum by (objective, owner_team) (
  action_items{state="verifying"}
)

sum by (objective) (
  action_items{state="done", verification="missing"}
)
~~~

`Done` with `verification="missing"` is a data-quality/process exception requiring review rather than a normal metric.

## 24. SQL for Tracking Owners, Due Dates, and State Transitions

Queries below use a **hypothetical PostgreSQL schema**:

- `action_items`: `action_id, title, incident_id, objective, priority, state, accountable_owner, owner_team, created_at, planned_at, started_at, due_at, implemented_at, verified_at, completed_at, accepted_risk_until`.
- `action_state_events`: `action_id, from_state, to_state, changed_at, changed_by, reason, blocker_type`.

### 24.1. Actions Missing Owners or Due Dates

~~~sql
SELECT
    action_id,
    title,
    objective,
    priority,
    state,
    accountable_owner,
    due_at
FROM action_items
WHERE state IN (
    'planned', 'in_progress', 'blocked',
    'implemented', 'verifying'
)
  AND (
      accountable_owner IS NULL
      OR due_at IS NULL
  )
ORDER BY priority, created_at;
~~~

This is an exception report. Approved exceptions may exist, yet require documented rationale and resolution dates rather than silent neglect.

### 24.2. Overdue Actions and Days Late

~~~sql
SELECT
    action_id,
    title,
    priority,
    state,
    accountable_owner,
    due_at,
    CURRENT_DATE - due_at::date AS days_overdue
FROM action_items
WHERE state NOT IN ('done', 'cancelled', 'merged', 'accepted_risk')
  AND due_at < CURRENT_TIMESTAMP
ORDER BY
    CASE priority
      WHEN 'critical' THEN 1
      WHEN 'high' THEN 2
      WHEN 'medium' THEN 3
      ELSE 4
    END,
    days_overdue DESC;
~~~

`Blocked` actions remain in this report because blockers do not erase residual risk. Include blocker owner and review date in detailed reports.

### 24.3. Duration in Each State

~~~sql
SELECT
    action_id,
    to_state,
    changed_at,
    LEAD(changed_at) OVER (
      PARTITION BY action_id
      ORDER BY changed_at
    ) AS next_transition_at,
    EXTRACT(
      EPOCH FROM (
        LEAD(changed_at) OVER (
          PARTITION BY action_id
          ORDER BY changed_at
        ) - changed_at
      )
    ) AS state_duration_seconds
FROM action_state_events
ORDER BY action_id, changed_at;
~~~

The final transition lacks `next_transition_at`; you may compute up to `CURRENT_TIMESTAMP` for the active state while distinguishing open observations. Normalize event logs if duplicates or out-of-order writes exist.

### 24.4. Cycle Time and Verification Lag

~~~sql
SELECT
    action_id,
    priority,
    objective,
    EXTRACT(EPOCH FROM (completed_at - started_at)) / 86400.0
      AS cycle_days,
    EXTRACT(EPOCH FROM (verified_at - implemented_at)) / 86400.0
      AS verification_days,
    EXTRACT(EPOCH FROM (completed_at - created_at)) / 86400.0
      AS lead_days
FROM action_items
WHERE completed_at IS NOT NULL
  AND started_at IS NOT NULL
ORDER BY completed_at DESC;
~~~

If `verified_at` is null, `verification_days` must remain null/unknown—never substitute zero. Enforce recording `completed_at` only after verifier sign-off.

### 24.5. Expiring Accepted Risks

~~~sql
SELECT
    action_id,
    title,
    accountable_owner,
    accepted_risk_until
FROM action_items
WHERE state = 'accepted_risk'
  AND accepted_risk_until IS NOT NULL
  AND accepted_risk_until <= CURRENT_TIMESTAMP + INTERVAL '14 days'
ORDER BY accepted_risk_until;
~~~

A 14-day window is illustrative. Critical risks may require earlier reviews. Accepted risks missing expiry/review dates belong in exception reports.

## 25. Complete Action Item Template

~~~yaml
action_id: ACT-PAY-042
title: 'Manage payment timeouts with stable references and reconciliation'
source:
  incident_id: INC-PAY-184
  finding_id: FIND-07
  evidence:
    - '640 logical operations ended in unknown outcome during incident'
    - 'Provider timeouts can occur after capture'
risk:
  statement: >-
    When a payment response times out after provider capture,
    the service may not know the final outcome and users may resubmit,
    creating duplicate side effects or inconsistent order state.
  scope:
    service: payment
    journeys:
      - checkout
      - order_confirmation
    providers:
      - provider-a
objective:
  primary: prevention
  secondary:
    - mitigation
    - detection
outcome:
  description: 'Every logical payment operation keeps a durable reference and reconcilable final state.'
owner:
  accountable: 'Payment service owner'
  assignee: 'Payment backend engineer'
  contributors:
    - 'API gateway owner'
    - 'Data platform engineer'
  reviewer: 'Payment technical lead'
  verifier: 'Reliability lead'
approvers:
  business: 'Payment product owner'
  data: 'Payment data owner'
priority: high
planning:
  estimate:
    low_engineer_days: 8
    high_engineer_days: 14
  committed_due_at: '2026-12-18'
  next_review_at: '2026-12-08'
  dependencies:
    - 'Provider status lookup contract'
    - 'Stable logical operation ID'
acceptance:
  - 'Stable reference remains unchanged across retries'
  - 'Timeout after capture transitions operation to pending/unknown'
  - 'Reconciliation updates final state idempotently'
  - 'Zero duplicate payment effects created in partial-failure tests'
effectiveness:
  - 'Timeout-after-capture game day determines final state'
  - 'Zero overdue unknown outcomes remain in test cohort'
  - 'Checkout journey stays within approved SLO guards'
state: planned
evidence:
  implementation: ''
  tests: ''
  game_day: ''
  verifier_signoff: ''
residual_risk:
  description: 'Prolonged provider outages can still keep operations pending'
  owner: 'Payment risk owner'
  review_at: '2027-01-15'
~~~

This is a work-management example, not a runtime schema. Map field names to your actual issue tracker. Never record secrets or raw customer/payment data in YAML or tickets.

## 26. Case Study: From Postmortem to Owned and Dated Actions

### 26.1. Incident

A payment provider experienced elevated latency during peak traffic. Gateway and worker retried concurrently; the outbound pool saturated. Several transactions were captured while responses timed out. On-call reduced concurrency and rolled back a client config. Resources stabilized, yet 640 logical operations remained `unknown` with no clear reconciliation owner.

Hypothetical metrics:

| Metric | Baseline | Incident |
|---|---:|---:|
| Logical payment operations/s | 250 | 270 |
| Provider attempts/s | 260 | 1,080 |
| Checkout on-time success | 99.7% | 82% |
| Unknown outcomes | 3 | 640 |
| Outbound pool pending | 2 | 180 |
| MTTD | — | 6 minutes |
| Time to diagnosis | — | 14 minutes |

### 26.2. Findings and Actions

| Finding | Action | Accountable Owner | Illustrative Due Date |
|---|---|---|---|
| Multi-layer retry policies with no budget. | Standardize retry budget per logical operation. | Payment service owner | Dec 12 |
| Timeout after capture leaves state unknown. | Stable reference + reconciliation worker. | Payment data owner | Dec 18 |
| Shared pool across dependencies. | Payment bulkhead and concurrency cap. | Platform owner | Dec 15 |
| Alerts watch only HTTP errors/CPU. | Alert on attempts/op, overdue unknowns, pool pending. | Observability owner | Dec 08 |
| Runbook lacks unknown-payment guidance. | Add triage/status inquiry/reconciliation procedure. | Incident program owner | Dec 10 |
| No partial-failure tests. | Game day for timeout-after-capture/duplicate callbacks. | Reliability lead | Dec 20 |

Dates are examples. Real deadlines must be confirmed by owners against capacity, vendor contracts, release windows, and acceptance criteria.

### 26.3. Breaking the Parent Initiative into Milestones

Parent: **Payment outcome correctness**.

| Milestone | Deliverable | Owner | Exit Criteria |
|---|---|---|---|
| M1 | Stable logical operation reference | Payment owner | Same reference across attempts; contract tests pass. |
| M2 | Durable pending/unknown state | Data owner | Timeout-after-capture preserves state; full audit trail. |
| M3 | Reconciliation worker | Payment data owner | Idempotent final-state updates; retry-safe. |
| M4 | Detection/alerts | Observability owner | Alert fires when unknowns breach deadline, routes accurately. |
| M5 | Runbook/game day | Reliability lead | Responders handle scenario and verify recovery. |

### 26.4. First-Week Review Pattern

**Day 1:** Payment owner confirms scope and stable-reference contract; data owner inspects provider lookup; SRE defines metrics to instrument.

**Day 3:** Spike confirms whether provider API supports status lookup; if not, escalate to vendor owner and propose an alternate reconciliation path.

**Day 5:** First alert deploys; verifier tests overdue unknown firing and routing.

**Day 7:** Review which actions now have active guards and which are blocked; if the provider dependency slips, maintain quarantine/manual reconciliation with an owner and review date.

Never report "all fixed" simply because the alert shipped. Keep the parent initiative open until payment state, reconciliation, and the game day pass criteria.

### 26.5. When a Due Date Slips

Suppose the reconciliation worker slips one week because provider status lookup is not ready. The owner updates:

- Completed so far: stable reference and durable pending state.
- Blocker: provider has not confirmed lookup contract.
- Risk while waiting: unknown operations may need manual review.
- Interim control: batch reconciliation run with approval, audit, and idempotency.
- Decision needed: vendor escalation or alternate source of truth.
- New due date: set once dependency is confirmed.
- Approver: payment risk owner/business owner per policy.

A new due date does not erase delay history; it documents a replanning decision grounded in new facts.

## 27. Progress Update and Escalation Templates

### 27.1. Regular Update

~~~text
Action ID:
Title:
Accountable owner:
State:
Committed due date:
Completed since last update:
Next deliverable:
Estimate remaining:
Dependency / blocker:
Risk while waiting:
Interim control:
Decision needed:
Evidence link:
Next review:
~~~

### 27.2. Escalation Template

~~~text
Subject: Decision needed — ACT-PAY-042 provider lookup dependency

Risk:
Payment operations can remain in an unknown state after timeouts.

Current status:
Stable reference and durable pending state are complete.
Reconciliation worker is blocked because the provider has not confirmed status lookup.

Impact on plan:
Committed due date risks slipping by 5 days.

Options:
1. Escalate vendor support to confirm the contract.
2. Use an alternate source of truth approved by the Data owner.
3. Maintain controlled manual reconciliation while waiting.

Decision needed:
Select an option and approver before [decision deadline].

Interim control:
Quarantine unknown outcomes; never instruct users to retry without verification.

Owner:
Payment service owner
~~~

This message presents risk, evidence, options, and required decisions without turning blockers into personal or team criticism.

## 28. Post-Postmortem Action Item Operations Runbook

~~~text
1. CAPTURE
   Link incident, finding, evidence, impact and timeline.

2. DEFINE RISK
   Write trigger, weakness, propagation and user/business outcome.

3. FORM ACTION
   One primary outcome, clear scope, measurable change.

4. SLICE
   Split large work into milestones with independent acceptance.

5. ASSIGN
   One accountable owner; name assignee, contributors, reviewer,
   approver, verifier and risk owner.

6. PLAN
   Estimate effort/calendar time, capacity, dependencies,
   critical path and committed due date.

7. ACCEPTANCE
   Define functional, data, performance, security and operational
   criteria relevant to the risk.

8. EXECUTE
   Track state, evidence, WIP, blockers and next deliverable.

9. ESCALATE
   Raise blocked decisions, capacity conflicts and deadline risk early.

10. VERIFY
    Test, game day or production evidence; reviewer signs off.

11. CLOSE / HANDOFF
    Record residual risk, control owner, runbook, review and expiry.

12. LEARN
    Reassess recurrence, action effectiveness and new findings.
~~~

### Action Owner Checklist

- [ ] Do I understand the originating incident/finding and risk statement?
- [ ] Does the action have one primary outcome and clear scope?
- [ ] Is the work sliced small enough to estimate and verify?
- [ ] Am I the accountable owner with coordination authority?
- [ ] Are assignee, contributors, reviewer, approver, and verifier clear?
- [ ] Have capacity and due date been confirmed?
- [ ] Do dependencies have owners, needed-by dates, and workarounds?
- [ ] Are acceptance criteria testable?
- [ ] Is evidence stored securely and retrievable?
- [ ] Do blocker, priority, and deadline changes have a decision trail?
- [ ] Do interim controls have owners and expiries?
- [ ] Did the verifier confirm before marking `Done`?
- [ ] Were residual risk and ongoing control ownership handed off?

### Action Portfolio Manager Checklist

- [ ] Do committed actions have owners and due dates?
- [ ] Are high-risk overdue/blocked actions reviewed?
- [ ] Do capacity and WIP match actual throughput?
- [ ] Do cross-team dependencies have decision owners?
- [ ] Do large actions have milestones and interim controls?
- [ ] Do implemented actions have a visible verification backlog?
- [ ] Do accepted risks have approvers and expiries?
- [ ] Do reopened/cancelled/merged actions preserve source links?
- [ ] Do metrics avoid incentivizing superficial closures?
- [ ] Do recurrences/new incidents trigger priority reassessment?

## 29. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| **Assigning to an entire team.** | Nobody takes end-to-end accountability. | One accountable owner, explicit contributors. |
| **Assigning without confirmation.** | Recipient lacks capacity or authority. | Commitment handshake before `Planned`. |
| **Actions written as slogans.** | Unclear what to do or when it is `Done`. | Verb + scope + outcome + evidence. |
| **One ticket packing multiple goals.** | Hard to estimate, own, and verify. | Split into actions/milestones. |
| **Assignee only, no risk owner.** | Nobody decides on residual risk. | Separate implementer from risk-acceptance authority. |
| **Guessing due dates.** | Missed deadlines or fake commitments. | Ground in estimates, capacity, dependencies, validation. |
| **Confusing effort and calendar time.** | Roadmaps miss vendor, wait, and release time. | Track effort, elapsed, and wait time separately. |
| **Blocked without an owner.** | Ticket stalls with no escalation. | Blocker owner, decision deadline, interim control. |
| **Treating Implemented as Done.** | Control never proven effective. | `Verifying` state and verifier evidence. |
| **Writing acceptance after implementation.** | Criteria get relaxed to close easily. | Lock criteria before starting. |
| **Closing parent on first milestone.** | Overall risk stays unaddressed. | Parent acceptance and residual risk. |
| **Silently changing due dates.** | Loses audit trail and cost of delay. | Replan with rationale and approval. |
| **Open-ended accepted risk.** | Risks get forgotten. | Expiry/review date and reopen triggers. |
| **Skipping control handover.** | Nobody maintains control after implementer moves on. | Ongoing owner, runbook, review cadence. |
| **KPI based on closed ticket count.** | Encourages rubber-stamp closures. | Measure verified outcomes and risk reduction. |

## 30. Self-Check Exercises and Answers

### Exercise 1 — From Finding to Action

Finding: alerts watch only aggregate queue depth and miss small-tenant starvation. Write a verifiable action.

**Sample answer:** Instrument oldest pending age by tenant and priority; alert when deadline budgets breach; test with a single-tenant burst workload and confirm starved-tenant alerts reach the right owner.

### Exercise 2 — Choosing an Owner

An action modifies the payment state machine across payment backend, data platform, and API gateway. Should all three teams share ownership?

**Answer:** No. Assign one accountable owner with coordination authority—for instance, the payment service owner; the other groups act as contributors/assignees for their respective deliverables.

### Exercise 3 — Owner vs. Implementer

An owner does not write the code personally. Is that valid?

**Answer:** Yes. The owner is accountable end-to-end for outcomes, dependencies, due dates, and verification; implementers execute the technical changes.

### Exercise 4 — RACI

Who is ultimately accountable for an action's acceptance? Can there be three `A`s?

**Answer:** Each deliverable should have one accountable owner. Multiple `R`/`C`/`I` entries are fine; multiple `A`s dilute accountability. Business/data/security approvers still retain domain approval rights per policy.

### Exercise 5 — Milestone Slicing

"Re-architect payment reconciliation" takes 3 months. How should it be sliced?

**Sample answer:** Stable reference; durable pending state; reconciliation worker; overdue detection; runbook/game day. Each milestone gets its own owner, due date, and acceptance; the parent stays open.

### Exercise 6 — Effort vs. Calendar

An action needs 6 engineer-days yet waits 3 weeks on a vendor. How should the due date be planned?

**Answer:** Record 6 engineer-days of effort and calendar time covering the 3-week vendor wait plus implementation, testing, and release. Record vendor owner, needed-by date, and interim control.

### Exercise 7 — Capacity

An owner is on-call and holds two other high-priority actions. Should we assign another action due next week?

**Answer:** Only if capacity/priorities are adjusted and the owner confirms. Otherwise reassign, replan, or escalate the trade-off—never impose a fake deadline.

### Exercise 8 — Acceptance

Is "dashboard created" sufficient acceptance criteria?

**Answer:** No. Specify metric semantics, scope, samples/coverage, thresholds, alert routing, and firing tests.

### Exercise 9 — Implemented vs. Done

A PR merged and deployed, yet no game day ran. What state is the action in?

**Answer:** `Implemented` or `Verifying`, depending on workflow; not `Done` if the game day is a required acceptance criterion.

### Exercise 10 — Blockers

An action is blocked waiting on a provider response. What should be logged?

**Answer:** Exact blocker, vendor owner, start time, needed-by date, escalation path, due-date impact, interim control, and next review.

### Exercise 11 — Slipped Due Date

An action slips 5 days due to a dependency. Should we simply update the ticket's due date?

**Answer:** No. Record work done, blocker/evidence, waiting risk, interim control, options, new due date, and approver.

### Exercise 12 — Accepted Risk

An action lacks capacity and is moved to `Blocked`. Does that count as risk acceptance?

**Answer:** No. `Blocked` is a work state; `Accepted Risk` requires an authorized decision, rationale, expiry/review date, and risk owner.

### Exercise 13 — Parent Initiative

M1 (stable reference) is `Done`, while M2–M5 remain open. Is the parent initiative `Done`?

**Answer:** No. Keep the parent open; report risk reduced by M1 separately from remaining residual risk.

### Exercise 14 — Verifier

Is it enough for an implementer to self-verify all acceptance criteria on a data-integrity change?

**Answer:** An appropriately independent verifier/data owner should inspect correctness, audits, and reconciliation.

### Exercise 15 — RACI and Risk Approval

Can the Incident Commander unilaterally accept long-term residual risk after an incident?

**Answer:** Only if policy explicitly delegates that authority. Typically the IC coordinates response; long-term risk acceptance belongs to designated authorities under risk policy.

### Exercise 16 — Metrics

`Done` rate goes up, yet recurrence stays flat and many actions lack evidence. What does this tell you?

**Answer:** Closed ticket counts do not prove effectiveness. Audit acceptance criteria, verification rigor, risk mechanisms, and control effectiveness.

### Exercise 17 — WIP

One owner has 12 actions `In Progress`, none with a clear next deliverable. What should happen?

**Answer:** Review WIP/capacity, reprioritize, close or split items; every active item needs a clear next deliverable, blocker, and due date. Reduce context switching.

### Exercise 18 — Handover

An alerting action finishes, yet the implementer transfers to another team. What must be handed over?

**Answer:** Alert owner/route, dashboards, runbooks, threshold rationale, maintenance/review cadence, known limitations, escalations, and explicit acceptance from the new owner.

### Exercise 19 — Insufficient Evidence

Tests pass in one region, yet the action covers multiple regions. Can it mark `Done`?

**Answer:** Not if acceptance requires full scope. Test remaining regions/cohorts or document residual scope and obtain an approved re-scope decision.

### Exercise 20 — Escalation

A dependency team is unresponsive, the due date is three days away, and the interim control is about to expire. What must the escalation include?

**Answer:** Risk/action, dependency/deliverable, evidence and wait time, impact on due date, interim-control expiry, options, decision needed, decision owner, and response deadline.

## 31. Conclusion

**Post-incident lessons become improvements only when translated into work with a concrete outcome, one accountable owner, a realistic deadline, and verification evidence.** Preserve links from findings/risks to actions; write actions as observable changes; slice large efforts into milestones; separate owner, implementer, contributor, reviewer, approver, and verifier.

Base due dates on estimates, capacity, dependencies, critical paths, release/validation windows, and cost of delay. Track state, WIP, blockers, and escalations on a clear cadence. When scope or deadlines shift, record rationale and a decision trail. Once deployed, verify acceptance and effectiveness—mark `Done` only after a verifier confirms evidence and controls are handed over to operational owners.

A strong action register is not a table of names and dates. It is **the organizational mechanism ensuring improvement commitments actually ship**: who owns it, what changes, why it matters, when results are due, what can block it, and what evidence proves risk decreased. When that mechanism works, postmortems go beyond insight to produce lasting improvements in how services are designed, operated, and recovered.
