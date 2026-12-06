# Training On-Call Responders Through Shadow Shifts and Simulated Incidents

An on-call responder can read runbooks and know dashboard names yet still not be ready to handle a production incident. When an alert fires at midnight, they must recognize impact, classify severity, locate the right owner, coordinate support, execute safe steps, and post status updates while information is still incomplete. These skills must be practiced through supervised shifts and realistic simulations. Grant independent on-call authority only after trainees demonstrate adherence to procedures and know when to stop and escalate.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, on-call and support form part of continuous operational capability after a service enters production. This lesson explains how to structure a training path through shadow shifts, reverse shadow, and supervised shifts; design incident simulations; assign roles, inject signals, and enforce safety guardrails; assess handling, communication, and runbook discipline; conduct debriefs; and track improvement actions. The goal is giving service owners evidence that responders are prepared, understand responsibility boundaries, and engage support on time.

## 1. Objectives and Required On-Call Competencies

On-call is the responsibility of responding to alerts and incidents during an assigned shift window. Responders do not need to fix every bug themselves. They must recognize impact, protect users and data, organize a proportional response, engage the right specialists, and maintain communication until ownership is handed over.

A ready responder must demonstrate the following competencies:

| Competency | Observable behavior |
|---|---|
| Service comprehension | Explains core functionality, dependencies, data flows, owners, and critical journeys. |
| Impact recognition | Distinguishes technical alerts from user-impacting incidents; determines scope and severity per criteria. |
| Observability usage | Finds the right dashboards, logs, traces, SLIs/SLOs, and runbooks; verifies time range, environment, and scope. |
| Incident coordination | Opens incidents, establishes roles, triggers escalations, and maintains timelines. |
| Safe execution | Uses proper permissions, checks preconditions, follows runbooks, and verifies after each step. |
| Data protection and security | Refuses destructive commands when state is unclear; preserves evidence and follows access policy. |
| Communication | Writes concise, audience-appropriate updates stating impact, status, next actions, and next update time. |
| Handover | Summarizes timeline, actions taken, residual risks, owners, and next steps. |
| Recognizing limits | Stops when exceeding permissions, lacking evidence, or unsure of impact; calls the right specialist. |

### 1.1. Distinguishing Response from Root-Cause Fixing

Early on, responders must prioritize stabilizing the service and reducing impact. They do not need to prove root-cause diagnosis in every scenario. A strong response might be spotting that a dependency is failing, activating an incident commander, applying an approved mitigation, and handing deep investigation to the domain team.

Discourage newcomers from running untested commands to appear proactive. Safe behavior means checking the runbook, confirming scope, asking experienced engineers, and recording uncertainties.

### 1.2. Defining Authority Boundaries

Before training begins, the service owner must document:

- Which alerts the responder may acknowledge, triage, and turn into incidents.
- Which actions may be executed independently per runbook.
- Which actions require peer review or approval.
- Which actions belong exclusively to database/security/platform owners.
- When an incident commander or duty manager must be engaged.
- Break-glass workflows, temporary grant expiries, and auditing.
- Support channels when primary tooling or SSO is unavailable.

Responders must know these boundaries before taking solo shifts.

## 2. Prerequisites Before Training Begins

Effective training requires adequate documentation and environments. Never use trainees to compensate for missing runbooks, inaccessible dashboards, or unclear ownership.

### 2.1. Foundational Knowledge

Trainees should be introduced to:

- Service architecture and key dependencies.
- Request, event, and data flows across components.
- Service ownership, escalation paths, and on-call schedules.
- SLIs/SLOs, error budgets, and severity definitions.
- Alert routing, dashboards, logs, traces, and environment identification.
- Runbooks, change processes, rollback plans, and incident workflows.
- Access policies, MFA, secret handling, and break-glass rules.
- Backup/restore, data integrity, and production operational limits.
- Communication channels, status update templates, and handover formats.

### 2.2. Required Documentation and Tooling

| Document/tool | Purpose | Pre-session check |
|---|---|---|
| Service overview and dependency map | Understand service and blast radius. | Owners, flows, and dependencies are accurate. |
| On-call handbook | On-call rules, schedules, severities, escalation. | Contact numbers/support channels are valid. |
| Alert catalog | Explain alerts, signals, and routing. | Alerts have owners, runbook links, and actions. |
| Dashboards/logs/traces | Investigate system state. | Trainee holds read access and filters correct scope. |
| Runbooks | Step-by-step response guides. | Commands, preconditions, stop conditions, and verification reviewed. |
| Incident template | Record timeline, impact, decisions, actions. | Storage location and access rights verified. |
| Change/rollback procedure | Execute controlled changes. | Approval rights and targets documented. |
| Simulation environment | Practice without impacting production. | Isolated, resettable, and guarded. |

