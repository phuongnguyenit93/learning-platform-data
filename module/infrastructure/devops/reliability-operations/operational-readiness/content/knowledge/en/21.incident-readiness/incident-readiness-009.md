# Preparing Post-Incident Reviews and Tracking Corrective Actions

When a service recovers from an incident, operational work is not yet over. Teams must understand what happened, why safeguards failed to prevent or sufficiently limit impact, what aided detection and recovery, and what system changes are needed to reduce recurrence risk. If an organization merely closes incidents once dashboards turn green, it misses opportunities to fix weaknesses in architecture, alerting, processes, and response capability.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, operational readiness spans ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response. Post-incident reviews (PIRs) and corrective action tracking turn incident experience into changes with owners, deadlines, and evidence of effectiveness. They also verify whether the organization can learn and improve reliability after an impactful event occurs.

This lesson covers how to decide when a review is required, prepare data and participants, build an evidence-based timeline, analyze contributing factors blamelessly, convert findings into verifiable corrective actions, manage action backlogs, and verify post-closure effectiveness. The goal is creating a repeatable learning loop that reduces risk and supplies evidence for Operational Readiness Reviews (ORR).

## 1. Purpose of post-incident reviews

A PIR is a structured review of an incident after emergency conditions are controlled. It examines systems, conditions, and decisions in context to identify concrete improvements.

A strong PIR must:

- Construct an evidence-based sequence of events.
- Quantify user, business, and SLI/SLO impact.
- Understand technical and organizational conditions contributing to the incident.
- Evaluate detection, triage, mitigation, and recovery capability.
- Capture what worked well so it can be preserved or scaled.
- Define concrete actions to prevent, detect earlier, limit blast radius, or recover faster.
- Assign each action one owner, a deadline, and completion criteria.
- Track implementation until deployed and effectiveness verified.

PIRs do not exist to blame an individual for an incident. Operators act using the information, tools, time pressure, and procedures available at that moment. Analysis must understand why choices made sense in context and how systems can be designed to better support decisions.

### Distinguishing post-incident activities

| Activity | Purpose | Output |
|---|---|---|
| Incident closure | Confirm emergency impact is controlled and closure criteria met | Completed incident record |
| Post-incident review | Analyze timeline, impact, contributing factors, and lessons | PIR report |
| Corrective action tracking | Track agreed changes after the review | Action register with owners/deadlines/evidence |
| Problem management | Address recurring or cross-service underlying issues | Problem record and long-term plan |
| Reliability improvement | Strengthen resilience, observability, capacity, and processes | Measurable changes |

These activities can connect in one workflow, but closing an incident never counts as evidence that corrective actions are finished.

## 2. Determining which incidents require a PIR

Not every minor alert or glitch warrants a full PIR meeting. Clear criteria are needed to match review depth to impact and learning value.

### Common triggers

Organizations may require a PIR when:

- An incident reaches a specified severity or impact tier.
- Availability, latency, or business SLIs significantly breach SLOs.
- Data loss, corruption, duplicate transactions, or security impact occur.
- A dependency or deployment region disrupts multiple services.
- An incident drags on, requires multiple teams, or triggers executive escalation.
- Rollback, failover, restore, or recovery fails to behave as expected.
- A near miss reveals a minor fault could have caused major impact.
- A similar incident recurs despite prior corrective actions.
- Customers, regulators, or leadership request a review.

### Selecting review depth

| Review level | When appropriate | Execution approach |
|---|---|---|
| Lightweight review | Low impact, straightforward cause and resolution | Brief timeline, lessons, and short actions |
| Standard PIR | Clear SLI/SLO impact or multi-person response | Facilitated review, evidence pack, action register |
| Major incident review | High impact, prolonged, cross-service, or data/security risk | Cross-team review, deep analysis, action approvals, leadership tracking |
| Thematic review | Multiple incidents sharing patterns or control gaps | Synthesize across incidents to address systemic trends |

Review depth must follow policy and actual impact. Never downgrade review depth simply because an outage was fixed quickly or drew few complaints; conversely, avoid heavyweight meetings for events lacking proportional learning value.

### Timing

