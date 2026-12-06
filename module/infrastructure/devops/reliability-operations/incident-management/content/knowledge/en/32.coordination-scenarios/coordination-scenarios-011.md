# Postmortem Completed While Preventive Actions Repeatedly Go Overdue

> **Chapter:** Coordination Scenarios  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

## 1. Scenario Objective

A completed and approved postmortem does not mean the risk has been eliminated. A postmortem's value is realized only when improvement actions are assigned to the right owners, resourced, unblocked across dependencies, deployed, verified, and proven effective.

This scenario simulates a team that wrote a postmortem after a severe incident, yet preventive actions repeatedly slip past due dates. Some actions lack clear owners, some depend on other teams, some have been rescheduled multiple times, and one action was marked done as soon as a pull request merged even though the change was never deployed or backed by operational evidence.

Learners must coordinate across Service Owner, SRE, Engineering, Observability, Security, Product/Business, and leadership to bring the action register back under control. The goal is reducing residual risk—not turning follow-up reviews into individual blame sessions.

After this scenario, learners will be able to:

- Distinguish postmortem completion from action completion and actual risk reduction;
- Prioritize actions by risk level, exposure, recurrence likelihood, and detectability;
- Write actions with outcomes, acceptance criteria, owners, due dates, dependencies, and evidence;
- Distinguish accountable owner, action owner, dependency owner, verifier, and risk owner;
- Handle overdue, blocked, or no-longer-relevant actions;
- Escalate based on risk and age;
- Negotiate capacity, sequencing, and interim controls;
- Reschedule under control while preserving original commitment history;
- Verify changes are deployed and effective;
- Accept residual risks with proper authority, scope, and expiry;
- Report progress honestly to leadership and stakeholder teams;
- Maintain review cadence after an incident closes.

## 2. Organizational Details

| Attribute | Value |
| --- | --- |
| Format | Multi-team coordination scenario / tabletop |
| Duration | 75 minutes |
| Participants | 6–10 people |
| Facilitation role | 1 facilitator |
| Context | Six weeks after a severe incident |
| Deliverables | Risk-ranked action register, owner map, escalation plan, replan, evidence plan, and status update |
| Level | Intermediate |

This can run with 5 participants by combining Product/Business with Leadership Liaison and combining Action Coordinator with Scribe. The person approving risk acceptance should not self-verify actions they implemented.

## 3. Exercise Rules

1. Service names, incident IDs, people, figures, and dates are all training data.
2. Do not modify production systems or make real changes.
3. Do not send emails, Slack messages, tickets, or notifications to real people.
4. All decisions in this exercise are simulated decisions.
5. Never change action status to DONE merely because a ticket was created, a pull request opened, or a document written.
6. Never delete old due dates when replanning.
7. Never lower risk levels simply to make reports look better.
8. If an action is blocked, record the blocker, dependency owner, interim control, and review date.
9. If proposing risk acceptance, specify the authorized approver, scope, rationale, and expiry.
10. Use UTC timestamps and keep sensitive data out of artifacts.

## 4. Context: Postmortem Closed, Risk Open

The simulated platform Northstar Commerce suffered incident INC-2026-0412 six weeks ago. During the incident, checkout degraded in one region due to retry amplification combined with payment provider latency and connection pool limits. A subset of payment operations stayed in UNKNOWN state for an extended period; telemetry failed to surface several cohorts fully.

The postmortem was completed three days after the incident. The document identified contributing factors, described impact, and proposed improvement actions. The incident was marked CLOSED. Six weeks later, however, most preventive actions remain incomplete.

### 4.1. What the Postmortem Confirmed

- Multi-layer retries caused total attempts to spike rapidly when the provider slowed down;
- Several retries did not share a budget and lacked proper jitter;
- UNKNOWN operations lacked a consistent reconciliation procedure;
- Request-error alerting did not fully reflect logical operation outcomes;
- Some dashboards kept showing stale states when telemetry lagged;
- Runbooks did not specify who approves replays or when to stop;
- Post-incident actions were assigned across teams without tracking dependencies or escalation.

### 4.2. What Was Completed

- Postmortem reviewed and approved;
- Timeline and customer impact verified;
- Hypotheses lacking sufficient evidence flagged;
- Lessons learned shared during the review session;
- Incident record closed.

These items are outputs of incident analysis. They do not prove preventive changes were deployed.

## 5. Initial Action Register

As of today's review, the register holds nine actions:

| ID | Action | Initial Risk Level | Current Owner | Original Due | Status |
| --- | --- | --- | --- | --- | --- |
| PA-01 | Unify retry budget and add jitter to payment adapter | Critical | Checkout Engineering | 6 weeks ago | OVERDUE |
| PA-02 | Use stable idempotency keys and reconciliation for UNKNOWN operations | Critical | Payments Platform | 5 weeks ago | BLOCKED |
| PA-03 | Alert when UNKNOWN age exceeds threshold and by logical operation | High | Observability | 4 weeks ago | OVERDUE |
| PA-04 | Add load/resilience tests for provider latency and retry storms | High | Performance Engineering | 4 weeks ago | BLOCKED |
| PA-05 | Update replay runbook and stop conditions | High | SRE | 3 weeks ago | MARKED DONE |
| PA-06 | Add dashboard freshness/coverage and partial telemetry status | High | Observability | 3 weeks ago | IN PROGRESS |
| PA-07 | Standardize Support guidance for UNKNOWN payments | Medium | Support Operations | 2 weeks ago | DONE |
| PA-08 | Review retry policies across services calling other dependencies | High | Architecture / Service Owners | 2 weeks ago | NO OWNER |
| PA-09 | Run incident and handoff drills with relevant teams | Medium | Reliability Enablement | 1 week ago | OVERDUE |

### 5.1. Warning Signals

- PA-01 has been pushed back three times without an interim mitigation;
- PA-02 is blocked waiting on a provider sandbox with nobody accountable for vendor escalation;
- PA-03 is delayed due to Observability capacity constraints;
- PA-04 depends on PA-01 and the provider test environment;
- PA-05 was marked DONE because the doc merged, yet there is no evidence the runbook was published or practiced by on-call;
- PA-06 only updated a subset of collectors;
- PA-08 has been ownerless since an architect changed teams;
- PA-09 has not been scheduled.

### 5.2. Current Risk

The service has stabilized since the incident, yet the failure modes can recur whenever provider latency rises or traffic spikes. There is no evidence that retry amplification, UNKNOWN reconciliation, and telemetry blind spots are fully controlled.

Never assume six incident-free weeks proves the actions are unnecessary. Exposure during that period may simply have been lower than the conditions that triggered the incident.

## 6. Separating Postmortem Status from Action Status

Track the following states separately:

| Object | Status | Meaning |
| --- | --- | --- |
| Incident | CLOSED | Incident response activity ended per policy |
| Postmortem | APPROVED | Analysis reviewed and approved |
| Action | OPEN / IN PROGRESS / BLOCKED / OVERDUE | Improvement work remains under tracking |
| Implementation | IMPLEMENTED | Change deployed to target environment |
| Verification | VERIFIED | Evidence meets acceptance criteria |
| Effectiveness | EFFECTIVE / NEEDS REVIEW | Control delivers expected results under operating conditions |
| Risk | OPEN / ACCEPTED / MITIGATED | Remaining risk is open or handled per authority |

### 6.1. An Action Does Not Close Just Because Code Merged

Take PA-05: the runbook doc merged, yet it was not published where on-call responders use it, lacks owner confirmation, and has not been drilled. Appropriate status may be IMPLEMENTED or IN PROGRESS depending on acceptance criteria; there is insufficient basis for VERIFIED.

### 6.2. Closing an Action Does Not Mean Risk Disappeared

An action can be verified complete while residual risk remains. The risk owner must confirm residual risk, monitoring, and any supplementary controls.

## 7. Roles in the Coordination Scenario

| Role | Responsibilities |
| --- | --- |
| Action Program Coordinator | Facilitates reviews, maintains action register, tracks overdue items, prepares escalations |
| Service Owner | Accountable for overall service risk and resource prioritization |
| Action Owner | Executes the action, updates status, blockers, and evidence |
| Dependency Owner | Clears or coordinates dependencies within their team |
| Risk Owner | Decides how to handle residual risk within delegated authority |
| Verifier | Checks acceptance criteria and evidence independently from the implementer when appropriate |
| Engineering/Operations Lead | Negotiates capacity, sequencing, and technical approach |
| Leadership Sponsor | Resolves priority conflicts, allocates capacity, or accepts escalations |
| Scribe | Logs decisions, due date revisions, risk acceptances, and next reviews |

One person may cover multiple roles in small groups, but never leave an action without an accountable owner or a risk without someone responsible.

## 8. Distinguishing Owners from Supporters

Every action needs at least:

- **Accountable owner:** holds ultimate accountability for the action's outcome;
- **Action owner:** coordinates day-to-day execution;
- **Dependency owner:** supplies a component or decision the action relies on;
- **Verifier:** verifies evidence against acceptance criteria;
- **Risk owner:** owns residual risk if the action slips, changes, or is skipped.

Do not default to treating the team manager as the action owner. Someone must actively accept the task and understand the required deliverable.