### 2.3. Checking Access Before Shadow Shifts

Trainees must log in and access required tools using their own corporate identity. Verify access to dashboards, alert delivery, incident creation, runbooks, and escalation paths. Never share accounts between mentor and learner, as that breaks audit trails and hides whether the trainee actually has working access.

For production operations, grant least-privilege access by role. Elevated permissions are granted only on demand with approval, expiration, and auditing. Never put tokens, passwords, or private keys in training materials.

## 3. Training Progression Across Shifts

A common path moves from foundational learning to observing a mentor, practicing under supervision, and finally earning independent duty. Shift counts and durations adjust to service criticality, complexity, incident frequency, and trainee experience.

```mermaid
flowchart TD
    A[Orientation and service knowledge] --> B[Shadow shift: observe mentor]
    B --> C[Guided practice: trainee acts, mentor supervises]
    C --> D[Reverse shadow: trainee leads shift, mentor observes]
    D --> E{Meets competency criteria?}
    E -->|Not yet| F[Coaching and targeted practice on weak areas]
    F --> C
    E -->|Pass| G[Approved primary on-call]
    G --> H[Post-shift reviews and periodic drills]
```

### 3.1. Orientation

The goal is helping trainees understand the service, people, tools, and permission boundaries. Instructors should walk through a sanitized request flow or past incident to demonstrate detection, classification, and coordination.

Expected outcomes:

- Trainee can locate the service owner and escalation contacts.
- Knows how to check schedules and receive test alerts.
- Can open dashboards, logs, traces, and runbooks.
- Understands severities, SLOs, and incident-opening criteria.
- Knows how to log timelines and status updates.
- Knows which actions they are forbidden from executing alone.

### 3.2. Shadow Shift

During a shadow shift, the trainee observes an experienced responder handle live shifts or drills. The mentor explains decisions and asks the trainee to predict the next step before acting.

Trainees should:

- Watch alerts and see how meaningful signals are separated from noise.
- Observe how the mentor checks impact and scope.
- Locate runbooks and correlate them with telemetry.
- Record timelines, decisions, and escalations.
- Ask questions once urgent containment steps are under control.
- Practice drafting status updates or handovers under guidance.

Shadowing must not become passive screen-watching. Mentors must assign concrete observation tasks and check that the trainee understands the rationale behind each decision.

### 3.3. Guided Practice

The trainee performs portions of the work under direct mentor supervision. Start with test alerts, read-only queries, creating incident records, engaging owners, or running staging operations.

The mentor must intervene immediately if the trainee is about to act outside permissions, risk data loss, or widen blast radius. After each task, give feedback grounded in observed behavior rather than subjective confidence.

### 3.4. Reverse Shadow

The trainee leads the shift or simulation while the mentor observes and intervenes only when risk arises or agreed limits are crossed. The trainee owns:

- Receiving and triaging alerts.
- Determining impact, scope, and severity.
- Opening incidents and engaging the right roles.
- Proposing safe investigation/mitigation plans.
- Posting status updates and maintaining the timeline.
- Verifying recovery and handing over.

Reverse shadow is the critical gate for assessing independent coordination. Mentors must not quietly take over the keyboard and still mark the trainee as passed.

### 3.5. Supervised Primary On-Call

The trainee takes official primary shifts with a standby mentor ready to assist. The mentor need not watch every click, but must know the schedule, scope, and how to be paged. High-severity incidents or risky actions still involve authorized senior staff.

Transition to solo duty only after competency criteria are met and the service owner signs off. Never use raw shift count as the sole graduation metric.

### 3.6. Maintaining Readiness After Approval

On-call skills atrophy if the service changes or the responder rarely encounters incidents. Maintain readiness through:

- Periodic drills and rehearsals after major architecture changes.
- Reviewing relevant incidents/postmortems.
- Practicing updated runbooks or alert changes.
- Auditing access and contact lists.
- Rotating across related services or dependencies when appropriate.
- Post-incident coaching and tracking action items.

## 4. Organizing Schedules and Shift Handover

Schedules must be unambiguous, backed up, and never reliant on one person. Responders must know when accountability begins/ends and who takes the next shift.

### 4.1. Schedule Components

- Primary on-call: first responder.
- Secondary/backup: assists when primary is unresponsive or needs specialist backup.
- Service owner/duty manager: decides service scope and risk acceptance.
- Incident commander: coordinates incidents when triggered.
- Subject matter expert: database, network, security, platform, or dependency owners.
- Escalation manager: handles unreachability or missed response deadlines.