Schedule reviews once the service stabilizes and participants have sufficient information to engage. Do not delay so long that logs, decisions, and context fade. Start gathering evidence right after the incident, hold the review within policy timelines, and track long-term actions separately.

If security or legal investigations remain active, align on scope and authorized attendees. Operational PIRs must never compromise or alter evidence belonging to an open investigation.

## 3. Preparing records and evidence before the review

The facilitator should distribute a shared information packet beforehand so the review focuses on analysis instead of hunting for logs or arguing over timestamps.

### Incident record summary

Collect:

- Incident ID, severity, affected services, and environments.
- Detection, acknowledgement, mitigation, recovery, and closure timestamps.
- Incident commander, participating teams, and escalations.
- Confirmed symptoms and impact scope.
- Customer/business impact and measured counts where available.
- SLIs/SLOs, error budgets, and telemetry during the incident window.
- Changes near start time: releases, configs, migrations, policies, dependencies.
- Actions executed, outcomes, and rationale.
- Customer and stakeholder communication history.
- Open issues or active temporary measures.

### Technical evidence

- Dashboards, metrics, and alert histories.
- Logs, traces, correlation IDs, and deployment events.
- Queue depth, oldest message age, retries, and dead-letter counts if relevant.
- Database states, query/lock metrics, migrations, and backup references.
- Network, DNS, certificates, and dependency health.
- Audit logs for privileged operations or production changes.
- Exact runbook versions used.
- Change records, approvals, and pipeline/artifact references.
- Related rollback, failover, restore, or recovery drill results.

### Preserving and sanitizing data

Record sources, time windows, timezones, collectors, and evidence references. Never edit logs or screenshots to make timelines appear cleaner. If telemetry gaps exist, document what is missing and how it limits conclusions.

Mask or strip tokens, secrets, personal data, and unnecessary customer payloads. PIRs should link to access-controlled evidence rather than copying raw sensitive payloads into widely shared docs.

### Pre-read packet

Send ahead:

- Neutral incident summary with milestones and impact.
- List of open questions to clarify.
- Access-controlled links to evidence.
- Relevant runbooks and versions.
- Actions already created during the incident.
- Review agenda and goals.

Participants must know the review focuses on learning and improving systems—never ask responders to prepare personal self-criticisms.

## 4. Choosing participants and the facilitator role

PIRs need people who understand the system and operational reality, without necessarily inviting everyone who ever received an alert. Invite enough perspectives to explain decisions and impact.

### Core roles

- **Facilitator:** guides discussion, keeps focus on evidence, encourages openness, and prevents personal blame.
- **Incident commander:** explains objectives, decisions, and coordination during the incident.
- **Service owner/technical lead:** explains architecture, failure modes, dependencies, and service state.
- **On-call/responders:** share triage context, actions taken, information available at the time, and friction points.
- **Operations/SRE:** evaluates alerts, SLIs/SLOs, capacity, runbooks, and recovery.
- **Security/data/network/platform owners:** join when their domains contributed to the event.
- **Scribe:** captures timeline refinements, findings, decisions, and actions.
- **Action owners:** accept assigned actions and clarify resources/dependencies.

### Facilitator responsibilities

The facilitator does not need authority to declare every root cause alone. They must:

- Distinguish confirmed facts from hypotheses.
- Ask what information and constraints existed at decision moments.
- Surface differing perspectives without forcing artificial consensus.
- Keep discussion within scope and time.
- Capture what worked well.
- Turn broad opinions into testable questions.
- Ensure every action gets an owner, deadline, and verification criteria.

If the facilitator was deeply involved in the incident or holds a stake in conclusions, consider an independent facilitator for objectivity.

## 5. Building an evidence-based timeline

Timelines ground understanding of the event. They must capture not just when systems failed, but when people and tooling detected, decided, and acted.

### Milestones to include

- T0: earliest condition or change linked to the incident.
- Detection: alert or user report first surfaced.
- Acknowledgement: on-call accepted responsibility.
- Triage: severity classified and initial scope established.
- Declaration: incident declared and commander assigned.
- Mitigation: first action reducing impact.
- Recovery: SLIs/functions returned within acceptable bounds.
- Validation: post-recovery data and business verification.
- Communication: key stakeholder/customer notices.
- Resolution/closure: closure criteria satisfied.