## 9. Proposed Coordination Workflow

~~~mermaid
flowchart TD
    A["Review action register"] --> B["Validate scope, owner, due date and evidence"]
    B --> C["Assess residual risk and overdue age"]
    C --> D{"Can action proceed?"}
    D -->|"Yes"| E["Commit owner, capacity and checkpoint"]
    D -->|"No"| F["Record blocker and dependency owner"]
    F --> G["Set interim control and escalate"]
    G --> H{"Risk accepted by authorized owner?"}
    H -->|"Yes, time-bound"| I["Record acceptance, expiry and review"]
    H -->|"No"| J["Resolve dependency or replan with sponsor"]
    E --> K["Implement"]
    J --> K
    K --> L["Verify acceptance evidence"]
    L --> M{"Effective and complete?"}
    M -->|"No"| J
    M -->|"Yes"| N["Close action; continue residual-risk monitoring"]
~~~

## 10. Prioritizing Overdue Actions

Do not prioritize solely by ticket age or stakeholder volume. Prioritize by remaining risk and risk-reduction potential.

### 10.1. Evaluation Questions

- If the failure mode recurs, what could the impact be?
- Is current exposure high or low?
- Is there an interim workaround or guardrail?
- Is current fault detection adequate?
- Does the action directly mitigate a critical failure mode?
- Does the action depend on another team/vendor?
- Can the action be split into smaller deliverables?
- If delayed another 7 or 30 days, how does risk grow?

### 10.2. Priority Matrix

| Priority | Suggested Criteria | Handling |
| --- | --- | --- |
| P0 / Critical | Could cause repeat severe incident, data loss/duplicate effects, or lacks guardrails for dangerous side effects | Escalate immediately; put interim control in place; sponsor confirms capacity and short checkpoints |
| P1 / High | Failure mode has major impact, weak detection/recovery, or multi-team dependencies | Assigned owner, plan, and committed target date; regular reviews |
| P2 / Medium | Shortens response time or improves detection; interim workaround exists | Planned into sprint/quarter with owner |
| P3 / Low | Quality or convenience improvement; low residual risk | Scheduled per capacity; never lose owner |

### 10.3. Avoid Mechanical Scoring

An action with a low composite score may still be P0 if it touches data corruption, security, or financial side effects. The matrix structures discussion; final decisions must weigh context and risk policy.

## 11. Defining an Action Well Enough

Actions like "improve retries" or "increase monitoring" are too vague to track.

An action must state:

1. Failure mode or risk addressed;
2. Desired outcome;
3. Concrete deliverable;
4. Testable acceptance criteria;
5. Owner and verifier;
6. Due date and checkpoints;
7. Dependencies;
8. Interim control if delayed;
9. Required evidence to save;
10. Residual risk upon completion.

### 11.1. Example Vague Action

"Fix retry policy to prevent repeat incidents."

### 11.2. Example Verifiable Action

"Payment adapter enforces a bounded retry budget per logical operation, applies policy-defined jitter, never retries past deadline, and preserves idempotency keys across attempts. Unit/component tests prove attempts never exceed budget; integration tests simulating provider commit plus dropped response prove zero duplicate charges. Change deployed across the full payment-adapter fleet and dashboard confirms active config/version. Payments Platform is owner; SRE verifier checks evidence."

## 12. Acceptance Criteria and Evidence

Do not substitute ticket status for evidence.

### 12.1. Types of Evidence

- Reviewed and merged pull requests;
- Build artifacts/versions;
- Deployment records;
- Runtime config or feature flag state;
- Automated test results;
- Post-deployment dashboards/metrics;
- Runbook published in the right location;
- Drill attendance and outcomes;
- Alert tests or synthetic results;
- Verifier sign-off;
- Risk assessment and residual risk.

### 12.2. Distinguishing Evidence Levels

| Level | Evidence | Permitted Conclusion |
| --- | --- | --- |
| Draft | Document or proposal exists | Proposed |
| Reviewed | Reviewed/approved | Design accepted |
| Merged | Code/config merged | Change is in source |
| Deployed | Deployed to target scope | Change is in environment |
| Verified | Acceptance tests/operational checks pass | Meets defined criteria |
| Effective | Observed control works under relevant conditions | Risk reduced per evidence |

### 12.3. Preventive Actions May Need Time to Prove Effectiveness

A new alert can deploy and be tested immediately, yet proving effectiveness requires confirming it catches the signal in real traffic or controlled drills. Record implementation date, verification date, and effectiveness review date separately.

## 13. Handling Overdue Actions

When an action goes overdue, do not simply change the due date. Follow this sequence:

1. Confirm the action is still needed and scope remains accurate;
2. Identify which deliverables are already complete;
3. Record systemic/process causes of delay;
4. Identify blockers and dependency owners;
5. Assess residual risk and exposure;
6. Put interim controls in place if risk is uncontrolled;
7. Negotiate capacity or break down the action;
8. Finalize owner, checkpoint, and new due date;
9. Log replan rationale and preserve historical due dates;
10. Escalate if owner, capacity, or risk decision is missing.

### 13.1. Avoiding Date-Reset Gaming

If every review simply overwrites the due date, dashboards stop showing true delay age. Retain these fields:

- Original due date;
- Current committed due date;
- Number of revisions;
- Previous due dates;
- Reason for change;
- Approver;
- Risk during extension.

### 13.2. Replanning Does Not Erase Commitments

The new date reflects the current plan; the original date remains essential for governance and tracking how long risk has persisted.

## 14. Blocked Actions and Dependency Management

"Blocked" is not a terminal status. It must identify who can remove the blocker and what decision is needed.

### 14.1. Every Blocker Requires

- Specific dependency;
- Dependency owner;
- Person accountable for escalation;
- Date blocked started;
- Impact if waiting continues;
- Interim control;
- Unblock criteria;
- Next checkpoint.

### 14.2. Escalating Along the Dependency Chain

The action owner contacts the dependency owner first; if no commitment emerges or the blocker exceeds authority, escalate to the accountable manager/sponsor. Never leave a ticket sitting in BLOCKED for weeks without a decision.

### 14.3. Vendor Dependencies

When waiting on a provider sandbox, maintain a vendor case owner, follow-up date, alternative test strategy, and interim risk control. "Waiting on vendor" is never sufficient to close an action.

## 15. Negotiating Capacity and Priorities

Teams may agree an action matters yet still lack capacity to deliver it. That requires a management-level decision.

### 15.1. Preparation Before the Meeting

The action owner should present:

- Effort estimate and required skills;
- Smallest deliverable that reduces risk;
- Dependencies;
- Competing work vying for capacity;
- Impact of delay;
- Interim controls;
- Sequencing options.

### 15.2. Options

- Shift capacity from lower-risk work;
- Split the action into phases;
- Pause feature work per sponsor decision;
- Borrow platform/security/architecture support;
- Engage temporary specialists;
- Run interim controls while awaiting long-term fixes;
- Grant time-bound residual risk acceptance if policy permits.

### 15.3. Do Not Accept Unresourced Commitments

A due date without an assigned person and allocated capacity is a guess, not a plan. Explicitly record allocated capacity and who confirmed it.

## 16. Controlled Risk Acceptance

Risk acceptance is a deliberate decision by an authorized owner—not a mechanism to legitimize slipped actions.

### 16.1. Risk Acceptance Record

- Risk statement;
- Failure mode and impact;
- Likelihood/exposure;
- Current controls;
- Residual risk;
- Reason remediation is deferred;
- Authorized risk acceptor;
- Scope and time limit;
- Expiry/review date;
- Triggers forcing re-review;
- Interim monitoring/controls.

### 16.2. When Not to Accept

Do not accept risk merely because the action owner is busy, nobody took ownership, or teams dislike reporting overdue items. Never exceed policy or approver authority. For risks touching data integrity, security, or financial side effects, follow the appropriate escalation path.

### 16.3. Acceptance Must Expire

Risk acceptance requires an expiry or review date. Upon expiry, the risk returns to needing a decision; never auto-renew.

## 17. Tracking Actions with Clear Statuses

A suggested status taxonomy:

| Status | Meaning |
| --- | --- |
| OPEN | Accepted, not yet started |
| IN_PROGRESS | Owner actively working |
| AT_RISK | Likely to slip or acceptance criteria at risk |
| BLOCKED | Cannot proceed due to a specific dependency/blocker |
| OVERDUE | Past committed due date without reaching terminal state |
| IMPLEMENTED | Deliverable deployed |
| VERIFIED | Verifier confirmed acceptance criteria |
| EFFECTIVENESS_REVIEW | Monitoring outcomes under operating conditions |
| CLOSED | Action complete per process and residual risk documented |
| RISK_ACCEPTED | Authorized owner accepted time-bound residual risk |
| CANCELLED | Action no longer relevant; has rationale and approver |

### 17.1. Status and Risk Level Are Separate Dimensions

An action can be both OVERDUE and CRITICAL. Never replace risk level with ticket status.

### 17.2. Do Not Close on Deliverable Alone

If acceptance criteria require deployment, tests, and operational evidence, the action reaches VERIFIED only when all those criteria are met.