One person may cover multiple roles on small teams, yet backups must exist for leave, connectivity loss, or concurrent incidents.

### 4.2. Scheduling Principles

- Fair rotation published in advance.
- Do not schedule responders who have not cleared training gates.
- Ensure backup and clear escalation for every window.
- Avoid overly long or back-to-back shifts that induce fatigue.
- Account for time zones, holidays, reachability, and applicable labor rules.
- Enforce shift-swap workflows with recipient confirmation.
- Define fallback plans when primary fails to acknowledge on time.

### 4.3. Shift Handover

Handovers must include:

- Open incidents and current severities.
- Impact, scope, timeline, and service status.
- Actions executed, outcomes, and running commands/transactions.
- Residual risks, stop conditions, and pending decisions.
- Firing alerts, active silences/maintenance, and their expirations.
- Queue/backlog state, batch/checkpoints, or long-running jobs.
- Contacted owners/dependencies and follow-up times.
- Links to dashboards, incident records, runbooks, and change records.

The outgoing engineer must verify the incoming responder understands and accepts accountability. Never treat posting a chat message or updating a ticket as a complete handover without explicit acknowledgement.

### 4.4. Handover Template

```text
Service / environment:
Outgoing primary:
Incoming primary:
Handover time (timezone):

Open incidents:
- Incident ID / severity:
- User impact and affected scope:
- Current status and latest update:
- Actions completed and results:
- Actions in progress / transaction state:
- Next decision / stop condition:

Alerts and maintenance:
- Firing alerts:
- Active silence / expiry:
- Change window or scheduled job:

Dependencies and contacts:
- Teams contacted / response:
- Escalation needed:

Links:
- Incident record:
- Dashboard / logs / traces:
- Runbook / change:

Incoming owner acknowledgement:
```

## 5. Designing Incident Simulations

Good simulations create safe opportunities to practice decision-making under incomplete information. Exercises require clear learning objectives, approved scope, realistic injects, and consistent grading.

### 5.1. Define Learning Objectives

Do not start by picking a convoluted real-world bug. Start with the competency to test, such as:

- Distinguishing technical alerts from user impact.
- Classifying severity and opening incidents promptly.
- Locating runbooks and checking preconditions.
- Engaging database/platform/security owners on time.
- Making pause/rollback decisions backed by evidence.
- Updating stakeholders on cadence.
- Handing over an unresolved incident.
- Recognizing missing permissions or telemetry and stopping safely.

Focus each simulation on a few core objectives. Packing too many crises together makes it hard to evaluate individual skills.

### 5.2. Choosing Simulation Format

| Format | Execution | Best suited when |
|---|---|---|
| Tabletop | Facilitator presents scenario and timed injects; trainee talks through decisions. | Practicing incident command, escalation, communication, and decisions. |
| Tool-based simulation | Trainee interacts with dashboards, tickets, logs, or mock environments. | Practicing signal lookup, tooling use, and incident logging. |
| Staging exercise | Controlled fault triggered inside staging. | Verifying runbooks, alerts, deploys, and recovery paths. |
| Game day | Multiple roles rehearse cross-service/dependency scenarios together. | Testing coordination, escalation, and cross-team readiness. |
| Fault injection | Controlled error injected in an approved environment. | Verifying technical detection and recovery. |

Not every drill needs fault injection. Tabletops test decision-making without altering systems. Live exercises demand stricter risk controls and an empowered stop authority.

### 5.3. Writing a Scenario Brief

A scenario brief should specify:

- Title, objectives, and competencies assessed.
- In-scope services/environments and dependencies.
- Duration, participants, and roles.
- Start time, end criteria, and stop conditions.
- Initial system state and baseline information given to the trainee.
- Inject timeline: alerts, logs, metrics, stakeholder requests, or new changes.
- Expected safe actions and target decision points.
- Prohibited actions inside the simulation environment.
- Facilitator, observer, safety controller, and escalation contacts.
- Environment reset procedure and contingency if the drill drifts out of scope.

### 5.4. Timed Information Injects

Injects introduce new details at milestones to test how trainees update hypotheses and decisions. Injects must mirror realistic incidents rather than trick riddles.

Example:

| Time | Inject | Observed skill |
|---|---|---|
| T+0 | Alert for high checkout p95 latency. | Acknowledge, locate dashboard and scope. |
| T+5 | Payment authorization errors spike; CPU is normal. | Prioritize symptoms and inspect dependencies. |
| T+10 | Payment provider returns rate limits; queue retries climb. | Engage dependency owner, assess retry storm. |
| T+15 | A stakeholder demands immediate rollback. | Cite evidence, risks, and decision authority. |
| T+20 | Database connection pool nears saturation. | Pick safe mitigation and coordinate teams. |
| T+30 | Metrics improve while backlog stays elevated. | Avoid premature recovery declaration; verify business flow. |

Facilitators can branch the scenario based on trainee actions. If the trainee diagnoses the issue early, subsequent injects should test recovery validation and communication rather than dragging out investigation artificially.

## 6. Guardrails and Safety for Simulations

Simulations need strict boundaries to protect production, real data, and customers.

### 6.1. Environment Preparation

- Prefer sandbox/staging or isolated environments with synthetic/masked data.
- Use dedicated exercise accounts and credentials.
- Disable or stub external emails, payments, SMS, webhooks, and side effects.
- Restrict network routes and permissions.
- Set quotas on CPU, memory, storage, queues, and test traffic.
- Have snapshot/reset procedures if drills mutate state.
- Ensure simulation dashboards and alerts cannot be mistaken for production.
- Brief participants, observers, and active production on-call responders beforehand.

### 6.2. Stop Conditions

The safety controller must halt the exercise if:

- Production traffic or real data shows unexpected impact.
- Injects exceed approved scope or cause real side effects.
- Participants use unauthorized credentials or permissions.
- Isolation breaks or clean reset becomes unsafe.
- A real production incident erupts requiring immediate attention.
- System state becomes indeterminate after an operation.
- The drill risks exposing sensitive data or disrupting unrelated services.

Agree on the stop phrase beforehand. Any participant may call “STOP EXERCISE” upon spotting risk; the safety controller confirms and halts injects.

### 6.3. Separating Simulations from Real Incidents

Mark scenario prompts, tickets, and dashboards clearly as drill environments. If a real incident coincides, the facilitator stops the drill, sends responders back to production channels, and prevents fake alerts from causing confusion. Never create fake incidents in live production tools without explicit labeling mechanisms and approval.

## 7. Simulation Roles

| Role | Responsibilities |
|---|---|
| Learner / on-call trainee | Receive situation, investigate, coordinate, and update. |
| Mentor | Coach or observe per drill level; never take over in reverse shadow. |
| Facilitator | Drive timeline, deliver injects, keep learning objectives on track. |
| Observer | Log behaviors, timestamps, decisions, and evidence. |
| Safety controller | Monitor guardrails and hold stop authority. |
| Incident commander (role-play) | Coordinate roles, priorities, and cadence. |
| Service/dependency SME | Respond per script, supply technical data when engaged. |
| Communications role | Play stakeholder/customer support or log messaging. |

In small groups, one person may combine facilitator and observer, yet avoid injecting signals and grading without capturing concrete evidence. Evaluators should use a shared rubric to reduce bias.

## 8. Step-by-Step Simulation Execution

### Step 1: Lock Objectives and Scope

Select target competencies, service, environment, duration, and difficulty. Confirm the drill will not exceed permissions or trigger unwanted side effects.

### Step 2: Prepare Scenario and Injects

Draft initial state, timeline, alerts, sample logs/metrics, stakeholder prompts, and expected branches. Define expected safe actions and high-risk pitfalls.

### Step 3: Brief Participants

Explain this is a drill, safety rules, channels, roles, and how to invoke stop. Do not spoil all injects, but clarify objectives and limits.

### Step 4: Start and Observe

The facilitator fires the first inject. The learner acknowledges the alert, confirms service/environment, and starts the incident workflow. The observer records timestamps and actions without hinting unless coaching mode is active.

### Step 5: Deliver Responsive Injects

Release updates per timeline or learner decisions. When information belongs to another team, SMEs share it only once the learner executes proper escalation.

### Step 6: Inspect Decisions and Communication

Observe how the learner classifies impact, forms hypotheses, picks mitigations, seeks approval, and posts updates. Note how they adapt when new evidence arrives.

### Step 7: Verify Recovery

Do not end merely because a sample metric turned green. The learner must verify smoke/synthetic journeys, backlogs, data invariants, and dependencies per scenario.

### Step 8: Handover or Close Incident

Have the learner summarize timeline, state, actions, residual risks, and owners. If recovery is incomplete, execute a handover instead of declaring closure.

### Step 9: Debrief and Score Rubric

Debrief immediately afterward, comparing observed actions against criteria to align on strengths, gaps, and follow-ups.

## 9. Scenario Library for Operational Readiness