Not every incident captures every milestone. Write "unknown" when evidence is lacking rather than inventing false precision.

### Timeline table

| Time (UTC) | Event | Evidence source | Confidence |
|---|---|---|---|
| 09:12 | Deployment started | Pipeline event | High |
| 09:18 | Error rate crossed threshold | Monitoring alert | High |
| 09:21 | On-call acknowledged | Paging record | High |
| 09:29 | Incident commander declared incident | Incident record | High |
| 09:42 | Rollout paused | Deployment audit event | High |
| 10:05 | Traffic shifted back to stable version | Load balancer/deployment event | High |
| 10:17 | Synthetic transaction passed | Test result | High |
| 10:30 | SLI returned within threshold | Metrics dashboard | High |

This table illustrates formatting only. Real milestones must come from source systems in a consistent timezone.

### Handling timestamps and conflicts

Systems may record event time and ingestion time differently. Clocks can skew or logs arrive late. When two sources disagree:

- Retain both source timestamps and ingestion timestamps.
- Document which source took precedence and why.
- Correlate via sequences, trace IDs, request IDs, or change IDs.
- Mark uncertain intervals explicitly.
- Never alter source records to fit a preferred narrative.

### Recording what did NOT happen

Document when alerts failed to fire, dashboards showed blank data, escalations failed to trigger, or runbooks could not be found. Missing signals are often critical contributing factors.

## 6. Quantifying user and SLO impact

A PIR must answer what the incident broke, for how long, and by how much. "Service was slow" or "some users saw errors" is too vague to prioritize actions.

### Technical impact

- Availability and request success rates.
- p95/p99 latency.
- Throughput and saturation.
- Queue backlog, oldest message age, and missed deadlines.
- Error budget consumed and burn rate.
- Database, storage, network, and dependency health.
- Detection, mitigation, and recovery durations.

### Business impact

- Failed, delayed, or duplicated transaction counts.
- Affected orders, payments, invoices, or jobs.
- Affected tenants, regions, or user segments.
- Lost, corrupted, or unreconciled data.
- External side effects (emails, webhooks, payment providers).
- Backlog duration and catch-up workload.

### Separating known from unknown scope

Document explicitly:

- Verified figures from telemetry or business records.
- Estimates and calculation methods.
- Unquantifiable groups.
- Windows with missing data.
- Assumptions behind estimates.

Never multiply an overall average error rate across total traffic if failures hit only one route or tenant. Never conclude zero data loss solely from database uptime; run business reconciliation where appropriate.

## 7. Blameless analysis of contributing factors

Incidents typically emerge from converging conditions: changes, design flaws, alerts, dependencies, capacity limits, missing runbooks, and operational pressure. Blaming a single "human error" rarely prevents recurrence.

### Analytical questions

- Which conditions made the incident possible?
- Why wasn't the change or fault caught before production?
- Which guardrails existed and why were they insufficient?
- What information did responders have at decision time?
- Were runbooks and permissions adequate?
- Why did mitigation take as long as it did?
- What widened the impact scope?
- Were there chances to detect or mitigate earlier?
- Which actions accelerated recovery?

### Categories of contributing factors

- Architecture/design: single points of failure, coupling, isolation, fallbacks.
- Change/release: rollouts, compatibility, migrations, validation.
- Capacity/performance: headroom, saturation, queues, quotas.
- Dependencies: timeouts, retries, circuit breakers, vendor failures.
- Observability: missing metrics, alert thresholds, trace/log gaps, dashboards.
- Process: approvals, change windows, escalation, communication.
- People/knowledge: training, skill coverage, fatigue, handoffs.
- Security/data: privileges, secrets, integrity, backups, audits.

### Using 5 Whys and causal graphs

5 Whys helps trace symptoms back to systemic conditions, though not every incident fits a single linear chain. Use fishbone diagrams or causal graphs to capture parallel contributing branches.

Example:

1. Queue backlog grew because completion rate dropped.
2. Completion rate dropped because consumers waited on the payment provider.
3. Provider slowed down and retry concurrency climbed.
4. Retry policy did not cap total concurrency during provider degradation.
5. Pre-release capacity testing did not simulate prolonged provider slowdown.