## 18. Review Cadence and Escalation

Review frequency depends on risk, not merely fixed meeting schedules.

| Cadence | Focus | Participants |
| --- | --- | --- |
| Daily for P0/P1 | Blockers, interim controls, checkpoints, risk changes | Action owner, Service Owner, Coordinator |
| Weekly | All overdue/at-risk items, capacity, and dependencies | Service Owner, team leads, Coordinator |
| Monthly | Residual risks, repeat overdue items, action effectiveness | Leadership sponsor, risk owner, service leadership |
| Event-triggered | Incident recurrence, rising risk, missed deadlines, owner departure | IC/on-call, Service Owner, sponsor |

### 18.1. Escalation Triggers

- Critical action goes overdue;
- Action rescheduled a second time without a mitigation;
- Owner missing or unresponsive;
- Dependency lacks commitment;
- Interim control missing or fails;
- Risk acceptance expires;
- Evidence shows action ineffective;
- Failure mode recurs or near miss occurs.

### 18.2. Escalation Is Not Punishment

The goal is bringing decisions to someone with authority and resources. Clearly state the required decision, deadline, and risk consequence if left undecided.

## 19. Timed Scenario Injects

Facilitator delivers these sequentially over 75 minutes. The team must update the action register and coordination decisions after each inject.

### Inject 1 — Minute 05: A Critical Action Is Rescheduled for the Third Time

PA-01 is 18 days overdue. Checkout Engineering reports 60% of code done, yet lacks capacity for integration tests and rollout. A new due date three weeks out is proposed.

**Team must decide:**

- Does PA-01 remain Critical?
- Can the deliverable be split to deploy retry budget guardrails first?
- Which interim controls reduce risk over those three weeks?
- Who grants capacity and who confirms the new due date?
- Which criteria must pass before rollout?

### Inject 2 — Minute 12: Action Marked DONE Without Evidence

PA-05 was marked DONE because the runbook pull request merged. SRE on-call confirms the runbook is not published in the incident portal and nobody has drilled it.

**Team must decide:**

- What should PA-05's status be corrected to?
- What acceptance criteria are still missing?
- Who publishes, who verifies, and by when?
- What interim control covers while the runbook is not ready?

### Inject 3 — Minute 20: Dependency Owner Unclaimed

PA-02 is BLOCKED because the provider sandbox lacks status lookup support for UNKNOWN operations. The vendor contact gives no ETA. Payments Platform claims Procurement owns follow-up; Procurement claims Payments owns technical management.

**Team must decide:**

- Who is the internal accountable owner?
- Who acts as vendor liaison?
- Can simulators or contract tests substitute in the meantime?
- What guardrails do interim reconciliation/manual reviews need?
- When to escalate to the Service Owner or sponsor?

### Inject 4 — Minute 28: Observability Lacks Capacity

PA-03 and PA-06 both belong to Observability. Only one engineer remains available this sprint due to another incident. The manager proposes picking one action and pushing back the other.

**Team must decide:**

- Which action reduces immediate risk more?
- Can UNKNOWN age alerts be separated from dashboard freshness?
- Can capacity be borrowed or sprint priorities shifted?
- Which risk is retained, who owns it, and until when?

### Inject 5 — Minute 38: Action Has No Owner

PA-08 has been ownerless since the former architect changed teams. One service owner says their service's retry policy differs slightly and sits outside the action's scope.

**Team must decide:**

- Who owns inventorying services calling the dependency?
- Which services fall in scope for the action?
- How to structure a program owner and service-level owners?
- What acceptance criteria prove the review achieved full coverage?

### Inject 6 — Minute 48: A Near-Miss Signal Emerges

Monitoring catches a payment operation staying UNKNOWN for 22 minutes. No duplicate charge is confirmed; Payments reconciled manually and confirmed final status was success. PA-02 remains incomplete.

**Team must decide:**

- Is this risk-changing evidence or a new incident?
- Reopen the incident or create a follow-up event/action?
- Are interim controls sufficient?
- Does this need immediate escalation to Service Owner and risk owner?
- What must be logged in the action register?

### Inject 7 — Minute 58: Leadership Wants All Actions Closed Before Audit

The sponsor demands zero OVERDUE actions on the dashboard before week's end. A manager suggests flipping PA-01 and PA-02 to RISK_ACCEPTED for six months to hit the reporting target.

**Team must decide:**

- Who holds authority to accept this risk?
- Are risk statements, interim controls, and expiries adequate?
- Is six-month risk acceptance appropriate for Critical risk?
- How to report status honestly without distorting audit figures?
- When must the proposal be rejected or escalated?