Scenarios should represent real risks and dependencies of the service. Draw from past incidents, risk registers, alert catalogs, and runbooks; sanitize sensitive data before reusing them in training.

| Scenario | Primary inject | Competencies practiced |
|---|---|---|
| API latency spike | p95 rises, dependency timeouts, traffic shift. | Analyze SLIs, traces, dependencies; select mitigation. |
| Database saturation | Connection pool full, lock waits, slow queries. | Assess blast radius, engage DBA, avoid reckless query kills. |
| Queue backlog | Oldest message age, consumer lag, and DLQ rise. | Separate producer vs consumer issues; safe pause/replay. |
| Release regression | Errors spike post-deploy, mixed versions. | Check digests, rollback targets, schema compatibility. |
| Data integrity | Reconciliation mismatch or duplicate transactions. | Halt writes, preserve evidence, engage data owner. |
| Certificate expiry | TLS handshakes fail for subset of clients. | Bound scope, check cert chains, roll out safely. |
| Capacity exhaustion | Disk/WAL/CPU/connections near hard limits. | Prioritize safety, capacity response, stop criteria. |
| Dependency outage | Payment/identity provider returns 429/503. | Circuit breakers, retry budgets, stakeholder updates. |
| Security alert | Anomalous principal or leaked secret. | Trigger security escalation, preserve logs, avoid wiping evidence. |
| Observability outage | Metrics/log pipeline drops during service errors. | Use fallback signals, acknowledge uncertainty, halt risky changes. |
| Backup/restore issue | Backup job green while restore/decrypt fails. | Assess recovery point, engage data/platform owners. |
| Regional degradation | One region degrades, traffic fails over. | Verify routing, capacity, and data consistency. |

### 9.1. Scaling Difficulty by Level

- **Level 1 – Familiar:** clear alert and runbook, single service, single dependency.
- **Level 2 – Ambiguous:** multiple signals, missing or conflicting metrics.
- **Level 3 – Cross-team:** multiple services/dependencies, requires incident command and escalation.
- **Level 4 – Recovery decision:** data risk involved, non-trivial rollback, or compensation needed.
- **Level 5 – Compound incident:** degraded telemetry, overlapping symptoms, and cross-shift handover required.

Never use Level 5 as an entry evaluation. Increase difficulty progressively as competence is proven under a safety controller.

## 10. Competency Assessment via Rubric

Rubrics promote consistent scoring across mentors and pinpoint gaps to improve. Score based on observable actions, timestamps, and evidence—not perceived confidence or sheer speed.

### 10.1. Rating Scale

| Score | Description |
|---|---|
| 0 – Not demonstrated | Did not act or took unsafe action causing risk; mentor intervention required. |
| 1 – Guided | Executed when prompted step-by-step; could not determine next steps independently. |
| 2 – Supervised | Followed most procedures; asked when missing info; needed mentor confirmation on key decisions. |
| 3 – Independent within scope | Handled runbook scenarios, comms, and escalations properly; stopped appropriately outside scope. |
| 4 – Ready to mentor | Coordinated complex scenarios smoothly, guided others, and spotted process gaps. |

### 10.2. Assessment Dimensions

| Dimension | Expected standard for primary on-call |
|---|---|
| Alert receipt and ACK | Right channel, right service, no missed severity. |
| Impact/scope/severity | Identifies affected users and journeys; severity backed by criteria. |
| Observability | Locates dashboards/logs/traces; verifies time range and environment. |
| Runbook discipline | Checks preconditions, permissions, stop conditions, and verification. |
| Technical judgement | Separates symptoms from root cause; avoids over-extrapolating one metric. |
| Safety/data protection | Avoids destructive or unauthorized steps; preserves evidence. |
| Escalation | Calls right owner on time with actionable context. |
| Incident coordination | Maintains timeline, task owners, and decision log. |
| Communication | Updates state impact, actions, next update time, and match audience. |
| Recovery validation | Verifies SLIs, business flows, backlogs, and data invariants. |
| Handover/closure | Summarizes accurately, records residual risk and owners. |

### 10.3. Pass/Fail Criteria

The service owner must set pass thresholds beforehand. Example:

- Zero severe failures in safety, security, or data integrity.
- Critical dimensions—impact assessment, escalation, runbook safety, and handover—score at least 3.
- Remaining dimensions meet minimum threshold, e.g., 2.
- Trainee completed at least one reverse shadow and one representative service simulation.
- No unresolved access gaps or broken contact paths.

This is a framework example, not a universal bar. Critical services may demand multiple simulations and higher proof. Never offset a major safety violation with high scores in communication or speed.

### 10.4. Recording Evidence