The useful finding is not "consumer processed slowly," but untested retry limits, dependency simulation, and backpressure controls.

### Distinguishing triggers, contributing factors, and consequences

- **Trigger:** initiating event or change that exposed a fault condition.
- **Contributing factor:** condition increasing likelihood or severity of impact.
- **Control gap:** missing or ineffective preventive, detective, or mitigating control.
- **Impact:** consequence to users, data, or services.

An incident may have multiple triggers or no single provable trigger. Phrase findings as "confirmed contributing factors" whenever evidence cannot isolate one root cause.

## 8. Reviewing detection and response capability

PIRs must assess response quality alongside the initial technical fault.

### Detection

- Did alerts fire on time?
- Were signals tied to SLIs/SLOs or business impact?
- Did users report the outage before monitoring caught it?
- Did alerts carry enough context for triage?
- Were there log, metric, trace, or audit gaps?

### Triage and coordination

- Was severity classified accurately?
- Were the incident commander and owners assigned promptly?
- Did teams duplicate investigations due to weak coordination?
- Did handoffs preserve state and next actions?
- Did escalation reach the right specialists?

### Mitigation and recovery

- Was the runbook current and easy to locate?
- Did on-call have needed permissions and tools?
- Were rollback/failover/feature flags effective?
- Did actions introduce side effects or data risks?
- Was recovery verified at the business level?

### Communication

- Were stakeholders updated at the agreed cadence?
- Did messaging separate facts, hypotheses, and estimates?
- Did customers receive appropriate information?
- Were service restoration and incident closure communicated accurately?

Capture what worked well—such as helpful alerts, fast backup takeovers, or clear verification steps in runbooks—so positive practices persist.

## 9. Turning findings into corrective actions

A finding only matters when it produces a concrete change or an authorized risk acceptance. Avoid vague actions like "improve monitoring," "review process," or "train team" with no target outcome.

### Action categories

- **Prevent:** lower incident probability (validation, compatibility checks, policy guardrails).
- **Detect:** catch earlier (SLIs, alerts, audits, synthetic checks).
- **Mitigate:** bound blast radius (bulkheads, rate limits, isolation, feature flags).
- **Recover:** speed up restoration (rollback automation, backup/restore tests, failover).
- **Learn/coordinate:** strengthen runbooks, ownership, training, handoffs, communications.

### Anatomy of a strong action

A corrective action should specify:

- Finding: which PIR finding it addresses.
- Desired outcome: state or risk to change.
- Scope: affected services, components, environments, and teams.
- Action: concrete work to execute.
- Owner: single accountable individual or role.
- Collaborators: supporting teams.
- Priority/risk: rating and rationale.
- Due date: target completion date.
- Dependencies: required decisions, budget, or prerequisite changes.
- Acceptance criteria: conditions proving implementation finished.
- Verification method: how effectiveness will be checked.
- Evidence reference: links to PRs, tests, drills, dashboards, or change records.

### Writing verifiable actions

| Vague action | Verifiable action |
|---|---|
| Improve queue alerts | Add oldest-message-age alert aligned with 2-minute SLO, add owner/runbook, and test via backlog drill |
| Increase DB reliability | Configure and drill restore in staging, proving target RTO/RPO with evidence |
| Train on-call | Two backups complete rollback drill and earn reviewer sign-off on skill matrix |
| Fix release process | Add schema compatibility gate and prove pipeline blocks incompatible migrations |
| Improve observability | Propagate trace IDs into structured logs and test drill-down across three services |

Actions should state the target outcome rather than mandating one rigid solution before evaluating options. Log hypotheses and discovery tasks when more data is needed to pick a design.

## 10. Prioritizing actions by risk

Teams cannot fix every finding at once. Priority must reflect residual risk, recurrence likelihood, blast radius, and detectability.

### Prioritization criteria

- Incident severity and blast radius.
- Recurrence likelihood and current exposure.
- Impact on SLOs, data, security, or business obligations.
- Ability to detect before impact occurs.
- Single-person or single-component dependencies.
- Reversibility difficulty and recovery duration.
- Solution cost, complexity, and dependencies.

### Reference tiers