### Inject 8 — Minute 68: Verifier Finds Acceptance Criteria Gap

PA-03 deployed an alert, yet it only triggers when new requests arrive. An UNKNOWN operation with no follow-up traffic could sit indefinitely without firing.

**Team must decide:**

- Can PA-03 be marked VERIFIED?
- How must acceptance criteria be updated?
- Create a new follow-up action or reopen the current action?
- Who owns it and what due date reflects the added scope?

## 20. Meeting Facilitation Sequence

The Action Program Coordinator leads the meeting in a fixed order:

1. Confirm relevant postmortem, incident ID, and failure modes;
2. Check action statuses and evidence;
3. Identify P0/P1 and oldest overdue actions;
4. Have each owner confirm status, blockers, and next deliverable;
5. Identify dependency owners and who holds authority to unblock;
6. Evaluate interim controls and residual risks;
7. Negotiate capacity/sequencing;
8. Finalize revised due dates if any, keeping history;
9. Finalize verifiers and acceptance criteria;
10. Log decisions, escalations, and next review.

Do not turn the meeting into a round-robin status read-out. Every action needs a decision or a concrete forward step.

## 21. Standard Action Register Template

~~~text
POSTMORTEM ACTION RECORD
Action ID:
Incident / postmortem reference:
Failure mode / risk:
Priority:

EXPECTED OUTCOME:
Deliverable:
Acceptance criteria:

OWNERSHIP:
Accountable owner:
Action owner:
Dependency owner(s):
Verifier:
Risk owner:

SCHEDULE:
Original due date:
Current committed due date:
Previous due dates:
Checkpoint:
Date revision count:
Reason for revision:
Approver:

DEPENDENCIES / BLOCKERS:
Blocker:
Dependency decision needed:
Interim control:

EVIDENCE:
Implementation reference:
Deployment reference:
Test / operational evidence:
Verification result:
Effectiveness review date:

RISK:
Residual risk:
Risk acceptance reference:
Expiry / review date:

STATUS:
OPEN / IN_PROGRESS / AT_RISK / BLOCKED / OVERDUE /
IMPLEMENTED / VERIFIED / EFFECTIVENESS_REVIEW /
CLOSED / RISK_ACCEPTED / CANCELLED
Last updated:
Next review:
~~~

## 22. Escalation Note Template

~~~text
ACTION ESCALATION
Action ID:
Incident reference:
Priority / residual risk:
Original due date:
Current due date:
Days overdue:

WHAT IS BLOCKED:
<specific dependency or capacity issue>

WHAT HAS BEEN DONE:
<completed deliverables and evidence>

INTERIM CONTROL:
<control, owner, coverage and limitations>

DECISION REQUIRED:
<capacity / dependency owner / priority / risk acceptance>

DECISION OWNER:
<role/name>

DECISION DEADLINE:
<UTC date/time>

CONSEQUENCE IF UNRESOLVED:
<failure mode and exposure>

NEXT CHECKPOINT:
<date/time and owner>
~~~

## 23. Replan Decision Template

~~~text
ACTION REPLAN DECISION
Action ID:
Decision ID:
Date:
Decision owner:

Original commitment:
Current commitment:
Proposed new date:

Reason:
Scope changed?:
Completed portion:
Remaining deliverables:
Capacity confirmed by:
Dependencies:
Interim control:
Residual risk:
Acceptance criteria:
Verifier:
Next checkpoint:
Approver:
~~~

Replans must state rationale and resources. Never wipe old due history or bulk-shift dates to hide overdue items.

## 24. Risk Acceptance Template

~~~text
TIME-BOUND RISK ACCEPTANCE
Risk ID:
Related action:
Incident / postmortem:

RISK STATEMENT:
Failure mode:
Potential impact:
Exposure / likelihood:
Current controls:
Residual risk:

REASON FOR ACCEPTANCE:
<why remediation is deferred>

INTERIM CONTROLS:
<owner, monitoring, fallback and limits>

ACCEPTANCE:
Authorized risk owner:
Approval reference:
Scope:
Accepted at:
Expires at:
Review date:

REOPEN / ESCALATION TRIGGERS:
<near miss, incident recurrence, control failure, expiry>
~~~

## 25. Example Reset Action Register After Coordination

After the meeting, the team might bring the register to the state below. This is a reference example; teams must justify any differing choices.