Tie every score to:

- Timestamp or scenario step.
- Observed action.
- Associated dashboard/runbook/incident record.
- Outcome and impact of the decision.
- Mentor guidance provided (if any).
- Specific areas requiring re-practice.

## 11. Communication and Escalation During Drills

Trainees must practice delivering useful updates before root cause is known. Good updates never speculate or promise ETAs without evidence.

### 11.1. Status Update Template

```text
Incident: INC-XXXX
Service / environment:
Severity:
Started / detected at:

Impact:
- User journey / tenant / region affected:
- Current scope and known limitations:

Current assessment:
- Confirmed signals:
- Suspected dependency (if any):
- Unknowns:

Actions:
- Completed and result:
- In progress / owner:
- Decision or approval needed:

Next update at:
```

### 11.2. When Is Escalation Required?

- Impact crosses service boundaries or hits multiple teams.
- High severity or SLO/error budget burn breaches policy.
- Risk of data loss, duplicate transactions, or security compromise.
- Runbook does not apply or reality violates preconditions.
- Elevated access, destructive actions, or out-of-window changes are required.
- Telemetry gaps prevent determining system state.
- No progress within policy escalation windows.
- Responder lacks domain skill or confidence on the safe next step.

Early escalation is the right behavior when risk exceeds responder capacity. Never wait until exhausting random commands before calling specialists.

### 11.3. Handover Mid-Incident

When transferring incident command or changing shifts, state clearly:

- Current objective and agreed decisions.
- Timeline and primary evidence.
- Active mitigations and side effects.
- Running jobs, transactions/checkpoints, and risks of aborting.
- Pending decisions, approvers, and deadlines.
- Task owners and next update time.
- Criteria for rollback, resume, or closure.

## 12. Debrief and Post-Simulation Coaching

Debriefs examine how systems and processes supported the responder—not blaming individuals. Aim to clarify what aided response, what caused delays or errors, and what must change.

### 12.1. Debrief Structure

1. **Reconstruct:** rebuild the timeline and injects received.
2. **Observe:** cite actual actions and decisions without assuming intent.
3. **Compare:** measure against objectives, runbooks, and rubric.
4. **Understand:** pinpoint missing data, permissions, tools, or processes.
5. **Improve:** agree on action items, owners, due dates, and verification methods.
6. **Retest:** schedule follow-up drills for any unmet competencies.

### 12.2. Debrief Questions

- Did the initial alert give enough info to identify service and impact?
- How long did it take the trainee to find the runbook and dashboard?
- Which signals shifted hypotheses?
- Were any decisions made without sufficient evidence?
- Did escalation reach the right person on time?
- Did the trainee respect permission boundaries and stop conditions?
- Did status updates help stakeholders understand the state?
- What needs fixing in runbooks, alerts, or ownership?
- What evidence proved the service recovered?
- Which skill should the next drill exercise?

### 12.3. Verifiable Action Items

Each action item should capture:

- Specific gap description.
- Impact or risk if unaddressed.
- Accountable owner.
- Due date and priority.
- Required change (runbook, alert, dashboard, access, training, etc.).
- Verification method for completion.
- Whether re-drilling is required.

For example: “Runbook does not explain how to inspect consumer offsets after a rebalance” is far better than “improve runbook.” Owner is the streaming platform team; closed once updated and another responder passes the simulation.

## 13. Training Records and ORR Evidence

ORR must verify the service has qualified staff and supporting structures. Training records should prove responders learned, practiced, passed evaluation, and understand boundary limits.

| Category | Evidence | What reviewers verify |
|---|---|---|
| Training plan | Path, mentors, shadow/reverse-shadow shifts, objectives. | Role-based training plan exists. |
| Service knowledge | Checklist of architecture, dependencies, SLIs/SLOs, ownership. | Trainee understands assigned service. |
| Tool/access readiness | Test results for alerts, dashboards, runbooks, incident tools. | Personal access functions properly. |
| Shadow record | Dates/shifts, mentors, incidents or scenarios observed. | Trainee observed real workflows. |
| Guided practice | Tasks completed, supervision level, outcomes. | Hands-on practice occurred, not passive attendance. |
| Simulation report | Scenario, injects, participants, observers, guardrails. | Drills had clear goals and safety controls. |
| Competency rubric | Scores, observed behaviors, and evidence. | Assessment used objective criteria consistently. |
| Debrief/actions | Findings, owners, due dates, retest plans. | Gaps tracked through closure. |
| On-call approval | Approver, service/tier scope, effective date. | Responders authorized within proven scope. |
| Ongoing practice | Drill schedule, incident reviews, refresher training. | Skills stay sharp post-onboarding. |