| Level | Handling |
|---|---|
| Critical | Mitigate immediately or obtain explicit risk acceptance; executive tracking |
| High | Assigned owner and near-term deadline; frequent progress reviews |
| Medium | Scheduled into planned backlog and reviewed at reliability reviews |
| Low | Bundled with related improvements or handled as capacity allows |

Map tiers to organizational policy. Never let an aggregate score mask a severe data or security risk beneath other factors.

### Separating immediate mitigation from long-term fixes

An action may split into two parts:

- Immediate mitigation to lower risk now (e.g., cap concurrency or enable guardrails).
- Permanent fix addressing systemic causes (e.g., fix retry policies and add dependency failure tests).

Record expiration dates, owners, and removal criteria for temporary mitigations. Never let workarounds become permanent configurations without formal review.

## 11. Assigning owners, deadlines, and resources

Every action needs one accountable owner to prevent shared team names leaving nobody responsible for follow-through.

### Owners and collaborators

- Owner is accountable for driving the action to acceptance criteria.
- Collaborators supply needed changes or domain expertise.
- Reviewer verifies technical quality and scope.
- Approver accepts changes or residual risks per policy.
- Action coordinator tracks portfolio progress across multiple teams.

Owners may be specific roles or individuals in issue tracking. If an owner changes teams, transfer ownership and reconfirm deadlines.

### Setting realistic deadlines

Deadlines should reflect:

- Risk level and acceptable exposure window.
- Technical complexity and dependencies.
- Committed engineering capacity.
- Change windows and testing requirements.
- Whether interim mitigations cover risk until the permanent fix ships.

Never set arbitrary dates just to keep an action register tidy. If a deadline cannot be met, the owner must flag blockers, interim mitigations, and a revised review date.

### Acceptance criteria and verification

"PR merged" or "ticket closed" does not automatically prove risk dropped. Adding an alert is only complete once the rule evaluates, pages the right owner, links a reachable runbook, and passes detection testing.

Separate:

- Implementation complete: change deployed.
- Verification complete: acceptance criteria checked.
- Effectiveness confirmed: evidence proves risk, likelihood, or impact dropped.

For some actions, effectiveness only becomes clear across an observation window or subsequent drill. Track these states explicitly.

## 12. Tracking corrective actions to closure

An action register must serve as the canonical source for status, owners, deadlines, blockers, and evidence. Lists buried in meeting notes or chat threads fail across teams and time.

### Reference workflow statuses

- Proposed: suggested, not yet accepted.
- Accepted: approved for planning.
- Planned: assigned owner, priority, and deadline.
- In Progress: actively worked.
- Blocked: stalled on dependency or decision.
- Implemented: change deployed, awaiting verification.
- Verified: acceptance criteria checked.
- Effectiveness Review: observing post-deployment impact.
- Closed: owner/reviewer confirmed evidence and residual risk.
- Risk Accepted: risk formally accepted by authorized role with expiry.
- Rejected/Duplicate: not pursued, with rationale and cross-reference.

Never jump straight from In Progress to Closed without criterion evidence. Risk Accepted actions require an approver, rationale, expiry/review date, and compensating mitigation.

### Action register fields

| Field | Purpose |
|---|---|
| action_id | Stable unique identifier |
| incident_id | Originating incident/PIR |
| finding_id | Linked finding |
| description | Concrete task and desired outcome |
| priority | Risk-based priority |
| owner | Single accountable person/role |
| collaborators | Supporting teams |
| created_at/due_date | Creation and target completion dates |
| status | Workflow state |
| blocker/dependency | Impediments or prerequisite work |
| acceptance_criteria | Conditions for implementation completion |
| verification/evidence | Verification method and evidence links |
| reviewer/approver | Confirming authority |
| last_updated_at | Most recent update date |
| risk_acceptance | Risk acceptance details if applicable |

### Periodic reviews

During reliability or operational reviews, inspect:

- Open critical/high actions.
- Overdue actions and days overdue.
- Blocked actions and who can clear blockers.
- Implemented actions awaiting verification.
- Repeated actions across multiple incidents.
- Closed actions where matching incidents still recur.
- Expiring risk acceptances.

Escalate overdue actions by risk tier. Never downgrade priority merely because a deadline slipped.

## 13. Verifying effectiveness post-implementation