| ID | Priority | Owner | Decision / Next Deliverable | Post-Review Status |
| --- | --- | --- | --- | --- |
| PA-01 | P0 | Checkout Engineering Lead | Split into phases: retry budget guardrail first; guarded tests and rollout; sponsor grants capacity | IN_PROGRESS, 48-hour checkpoint |
| PA-02 | P0 | Payments Platform Lead | Keep internal accountable owner; assign vendor liaison; build simulator/merchant reference reconciliation while awaiting sandbox | Partially BLOCKED, interim control active |
| PA-03 | P1 | Observability Lead | Prioritize UNKNOWN age alert with periodic evaluation; verifier checks zero-traffic operation cases | IN_PROGRESS |
| PA-04 | P1 | Performance Engineering Lead | Decouple test harness from provider sandbox; run latency/retry scenarios via simulator | IN_PROGRESS, dependency open |
| PA-05 | P1 | SRE Lead | Downgrade from DONE to IN_PROGRESS; publish runbook, review with on-call, and run tabletop | IN_PROGRESS |
| PA-06 | P1 | Observability Lead | Finish collector coverage/freshness panel right after critical alerting | AT_RISK, checkpoint set |
| PA-07 | P2 | Support Operations | Content, links, and training usage confirmed | VERIFIED |
| PA-08 | P1 | Architecture Lead | Assign program owner; create service/dependency inventory and service-level owners | IN_PROGRESS |
| PA-09 | P2 | Reliability Enablement | Schedule tabletop once runbook updates; log attendance and findings | OPEN |

### 25.1. Why Is This a Reasonable Outcome?

- PA-01 and PA-02 remain high risk because they directly protect against duplicate payments and retry amplification;
- PA-02 is not closed even with an interim alternative to the provider sandbox;
- PA-03 acceptance criteria are clarified so alerts catch UNKNOWNs even with no new requests;
- PA-05 is reopened because deployment and adoption evidence fell short;
- PA-08 gains a program owner and decomposition into service-level actions;
- PA-07 is marked VERIFIED only with evidence that the guidance entered Support workflows.

## 26. Defining "Complete" by Action Category

| Action Category | Example Acceptance Criteria |
| --- | --- |
| Code/config change | Reviewed, tested, deployed to right scope, runtime state confirmed |
| Alert/monitoring | Accurate query, signal tested, routed to right owner, stale/missing cases handled |
| Runbook | Published, clear owner, accessible link, on-call reviewed or drilled |
| Training/tabletop | Agenda, participants, outcomes, gaps, and follow-up owners recorded |
| Vendor/dependency | Contract or alternate path verified, owner and escalation clear |
| Architecture review | Scoped inventory, findings, decisions, and actions documented |
| Process change | New process adopted, owner assigned, and usage evidence captured |

### 26.1. Effectiveness Checks

For preventive actions, verify not just "was it done?" but "which failure mode did it reduce?" Use tests, metrics, exercises, or operational evidence accordingly.

### 26.2. When Is a New Action Needed?

If initial acceptance criteria missed a vital condition, classify it as:

- Missing piece within the same scope: reopen the action;
- Newly surfaced scope: create a linked follow-up action;
- Newly discovered risk: log the risk and create a corresponding action.

Never alter acceptance criteria retroactively to validate an incomplete outcome.

## 27. Reporting Progress to Leadership

Good reporting shows risk posture, not just ticket closure rate.

### 27.1. What to Report

- Total actions by priority and status;
- Overdue critical/high actions;
- Overdue age and revision counts;
- Unowned blockers/dependencies;
- Interim controls and coverage;
- Actions VERIFIED/EFFECTIVE;
- Active risk acceptances and expiries;
- Decisions required from leadership;
- Near misses or incident recurrences;
- Next checkpoint.

### 27.2. Avoid a Single Completion Percentage

"80% actions complete" can mask two unfinished critical actions. Stratify reports by risk and highlight the most important open actions.

### 27.3. Distinguish Implementation from Effectiveness

Report IMPLEMENTED, VERIFIED, and EFFECTIVENESS_REVIEW counts separately. Do not lump them into one "completed" figure if definitions differ.

## 28. Leadership Update Template

~~~text
POSTMORTEM ACTION HEALTH
As of:
Incident reference:
Service:

PORTFOLIO:
- Total actions:
- P0/P1 open:
- Overdue:
- Blocked:
- Implemented:
- Verified:
- Effectiveness review:
- Time-bound risk accepted:

TOP RESIDUAL RISKS:
1. <action, failure mode, exposure, interim control>
2. <action, failure mode, exposure, interim control>

BLOCKERS / DECISIONS NEEDED:
- <decision, owner, deadline>

CAPACITY / DEPENDENCY:
- <confirmed allocation and outstanding dependency>

NEXT CHECKPOINT:
- <date/time>

WHAT WOULD CHANGE OUR ASSESSMENT:
- <near miss, incident recurrence, test result, telemetry>
~~~