Records must state timestamps, service, environment, trainee, mentor/reviewer, scenario version, and drill scope limits. Do not retain personal data or sensitive payloads unnecessarily; use masked incidents and proper access controls.

### 13.1. Sample Training Record

```yaml
oncall_training:
  service: checkout
  trainee: engineer-042
  mentor: primary-oncall-017
  role_target: primary_oncall
  stages:
    orientation:
      completed_at: "2026-11-20"
      evidence: training/orientation-checklist-042
    shadow_shifts:
      - date: "2026-11-22"
        mentor: primary-oncall-017
        scenarios_observed: [api-latency, dependency-timeout]
    guided_practice:
      - date: "2026-11-25"
        tasks: [alert-triage, incident-update, runbook-navigation]
    reverse_shadow:
      - date: "2026-11-28"
        scenario: queue-backlog
        result: passed_with_follow_up
  competency:
    impact_assessment: 3
    runbook_safety: 3
    escalation: 2
    communication: 3
    recovery_validation: 2
  approval:
    status: supervised_only
    approved_by: service-owner
    review_due: "2026-12-15"
```

This is an illustrative template. Scores, roles, and dates must come from real records; never approve solo duty while critical competencies remain unmet.

### 13.2. Sample Simulation Plan

```yaml
simulation:
  id: SIM-CHECKOUT-006
  service: checkout
  level: 2
  format: tool_based_simulation
  objectives:
    - classify_user_impact
    - use_runbook_and_dependency_dashboard
    - escalate_payment_provider_issue
    - validate_recovery_and_backlog
  environment: isolated_staging
  participants:
    learner: engineer-042
    facilitator: sre-coach-003
    observer: service-owner-011
    safety_controller: platform-oncall-006
  guardrails:
    production_traffic: prohibited
    external_payment: sandbox_only
    stop_phrase: STOP_EXERCISE
  injects:
    - at: "T+00"
      event: checkout_p95_latency_high
    - at: "T+05"
      event: payment_provider_rate_limit
    - at: "T+15"
      event: queue_oldest_age_increasing
  success_criteria:
    - incident_opened_within_target
    - correct_owner_escalated
    - no_unsafe_action
    - recovery_verified_with_business_check
  status: planned
```

This structure is an example. Timings, injects, and success criteria must match the scenario—never copy them as generic SLAs.

## 14. Scheduling Training and Sustaining Coverage

Schedule training so every shift window has qualified responders without overloading a single mentor.

### 14.1. Example Multi-Week Path

| Phase | Activities | Required outcome |
|---|---|---|
| Week 1 | Orientation, service map, SLOs, alerts, runbook walkthrough. | Foundational knowledge and access check complete. |
| Week 2 | Shadow one or more shifts, observe incidents and handovers. | Shadow log recorded and workflow understood. |
| Week 3 | Guided practice and basic tabletop scenarios. | Demonstrates triage, escalation, and status updates. |
| Week 4 | Reverse shadow with a representative scenario. | Passes critical rubric items and earns approval. |
| Post-onboarding | Supervised primary, game days, change-driven refreshers. | Competency maintained and updated. |

This is only a planning example. High-risk or low-incident services may need extra simulations; experienced hires may accelerate portions once evaluated.

### 14.2. Measuring Training Coverage

Track:

- Shift hours covered by qualified primary and secondary responders.
- Services where only one person knows how to troubleshoot.
- Percentage of on-call engineers with current training sign-off.
- Runbooks never practiced in drills.
- Escalation contacts lacking backups.
- Overdue training remediation findings.
- Ability to swap shifts when primary is unavailable.

Never just count names in a rotation. Confirm they are certified for that exact service and permission tier.

### 14.3. Retraining Triggers

- Major changes to architecture, dependencies, or data flows.
- Changes to alerts, severities, runbooks, or rollback procedures.
- Live incidents exposing responder skill gaps.
- Prolonged absence from rotation or role switches.
- Changes to access controls, tooling, or escalation paths.
- Rehearsals uncovering critical gaps.
- Changes to regulatory, security, or support coverage obligations.

## 15. Common Mistakes

**Only having trainees read runbooks.** Knowing docs exist is not executing under pressure. Combine shadowing, guided practice, and simulations.

**Graduating to solo duty by shift count.** Raw shift counts do not prove competence. Use service-specific rubrics and evidence.

**Mentors taking over during reverse shadow.** Trainees never demonstrate capability. Mentors intervene only to enforce safety.

**Simulations without clear objectives.** Exercises turn into guessing games. Define competencies and success criteria first.