An action can be executed accurately yet fail to lower the intended risk. Always verify both implementation and outcome.

### Verification methods

- Automated or integration tests.
- Load/failure tests.
- Game days or recovery drills.
- Alert simulations and paging tests.
- Runbook walkthroughs with a different on-call responder.
- Audit/permission checks.
- SLI/SLO and incident trends over an observation window.
- Configuration/runtime state reviews.
- Data integrity or reconciliation checks.

### Pre-defining effectiveness criteria

Examples:

- Detection time drops from 12 minutes to under 3 minutes in alert drills.
- Rollback rehearsals meet approved RTO.
- Zero critical messages miss deadlines under workload tests.
- Two backups complete recovery without relying on a single expert.
- New alert detects injected failure and pages primary/secondary accurately.

Metrics must derive from baselines, SLOs, and service risks—avoid unmeasurable goals or metrics disconnected from the finding.

### Observation windows

Some changes require observation across multiple releases, load cycles, or incident windows. Record:

- Pre-action baseline.
- Deployment date.
- Evaluation window.
- Confounding factors (traffic, dependency, or architecture shifts).
- Outcomes and confidence level.
- Decision to keep, adjust, or replace the action.

Do not declare success merely because an incident did not recur over a few days if that failure mode is rare. Use safe drills or controlled fault injection to gather evidence sooner.

## 14. Handling overdue, blocked, or obsolete actions

Action backlogs represent active operational risk. Leaving critical actions unaddressed without mitigation means a finished PIR did not actually reduce risk.

### When an action is overdue

1. Owner updates rationale and actual status.
2. Reassess residual risk and current exposure.
3. Confirm active interim mitigations.
4. Propose revised deadline and needed resources.
5. Escalate to appropriate owners/approvers per policy.
6. Log decisions and risk acceptances if remediation remains deferred.

### When an action is blocked

- Record concrete dependencies rather than writing "waiting."
- Name the team able to clear the blocker.
- Split off independent subtasks.
- Evaluate alternatives or interim mitigations.
- Set a blocker review date.

### When an action becomes obsolete

A new architecture or another action may resolve a finding. When cancelling/merging:

- Record the rationale.
- Link the superseding action or completed change.
- Confirm the original finding is no longer exposed.
- Obtain reviewer/owner sign-off.

Never delete actions from the register simply to shrink backlog counts.

## 15. Running an effective PIR meeting

A structured agenda keeps discussions focused and yields concrete outputs.

### Reference agenda

1. State goals, blameless principles, and scope.
2. Summarize impact, severity, and SLIs/SLOs.
3. Confirm timeline and evidence.
4. Analyze triggers, contributing factors, and control gaps.
5. Review detection, response, mitigation, recovery, and communications.
6. Recognize what worked well and should continue.
7. Propose corrective actions and interim mitigations.
8. Assign priorities, owners, deadlines, and acceptance criteria.
9. Confirm reviewers, verification methods, and follow-up dates.
10. Confirm report contents, audiences, and sharing rules.

### Deepening discussion questions

- What made the incident possible under those conditions?
- What information was visible at decision time?
- Were alternative options viable given information available then?
- Why did alerts miss or fire late?
- Did runbooks match reality and on-call permissions?
- Were any dependencies or capacity limits untested?
- Which actions effectively reduced impact?
- If the same conditions occurred tomorrow, what would behave differently?

### Managing disagreements

When teams hold differing views:

- Record each hypothesis separately.
- State what evidence would distinguish them.
- Assign someone to gather added evidence.
- Never force premature consensus without basis.
- Update the report once new facts arrive.

A PIR may leave a finding "undetermined" if data is lacking. Document evidence gaps and observability actions instead of fabricating certainty.

## 16. Writing PIR reports and sharing lessons

Reports must give non-participants enough context to understand impact, progression, findings, and actions.

### Report structure

- Executive summary.
- Service, environment, incident ID, and severity.
- Customer/business impact and SLIs/SLOs.
- Detection, response, mitigation, and recovery timeline.
- Technical narrative and dependencies.
- Triggers, contributing factors, and control gaps.
- What went well.
- Corrective actions and interim mitigations.
- Owners, priorities, due dates, and verification plans.
- Evidence links and data limitations.
- Risk acceptances or open issues.