## 29. 75-Minute Tabletop

| Time | Activity | Required Output |
| --- | --- | --- |
| 00–05 | Read postmortem summary and action register | Initial risk list |
| 05–12 | Inject PA-01 delayed a third time | Priority and interim control |
| 12–20 | Inject PA-05 DONE without evidence | Corrected status and acceptance criteria |
| 20–28 | Inject PA-02 blocked by vendor | Owner map and escalation |
| 28–38 | Inject Observability capacity shortage | Capacity decision and sequencing |
| 38–48 | Inject PA-08 ownerless and near miss | Accountable owner and risk escalation |
| 48–58 | Inject leadership request to close overdue | Grounded risk acceptance or refusal |
| 58–68 | Inject verifier finding alert misses UNKNOWNs | Reopen/follow-up and acceptance update |
| 68–75 | Leadership report and debrief | Status, decision log, and next checkpoint |

## 30. Evaluation Rubric

Score each criterion from 0 to 2:

- **0 — Needs Improvement:** no decision or decision fails to control risk;
- **1 — Partial:** action exists yet lacks owner, evidence, deadline, or authority;
- **2 — Meets Expectations:** clear decision, accountable owner, evidence, and checkpoint.

| Criterion | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Risk prioritization | Sorted by ticket age | Risk noted without exposure | Prioritized by impact, exposure, and controls |
| Action quality | Vague description | Deliverable present without acceptance | Clear outcome, acceptance, owner, and evidence |
| Ownership | No owner | Team listed without named owner | Accountable/action/dependency/verifier clear |
| Overdue handling | Only shifted dates | Replanned without interim controls | Preserved history, risks, capacity, and checkpoints |
| Dependency escalation | Passive waiting | Contacted without decision owner | Dependency owner, escalation path, and deadline |
| Risk acceptance | Used to erase overdue | Approver present without expiry | Authority, scope, controls, expiry, and triggers |
| Verification | Closed on merge | Tested without runtime evidence | Deployed, verified, and effectiveness criteria |
| Leadership reporting | Reported only % complete | Noted overdue without risk | Highlighted residual risk, decisions, and next review |
| Coordination | Status meeting | Actions without decisions locked | Every action has owner, decision, and checkpoint |
| Learning loop | Postmortem treated as endpoint | Tracked without effectiveness review | Tracked until risk drops and checked for recurrence |

**Maximum score:** 20. Suggested passing mark: 16 or above with no 0 in Ownership, Risk acceptance, or Verification.

## 31. Debrief Questions

1. Why is the postmortem APPROVED while risks remain OPEN?
2. Which actions take top priority and what evidence backs that?
3. Were any actions marked DONE prematurely?
4. Who is accountable owner when an action spans multiple teams?
5. When should an action be split versus kept at original scope?
6. Which interim controls reduce risk while waiting for remediation?
7. How must due date history be preserved?
8. Who holds authority to accept residual risk and for how long?
9. When should an existing action reopen rather than creating a new one?
10. How do you prove an action genuinely reduced recurrence likelihood?

## 32. Scenario Completion Checklist

- [ ] Postmortem approval distinguished from action completion.
- [ ] Every action linked to a failure mode or residual risk.
- [ ] P0/P1 prioritized by impact, exposure, and interim controls.
- [ ] Actions have verifiable outcomes and acceptance criteria.
- [ ] Accountable owner, action owner, dependency owner, verifier, and risk owner identified.
- [ ] Original due dates and revision history preserved.
- [ ] Blocked actions list concrete blockers, dependency owners, and checkpoints.
- [ ] Overdue actions have interim controls or escalations.
- [ ] Capacity confirmed by authorized roles.
- [ ] Replans document rationale, deliverables, resources, and approvers.
- [ ] Risk acceptances specify authority, scope, controls, expiry, and review triggers.
- [ ] DONE is never substituted for IMPLEMENTED/VERIFIED/EFFECTIVE.
- [ ] Deployment and runtime evidence saved.
- [ ] Verifier confirms acceptance criteria.
- [ ] Near misses and recurrences update risk assessments appropriately.
- [ ] Leadership updates highlight residual risks and required decisions.
- [ ] Review cadence and escalation triggers established.
- [ ] Actions move to CLOSED only after completion criteria pass and residual risks are recorded.

**Expected outcome:** After this scenario, the team has a trustworthy action register: every risk has an owner, every action has acceptance criteria and evidence, every blocker has someone clearing it, every revised date has rationale and capacity, and every residual risk has an accountable owner and review deadline. A postmortem completes only the learning step; the improvement loop closes only once controls are deployed, verified, and monitored for effectiveness.