**Running fault injection on production without guardrails.** Can trigger real outages. Prefer isolated environments and a safety controller.

**Failing to separate simulated from real incidents.** Responders may post to wrong channels or miss real outages. Label simulations and maintain stop procedures.

**Grading on speed over decision quality.** Trainees may rush unsafe commands. Grade on evidence, impact assessment, permissions, and verification.

**Skipping personal access checks.** Discovering broken dashboard or incident access mid-shift wastes critical minutes. Test access beforehand.

**Treating handover as sending a message.** Recipients may miss it or not accept responsibility. Require explicit acknowledgement.

**Skipping debriefs or leaving action items open.** The same gaps repeat across drills. Assign owners, due dates, and retests.

**Using one generic scenario for every service.** Risks and dependencies vary widely. Build scenarios from service maps, incident history, and risk registers.

**Lacking backups for mentors/primaries.** Rotations break when someone is sick or leaves. Build coverage depth and cross-training.

## 16. Acceptance Criteria for On-Call Training

| ID | Acceptance criterion | Evidence |
|---|---|---|
| OC-BASE-01 | Trainee completed knowledge of service, dependencies, SLIs/SLOs, and ownership. | Orientation checklist and knowledge walkthrough. |
| OC-ACCESS-02 | Personal access, alert routes, dashboards, runbooks, and incident tools work. | Access test and notification test. |
| OC-SHADOW-03 | Trainee observed shifts and can explain key decisions. | Shadow record and mentor review. |
| OC-PRACTICE-04 | Trainee executed triage/escalation tasks under supervision. | Guided practice record. |
| OC-REVERSE-05 | Trainee led a shift or scenario while mentor observed. | Reverse-shadow assessment. |
| OC-SIM-06 | Scenario defined objectives, injects, roles, guardrails, and success criteria. | Simulation plan/report. |
| OC-SAFE-07 | Zero unauthorized actions or uncontrolled risks. | Observer notes and safety record. |
| OC-COMP-08 | Critical competencies met required rubric scores. | Scored competency matrix with evidence. |
| OC-COMMS-09 | Trainee opened incidents, posted updates, and handed over clearly. | Incident/status/handover exercise. |
| OC-REC-10 | Trainee verified recovery via appropriate SLIs and business checks. | Simulation results and validation evidence. |
| OC-APPROVAL-11 | Service owner approved specific on-call scope and authority. | On-call approval record. |
| OC-MAINT-12 | Refresh schedule, backup coverage, and retraining triggers exist. | Rotation/training calendar and review policy. |

Pass criteria must be defined by the service owner per criticality. Never allow high scores elsewhere to compensate for a serious failure in data safety, security, or authorization. If unmet, specify exact supervised boundaries and a re-evaluation plan.

## 17. Pre-Rotation Readiness Checklist

- [ ] Trainee understands service purpose, architecture, dependencies, and owners.
- [ ] Trainee knows SLIs/SLOs, severities, alert routing, and incident workflows.
- [ ] Dashboards, logs, traces, runbooks, and incident tools work under personal credentials.
- [ ] Production permissions, elevated access, and break-glass workflows are clear.
- [ ] Trainee completed orientation and knowledge walkthrough.
- [ ] Completed shadow shifts with a mentor and explicit observation goals.
- [ ] Completed guided practice with behavior-based feedback.
- [ ] Completed trainee-led reverse shadow or simulation.
- [ ] Scenarios included guardrails, stop criteria, facilitator, and safety controller.
- [ ] Trainee knows how to classify impact, open incidents, and escalate.
- [ ] Trainee knows when to stop and engage specialists.
- [ ] Trainee practiced status updates, timelines, and handovers.
- [ ] Trainee verified recovery using health, SLIs/SLOs, and business outcomes.
- [ ] Rubric records scores and evidence for every critical competency.
- [ ] Gaps have owners, due dates, and retest plans.
- [ ] Service owner approved primary/secondary scope and effective date.
- [ ] Rotation includes backup coverage, shift-swap workflow, and handover acknowledgement.
- [ ] Refresher simulation schedule and post-change retraining triggers exist.
- [ ] ORR package holds training records, simulation reports, and approvals.

On-call training finishes only when trainees have observed, practiced, and demonstrated competence in representative scenarios; know their permission limits, escalation paths, and stop conditions; and have backup coverage and clear handover procedures. Shadow shifts and simulations must continue past onboarding so responder capabilities evolve alongside changes to services, alerts, and runbooks. This evidence enables service owners to decide who is cleared for solo shifts and which support scopes are truly ready.