### Tailoring sharing by audience

- Service team: technical specifics and implementation actions.
- Operations/on-call: runbook, alert, and escalation changes.
- Platform/security/data: domain and dependency findings.
- Leadership: impact, residual risks, critical actions, support decisions.
- Customers/stakeholders: appropriate impact summaries and improvements per communications policy.

Never publish raw logs, credentials, personal data, or security-sensitive details in broad reports. Use access-controlled evidence references.

### Turning lessons into organizational change

When multiple services hit the same pattern, escalate findings into thematic reviews or platform reliability initiatives. For instance, recurring retry-storm incidents may warrant platform-wide retry/backoff standards rather than isolated per-team patches.

## 17. Tracking PIR and action quality trends

Measuring the review process spots where learning stalls or findings fail to drive improvements.

### Process metrics

- Percentage of eligible incidents receiving a PIR.
- Time from incident closure to PIR.
- Time from PIR to action assignment.
- Percentage of actions with owners, deadlines, and acceptance criteria.
- On-time completion rate for critical/high actions.
- Overdue action counts and age.
- Percentage of implemented actions still unverified.
- Percentage of actions confirmed effective.
- Rate of reopened or superseded actions.

### Outcome metrics

- Repeat incident frequency by contributing factor.
- SLI/SLO and error budget trends.
- Detection, mitigation, and recovery times.
- Pass rate for rollback/restore drills.
- Actionable alert ratio.
- Percentage of runbooks verified.
- Single-person or single-component dependency concentration.

Never optimize purely for action-closure velocity. Closing tickets quickly without verification inflates metrics while leaving risk intact. Read metrics alongside finding quality, severity, and verification evidence.

## 18. Example: PIR following an Order Service backlog incident

Suppose a release increased retry concurrency in a payment worker. During peak load, the payment provider slowed down, consumers retried aggressively, completion rates dropped below arrival rates, and oldest message age breached business deadlines. Users saw delayed order updates; some payment operations required reconciliation.

### Evidence summary

- Queue-depth alert fired only after backlog grew substantially.
- No oldest-message-age alert existed.
- Traces showed slow payment calls and repeated retries.
- Dashboards showed completion rate trailing arrival rate.
- Runbook instructed scaling consumers without noting provider quota limits.
- On-call paused rollout and reduced concurrency; backlog drained once the provider stabilized.
- Reconciliation flagged a set of unknown operations needing verification.

### Analysis

Contributing factors:

- Retry policy did not bound concurrency against dependency health.
- Capacity tests omitted prolonged provider latency scenarios.
- Alerts focused on queue depth, missing oldest age and growth rate.
- Runbooks lacked guidance distinguishing consumer bottlenecks from provider quotas.
- Backup on-call had not practiced reconciliation.

Do not conclude "on-call scaled consumers wrongly." Responders followed the existing runbook; the review must fix guidance and telemetry so safer choices are clear.

### Corrective actions

| ID | Action | Priority | Owner | Acceptance/verification |
|---|---|---|---|---|
| ACT-01 | Add oldest-age and backlog-growth alerts tied to SLO deadlines | High | Observability owner | Alert simulation pages primary/secondary accurately |
| ACT-02 | Cap retry concurrency; add backoff and jitter keyed to provider health | Critical | Payment team | Failure test prevents retry storms |
| ACT-03 | Document provider quotas and dependency capacity in runbook | High | Service owner | On-call walkthrough completed |
| ACT-04 | Rehearse reconciliation and train two backups | High | Operations lead | Skill matrix and drill evidence updated |
| ACT-05 | Add provider slowdown scenarios to capacity tests | Medium | Performance owner | Test report proves backlog drains within target |

### Tracking

Action owners update statuses and evidence in the register. Once ACT-01 and ACT-02 ship, the team runs a failure drill. Actions close only after alerts fire cleanly, retries stay bounded, and backlogs recover without overloading the provider. An extra production window confirms metric stability.

## 19. Sample action register

Use a structured table or issue tracker as the canonical store. This YAML snippet illustrates structure only:

~~~yaml
incident_id: "INC-2026-042"
pir:
  status: "published"
  facilitator_role: "reliability-lead"
  reviewed_at: "2026-12-01"
  evidence_ref: "PIR-EVIDENCE-042"
actions:
  - action_id: "ACT-01"
    finding_id: "F-03"
    description: "Alert oldest message age against SLO deadline"
    priority: "high"
    owner: "observability-team"
    collaborators:
      - "order-service-team"
    due_date: "2026-12-15"
    status: "in_progress"
    acceptance_criteria: "Alert simulation pages on-call accurately with runbook link"
    verification_method: "alert-exercise"
    evidence_ref: null
    last_updated_at: "2026-12-01"
~~~

Each action needs its own record for filtering, assignment, reminders, and cross-incident reporting. Do not leave action lists trapped inside static PIR documents if cross-team tracking is required.

## 20. Evidence required in Operational Readiness Review

ORR must verify the organization has a post-incident learning workflow and can prove corrective actions reduce risk.

| Evidence | What to verify |
|---|---|
| PIR policy | Triggers, severity tiers, timelines, and review scope |
| Incident evidence package | Timelines, alerts, metrics, logs, traces, changes, impact |
| Facilitator/participant roles | Facilitators, responders, owners, reviewers |
| PIR report | Impact, contributing factors, detection/response, lessons |
| Action register | Findings, actions, priorities, owners, due dates, status |
| Acceptance criteria | Concrete conditions proving implementation |
| Verification evidence | Tests, drills, alert simulations, metric outcomes |
| Overdue/escalation process | Handling delayed/blocked actions and risk acceptances |
| Thematic reviews | Recurring trends and cross-service actions |
| Learning dissemination | Updated runbooks, alerts, training, service standards |
| Ownership | Accountable maintainers and effectiveness reviewers |

### ORR questions

- Do eligible incidents receive PIRs per policy?
- Does evidence reconstruct timelines and impact?
- Do PIRs analyze systemic conditions without blaming individuals?
- Do findings link to concrete corrective actions?
- Does every action have one owner, priority, due date, and acceptance criteria?
- How are overdue critical/high actions escalated?
- Are implementation completion and effectiveness confirmation separated?
- Is verification evidence accessible and independently inspectable?
- Are recurring actions aggregated into thematic improvements?
- Are runbooks, alerts, training, and service catalogs updated post-incident?

If actions close when PRs merge without effectiveness evidence, ORR lacks proof that risk actually dropped.

## 21. Checklist before concluding PIR and handing off actions

Before wrapping up a review:

- [ ] Incident eligibility and review level confirmed.
- [ ] Evidence preserved with sources, timestamps, and proper access controls.
- [ ] Technical and business impact quantified or limitations stated.
- [ ] Timeline separates event time, detection, acknowledgement, mitigation, and recovery.
- [ ] Triggers, contributing factors, and control gaps backed by evidence.
- [ ] What worked well and response-enabling conditions documented.
- [ ] Analysis considers information and constraints visible at decision moments.
- [ ] Each key finding has a corrective action or risk decision.
- [ ] Actions include owners, collaborators, priorities, due dates, and acceptance criteria.
- [ ] Verification methods and expected evidence references specified.
- [ ] Temporary mitigations carry expiries/review dates and owners.
- [ ] Action register serves as canonical store with workflow statuses and escalation.
- [ ] Implemented actions are not marked verified until tested.
- [ ] Overdue/blocked actions have decisions and accountable owners.
- [ ] PIR report shared appropriately by audience without exposing sensitive data.
- [ ] Runbooks, alerts, SLIs/SLOs, training, and service ownership updated where needed.
- [ ] Follow-up schedule set to confirm effectiveness.

## Conclusion

Post-incident reviews turn past incidents into verifiable improvement opportunities. Evidence and timelines establish shared facts; blameless analysis uncovers systemic conditions; corrective actions convert findings into owned, prioritized, time-bound changes with clear completion criteria.

Actions truly close only once implementation is verified and effectiveness is confirmed against risk. Tracking overdue, blocked, recurring actions and risk acceptances keeps remaining risk visible. When PIRs, action registers, runbooks, alerts, and reliability reviews connect, ORR gains tangible proof that the organization not only recovers from incidents, but learns how to reduce the likelihood and impact of the next one.
