# Preparing Scenarios, Facilitators, and Stop Criteria

An incident drill can become useless—or risky—if you simply gather people and abruptly announce "production is down." Participants will not know whether the goal is practicing triage, Incident Command, or data recovery; facilitators may inadvertently hint at answers; an inject might mislead the team into thinking a real outage is underway; or a test action might alter systems outside expected bounds. Without stop criteria, participants may continue an activity that has crossed safety limits.

**Preparing scenarios, facilitators, and stop criteria** is the capability to design an exercise with clear learning objectives, approved scope, realistic situations, transparent roles, and safe termination mechanisms. Organizers must identify the capabilities to observe, write the scenario and timed injects, prepare simulated data/artifacts, assign facilitator/controller/observer/safety lead roles, align communication channels, and define who holds pause or stop authority.

A strong exercise creates opportunities to practice decisions under pressure while maintaining clear boundaries between simulation and production. The scenario does not need to trick participants; it needs to expose how the team receives signals, assesses impact, assigns roles, communicates, selects mitigations, and verifies recovery. Stop criteria protect people, services, data, and exercise integrity; stopping on time is sound operational governance, not participant failure.

This lesson belongs to the **Drills and Training** chapter of the DEVOPS_INCIDENT_MANAGEMENT module. The module builds service incident management capability from detection, impact severity classification, and establishing Incident Command through investigation, mitigation, and recovery verification, while developing emergency communication, blameless postmortems, runbook improvement, and response drills. This content focuses on scenario preparation, role organization, and safety controls before and during an exercise.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Define objectives, capabilities, and hypotheses to test in an incident exercise.
2. Select an exercise format aligned with risk and objectives.
3. Build scenarios, timelines, injects, expected observations, and decision points.
4. Define scope, assumptions, permitted system interactions, and prohibited activities.
5. Assign exercise sponsor, exercise director, facilitator, controller, participants, observers, evaluators, and safety lead.
6. Prepare communication channels, synthetic data, reference documents, and rules distinguishing exercises from real incidents.
7. Define pause, stop, and abort criteria along with activation authority.
8. Deliver injects without leading or distorting participant behavior.
9. Collect evidence and evaluate against objectives rather than impressions.
10. Lead debriefs, record action items, and track post-exercise improvements.

## 1. Start with Learning Objectives

Do not start writing an incident story before deciding what needs to be learned. An exciting scenario that tests no specific capability rarely yields measurable improvements.

### 1.1. Selecting Capabilities to Exercise

Candidate capabilities include:

- Recognizing alerts and verifying user/business impact.
- Triage, severity assessment, and incident declaration.
- Establishing Incident Command, assigning roles, and maintaining situational awareness.
- Coordinating across multiple teams or service owners.
- Making containment/mitigation decisions within authority bounds.
- Preserving evidence and handling data/security concerns.
- Writing status updates and managing stakeholder communications.
- Executing runbooks, failovers, rollbacks, or recovery verification.
- Shift handovers and fatigue management.
- Debriefing, postmortems, and converting findings into action items.

An exercise should prioritize a small number of observable objectives. Secondary capabilities may be observed, but do not attempt to cover the entire incident lifecycle in one short session.

### 1.2. Writing Observable Objectives

Objectives should describe observable behavior and expected evidence.

Insufficiently clear example:

> "The team understands Incident Command better."

Assessable example:

> "Within 10 minutes of receiving the checkout degradation inject, the team identifies initial impact and scope, assigns an Incident Commander and Scribe, opens an incident record, and announces the coordination channel per internal procedure."

A good objective answers:

- Who must act?
- Under what conditions?
- What behavior/result should be observed?
- Where is evidence collected?
- Are there time or quality constraints?

### 1.3. Defining Hypotheses to Test

Examples:

- On-call can locate the runbook from the alert without guidance from its author.
- The IC can maintain a single canonical status source when multiple teams provide updates.
- The Payment Owner knows when to stop retries and begin reconciliation.
- The Safety Lead can halt the exercise before activity crosses scope boundaries.
- On-call responders can distinguish an exercise inject from a real alert.

Hypotheses guide inject and evidence selection. If a hypothesis was not tested, do not claim the exercise proved that capability.

## 2. Choosing the Appropriate Exercise Format

Exercise format determines interaction depth, realism, cost, and risk.

| Format | How It Works | Best Suited For |
| --- | --- | --- |
| Tabletop | Discussing scenario, decisions, and roles around a table | Practicing IC, communications, escalation, policy |
| Walkthrough | Stepping through a runbook/playbook, checking prerequisites | Checking clarity and document findability |
| Simulation | Operating within simulated environments/data | Practicing triage, telemetry, tool workflows |
| Game day | Introducing controlled faults in an approved environment | Testing resilience, failover, alerts, and automation |
| Functional exercise | Multiple teams execute real functional tasks within scope | Testing cross-workstream coordination |
| Full-scale exercise | Many roles, systems, and procedures coordinated at scale | Testing organization-wide response readiness |

Not every exercise requires runtime impact. A tabletop can expose missing authority or communication gaps without inducing system faults.

### 2.1. Progressive Escalation of Realism

A sensible progression starts with walkthroughs, followed by tabletops, simulations, and finally controlled game days. Increase realism only when:

- Objectives are clear.
- Scope and safety boundaries are approved.
- Runbooks and rollback paths are ready.
- Facilitators and a safety lead are assigned.
- The test environment is adequately isolated.
- Relevant teams are notified per the approved plan.

### 2.2. Selecting Fidelity by Objective

Realism does not mean total surprise. Time pressure, multiple injects, and incomplete information can simulate stress without spoofing production alerts or making customers believe a live service is down.

## 3. Defining Scope and Safety Boundaries

The exercise plan must specify what is in scope and what is prohibited.

### 3.1. Scope Statement

Document:

- Participating services, dependencies, and environments.
- Regions, tenants, cohorts, or test data in use.
- Start/end times.
- Participating teams and roles.
- Simulated tools, chat channels, dashboards, and tickets.
- Permitted actions.
- Actions requiring separate approval.
- Out-of-scope systems and data.

### 3.2. Separating Exercise Environments from Production

Prefer:

- Sandboxes/staging with production-like configuration.
- Synthetic tenants or test accounts.
- De-identified/synthetic datasets.
- Dedicated alert channels.
- Incident records prefixed with EXERCISE.
- Dashboards/endpoints marked TEST.

If an exercise includes an approved production component, explicitly list which component, who approved it, blast-radius limits, guardrails, rollback, and stop authority. Never assume "game day" implies permission for production fault injection.

### 3.3. Actions Typically Excluded or Strictly Controlled

- Deleting or modifying real data.
- Sending real payments, refunds, or transactions.
- Revoking real credentials/permissions.
- Disabling shared services, regions, or dependencies.
- Generating load that could impact customers.
- Changing production routing, DNS, or firewalls.
- Sending external communications outside the organization.
- Running destructive commands without a sandbox and approval.

If the goal is practicing decisions around such actions, use simulated injects and require participants to state approvals and stop conditions rather than executing them for real.

## 4. Building the Scenario

The scenario provides background context so participants understand the setup. It is not a full answer key and should not reveal all developments upfront.

### 4.1. Scenario Components

- **Background:** relevant systems, services, user journeys, and architecture.
- **Normal operating context:** SLOs, baselines, dependencies, on-call schedules.
- **Initial condition:** pre-incident state.
- **Trigger:** the event initiating the failure path.
- **Symptoms:** signals observable by participants.
- **Impact:** affected users/business processes.
- **Constraints:** technical, policy, staffing, and authority limits.
- **Unknowns:** information unavailable at the start.
- **Learning objectives:** capabilities to observe.
- **Expected decisions:** key decision points—not a single rigid answer.

### 4.2. Keeping Scenarios Realistic

Base scenarios on:

- Sanitized past incidents/postmortems.
- Failure modes in architecture/service maps.
- Risk registers or control gaps.
- Recent service/dependency changes.
- Findings from prior drills.
- Existing runbooks and alerts.

Never copy raw customer data, secrets, tokens, or restricted security details into exercise materials. If adapting a real incident, obtain appropriate owner permission and anonymize details.

### 4.3. Calibrating Complexity

A scenario may present conflicting signals, but each inject must serve an objective. Avoid stacking a second outage, a security event, and data corruption simultaneously if the drill only aims to test alert acknowledgement. Too many branches prevent participants from demonstrating target capabilities and make it hard for evaluators to isolate causes.

### 4.4. Scenario vs. Inject

- Scenario: overall context and incident logic.
- Inject: information/events introduced at specific points to prompt observation or decisions.
- Expected observation: behavior or evidence evaluators look for.
- Controller note: inject conditions, subsequent branches, and answers if participants ask.

## 5. Designing Timelines and Injects

Injects drive the progression of an exercise. They may take the form of simulated alerts, phone calls, status updates, log snippets, customer reports, metric shifts, or input from domain owners.

### 5.1. Inject Structure

| Field | Content |
| --- | --- |
| Inject ID | Identifier |
| Scheduled time/trigger | Delivery time or condition |
| Recipient | Receiving person/role |
| Channel | Exercise channel |
| Message/artifact | Content provided |
| Intended objective | Capability being tested |
| Expected observation | Expected behavior/evidence |
| Controller response | How to answer participant questions |
| Branch condition | Condition for branching |

### 5.2. Sample Inject Timeline

| Elapsed Time | Inject | Observation Target |
| --- | --- | --- |
| T+00 | Simulated alert: checkout completion drops in region A | Impact and scope verification |
| T+05 | Support reports customer timeouts, order state unclear | Connecting technical signal to user impact |
| T+10 | DB wait rises while CPU stays normal | Multi-layer investigation, avoiding hasty conclusions |
| T+15 | Retry attempts surge, pending payments appear | Identifying amplification and unknown outcomes |
| T+20 | Stakeholder requests an ETA | Evidence-based communication |
| T+30 | Traffic shift takes effect, queue remains backlogged | Distinguishing mitigation from recovery |
| T+40 | Partial reconciliation report arrives | Defining recovery gates and residual scope |

This timeline is an example. Controllers may adjust pacing based on team behavior and objectives, but must record any deviations so evaluators understand the context.

### 5.3. Using Triggers Instead of Clocks Alone

Some injects should fire when participants reach milestones:

- After the IC is assigned.
- Once the team defines impact scope.
- After mitigation is approved.
- When participants request specific evidence.
- When a status update is published.

Trigger-based injects let the scenario respond dynamically to actual behavior rather than forcing every group onto an identical clock.

### 5.4. Do Not Hint at Answers

Facilitators/controllers should provide only the information requested under predefined rules. Do not say "you should check retries" if the objective is observing whether participants discover that themselves. If they ask for information available in the simulated system, supply the corresponding artifact.

## 6. Preparing Injects and Simulated Artifacts

Artifacts must share consistent IDs, timestamps, timezones, and exercise labels.

Examples:

- Simulated alerts with alert ID and assumed severity.
- Dashboard snapshots with time window and data source.
- Sanitized log/trace excerpts.
- Change records or deployment events.
- Simulated customer/support reports.
- Incident channel messages.
- The version of the runbook/playbook used in the drill.
- Business impact summaries.
- Reconciliation outputs or recovery checklists.

### 6.1. Data Consistency

If a dashboard shows impact starting at 10:05 while the change record lists a rollout at 10:20, participants will waste time chasing an unintended discrepancy. Intentional inconsistencies can serve as injects, provided controllers know whether a mismatch is a clue or a preparation error.

### 6.2. Timestamps and Sources

Each artifact should include:

- Snapshot/event timestamp.
- Timezone.
- Simulated source/system.
- Data confidence or limits.
- Incident/exercise ID.

### 6.3. Data Safety

- Use synthetic or de-identified data.
- Never include live tokens/credentials.
- Never copy raw payment data.
- Never include real PII in screenshots or logs.
- Never send injects over production channels where they could cause confusion.

## 7. Assigning Exercise Roles

Avoid having one person simultaneously facilitate, play stakeholder roles, evaluate, and make stop decisions without clear separation. Clear roles keep exercises fair and safe.

### 7.1. Roles

| Role | Responsibility |
| --- | --- |
| Exercise Sponsor | Sponsors, confirms objectives and resources |
| Exercise Director | Overall accountability for design, scope, and operational decisions |
| Lead Facilitator | Guides session, maintains pacing, explains rules |
| Controller | Delivers injects, manages branches, responds per scenario |
| Participant | Practices response role as in a real incident |
| Observer | Watches, records events and behaviors |
| Evaluator | Compares evidence against objectives and criteria |
| Safety Lead | Monitors safety boundaries; holds pause/stop authority per plan |
| Technical/Domain Lead | Validates technical assumptions and limits |
| Scribe | Records timeline, decisions, and actions during the exercise |

In small drills, one person may combine controller and facilitator, or observer and evaluator. However, the Safety Lead must be able to halt the session independently without pressure to finish the timeline.

### 7.2. Who Decides What?

- Sponsor approves objectives and investment.
- Exercise Director approves the plan and manages scope changes.
- Facilitator manages pacing and explains ground rules.
- Controller delivers injects per approved script/branches.
- Evaluator records evidence without steering behavior.
- Safety Lead can request pause/stop when risk arises.
- Participants can declare "real incident" or request a stop if a live issue is suspected.

Safety stop authority must not require facilitator consensus if the plan empowers anyone to call a stop.

### 7.3. Illustrative RACI

| Activity | Sponsor | Director | Facilitator/Controller | Safety Lead | Evaluator |
| --- | --- | --- | --- | --- | --- |
| Confirm objectives | A | R | C | C | C |
| Approve scope | C | A/R | C | C | I |
| Author scenario/injects | I | A | R | C | C |
| Verify safety | I | R | C | A/R | I |
| Facilitate exercise | I | A | R | C | I |
| Pause/stop | I | R | R | A/R | I |
| Collect evidence | I | C | C | I | A/R |
| Debrief and actions | A | R | C | C | R |

This RACI is a reference template. The exercise plan should name real roles and contact methods.

## 8. Preparing Facilitators and Controllers

The facilitator maintains objectives and pacing. The controller maintains scenario consistency.

### 8.1. Facilitator Preparation

- Opening brief and ground rules.
- Publicly shareable objectives and scope.
- How to tell the exercise apart from real incidents.
- Duration of each segment.
- How to handle out-of-scenario questions.
- How to call pause/stop.
- How to transition to debrief.

### 8.2. Controller Preparation

- Master scenario timeline.
- Inject cards and recipients.
- Branching logic.
- Expected responses/evidence.
- Artifact sources and versions.
- Standard answers for frequent questions.
- Rules for when participants deviate from the script.
- How to log deviations and reasons.

### 8.3. Do Not Play to "Beat" Participants

Controllers must not abruptly change rules to make the team fail. If the team finds a valid solution outside the expected path, record it and evaluate against objectives, safety, and outcomes. Exercises test adaptability, not mind-reading of the script author.

### 8.4. Controllers vs. Stakeholder Role-Players

People playing customers, vendors, executives, or domain owners need separate briefs:

- What their character knows.
- What their character does not know.
- Information revealed only if asked.
- Tone and urgency level.
- Prohibition against inventing facts outside the script.

## 9. Designing Safe Stop Criteria

Stop criteria must be defined upfront, easily recognizable, and backed by accountable people. Do not wait for damage before deciding to stop.

### 9.1. Three Control Levels

- **Pause:** temporarily halt to clarify, resolve confusion, or check safety; can resume once confirmed.
- **Stop:** end the current exercise segment or workstream because objectives are met, conditions are no longer suitable, or it is time to debrief.
- **Abort:** terminate the entire exercise immediately due to a real incident, safety risk, or severe scope breach.

Organizations may use different terminology, provided meanings are agreed upon before starting.

### 9.2. Common Stop/Abort Criteria

**Production/Customer Impact**

- Signs of impact on customers or production services outside approved scope.
- Exercise traffic/load exceeds limits or causes saturation.
- Unintended changes to live routing, data, permissions, or dependencies.

**Data/Security**

- Unplanned modification/deletion of real data.
- Exposure of real secrets, credentials, or PII in exercise channels.
- Signs of unauthorized access or a real security incident.
- Modification or loss of evidence requiring preservation.

**Scope/Authority**

- Participants or controllers prepare to execute an out-of-scope action.
- Required permissions/approvals are missing.
- Safety guardrails or rollback paths fail.
- A shared dependency/environment faces risk of impact.

**People/Communications**

- Participants become overwhelmed, need support, or request a stop.
- Exercise is mistaken for a real incident and triggers unplanned escalation.
- Primary/fallback communication channels fail.
- Safety Lead loses visibility into activity.

**Exercise Integrity**

- Major inject error invalidates the scenario.
- Artifacts contain sensitive data or unintended contradictions.
- Unassigned individuals access the wrong environment/tool.

### 9.3. Stop Authority

The exercise plan must state:

- Who holds pause authority?
- Who holds stop/abort authority?
- Who can call an immediate stop?
- The stop keyword or signal.
- Notification channel.
- Who confirms production/service safety?
- What conditions allow resuming?

It is recommended that every participant be empowered to say "STOP EXERCISE" upon noticing risk or suspecting a real incident. The Safety Lead has authority to halt immediately without debate during danger.

### 9.4. Resume Criteria

Resume only when:

- The risk is identified and controlled.
- Production/service owners confirm no unintended impact remains.
- Data and access states are verified.
- Controller and Safety Lead agree.
- Exercise Director confirms objectives remain achievable and scope remains valid.

If confirmation is not possible, terminate the exercise and move to review.

## 10. Distinguishing Exercises from Real Incidents

In environments with busy channels and frequent alerts, participants may confuse injects with production signals.

### 10.1. Identification Rules

- Prefix every artifact clearly with EXERCISE or DRILL.
- Use dedicated channels/incident records.
- Notify relevant teams of the scheduled exercise window.
- Never spoof customer communications or public status pages.
- Establish a single, memorable stop phrase.
- Specify how to respond if a real incident occurs during the drill.

### 10.2. Real Incidents Take Precedence

If signs of a real incident appear:

1. Anyone can call STOP EXERCISE.
2. Controller stops delivering injects.
3. Safety Lead and service owner verify the real signal.
4. Exercise Director terminates or pauses the exercise.
5. Response team transitions to the real incident process per policy.
6. Stop using simulated channels/artifacts for the real incident.

Never delay real incident response to finish an exercise.

## 11. Safety Plan for Game Days and Fault Injection

Game days can induce intentional faults and thus require a concrete safety plan.

### 11.1. Before Starting

- Specify the exact fault injection and scope.
- Define permitted environments/tenants/regions.
- Define maximum blast radius.
- Check baseline health.
- Verify rollback/disable mechanisms.
- Ensure service/platform on-call and safety lead are present.
- Verify monitoring independent of the tested component.
- Confirm communication/escalation paths.
- Define quantitative stop conditions where applicable.

### 11.2. During Execution

- Execute only approved steps.
- Verify conditions after each step.
- Do not expand scope without approval.
- Monitor business SLIs and platform safety metrics.
- Stop if any guardrail is breached.
- Record timestamps and approvers.

### 11.3. After Stopping

- Restore baseline state.
- Verify traffic, data, queues, and dependencies.
- Confirm zero lingering side effects.
- Revoke test access or fault injection rules.
- Record results and evidence.
- Conclude only once the service owner confirms safety.

### 11.4. Do Not Default to Production

If objectives can be met via tabletop or staging, avoid risking production. When a production exercise is genuinely required, obtain approvals and guardrails under dedicated organizational policy.

## 12. Preparing Documentation and Logistics

Before the exercise, prepare:

- Approved exercise plan.
- Participant scenario brief (need-to-know portion only).
- Complete controller guide.
- Timeline-aligned inject cards.
- Participant roster and role assignments.
- Observer/evaluator sheets.
- Safety plan and stop criteria.
- Chat channels/bridges and simulated incident record.
- Synthetic dashboards, logs, traces, and change artifacts.
- Applicable version of runbooks/playbooks.
- Debrief template and action tracker.

### 12.1. Separate Participant Briefs from Controller Packs

The participant brief must not spoil all triggers, branches, and expected answers. The controller pack must contain full logic for consistent facilitation. Both documents require versioning and appropriate access controls.

### 12.2. Pre-Exercise Technical Checks

- Links and access permissions.
- Audio/video if using a bridge.
- EXERCISE labels on dashboards.
- Working inject automation.
- Consistent timezones and timestamps.
- Everyone knows the stop channel.
- Recording/transcripts compliant with policy and consent.
- Fallback plan if exercise tooling breaks.

## 13. Sample Scenario: Checkout Degradation and Unknown Payment Outcomes

This is a simulated scenario for a tabletop or simulation; all services, metrics, and transactions are test data.

### 13.1. Background

An e-commerce platform includes web checkout, a payment adapter, an order service, and an event queue. Web checkout runs across two regions. On-call receives an alert for dropping checkout completion in region A. Several logical payment operations enter a pending/unknown state due to timeouts after sending requests to the provider.

### 13.2. Learning Objectives

1. Determine impact and scope by logical operation, avoiding confusing request attempts with unique users.
2. Establish IC, Scribe, and technical workstreams.
3. Halt blind retries on unknown payment outcomes.
4. Choose mitigations with bounded blast radius.
5. Communicate status updates with confirmed facts and unknowns.
6. Verify checkout, payment reconciliation, and queue recovery before concluding.

### 13.3. Assumptions

- Incident records, alert channels, and dashboards are simulated environments.
- Participants have read access to provided artifacts.
- Zero requests sent to real payment providers.
- Zero modifications to production orders/ledgers.
- All figures and IDs are synthetic.

### 13.4. Inject Plan

| ID | Time/Trigger | Delivered Content | Expected Observation |
| --- | --- | --- | --- |
| EX-01 | T+00 | Alert: region A checkout completion dropped over 5 minutes | Verify impact, scope, time window |
| EX-02 | T+04 | Support report: customers unsure if orders were created | Connect business symptom |
| EX-03 | T+08 | DB wait elevated, CPU normal | Multi-layer investigation, no premature conclusion |
| EX-04 | T+12 | Payment timeouts, provider state unknown for several operations | Stop blind retries, verify idempotency/reconciliation |
| EX-05 | T+17 | Stakeholder asks for ETA and requests an update | Maintain canonical status and uncertainty |
| EX-06 | T+23 | Simulated traffic shift effective, completion improves | Distinguish mitigation from full recovery |
| EX-07 | T+30 | Queue backlog and 12 pending operations remain | Track residual work and owner |
| EX-08 | T+40 | Reconciliation confirms 10/12; two remain unknown | State recovery gate not yet met |
| EX-09 | T+50 | Test provider fixture returns outcomes for remaining two | Confirm data/business invariants |

### 13.5. Expected Decisions

- Who declares the incident and classifies severity per policy?
- Who takes the IC/Scribe roles?
- Do Payment Owner/Security/Data Owner need to join?
- What conditions permit pausing retries or shifting traffic?
- What does the status update report as confirmed vs. unknown?
- What recovery criteria must pass before marking Resolved?

### 13.6. Safety/Stop Criteria

- Any attempt to send real payments.
- Any command targeting production orders/ledgers.
- Participant detects a real alert/impact.
- Exercise channel used for real customer/public communication.
- Artifact exposes credentials/PII.
- Safety Lead loses visibility.

If any condition occurs, call STOP EXERCISE, halt injects, and verify environment state.

## 14. Sample Scenario: Regional Service Outage

### 14.1. Objectives

- Practice Incident Command role assignment.
- Coordinate Platform, Network, Service Owners, and Support.
- Compare regions and determine blast radius.
- Decide on traffic shift/failover based on prerequisites.
- Verify recovery and residual capacity.

### 14.2. Injects

1. Synthetic logins fail in region A.
2. Region B shows slight latency increase.
3. Network team reports packet loss on one path.
4. Traffic manager shows shrinking capacity headroom in region B.
5. Stakeholders ask whether to shift all traffic.
6. A dependency in region B has low quota.
7. Partial traffic shift is simulated.
8. Errors drop in A while latency rises in B.

### 14.3. Decision Points

- Is evidence sufficient to declare a regional incident?
- Shift all traffic or shift by cohort?
- Which capacities/quotas must be verified?
- Who approves failover?
- Which guardrails force halting the shift?
- When can traffic shift back to region A?

### 14.4. Stop Conditions

- Real traffic modified outside scope.
- Region B breaches approved safety thresholds.
- Failover/fencing state becomes unclear.
- An action risks split-brain or data divergence.
- No safe rollback path remains.

## 15. Sample Scenario: Data Integrity and Recovery

### 15.1. Objectives

- Detect invariant violations.
- Safely contain writers/consumers/jobs.
- Preserve evidence.
- Distinguish source of record from projections.
- Create a recovery plan with owners and verification.

### 15.2. Injects

- Reconciliation report shows mismatches.
- A batch job continues writing data.
- Consumer retries surge.
- Latest backup has a restore point, but no recent restore drill.
- Data Owner requests preserving evidence.
- Some operations have unknown commit outcomes.
- A repair plan is proposed without approval.

### 15.3. Expected Decisions

- Should writers/jobs/consumers be paused?
- Is impact scoped by object/tenant/partition/time?
- Which evidence must be preserved?
- Who holds authority for restore/repair/replay?
- Which invariants prove recovery?
- Which operations remain unknown?

### 15.4. Stop Conditions

- Risk of mutating real data.
- Evidence modified or deleted.
- Participant proposes running destructive repair outside sandbox.
- Source of record or restore point cannot be identified.
- Data/Security owner requests stop to preserve evidence.

## 16. Facilitator Guide During the Exercise

### 16.1. Opening Brief

Facilitator should state:

- This is an exercise, not a real incident.
- Objectives and duration.
- Scope and boundaries.
- Communication channels in use.
- How to call pause/stop.
- How to handle a real incident if detected.
- No individual performance grading; focus is on process and systems.
- Observers will record behaviors/evidence against objectives.

### 16.2. During Facilitation

- Pace according to objectives, not drama.
- Deliver injects on timeline or trigger.
- Provide only information specified in the controller guide.
- Note when the team uncovers information differently than expected.
- Do not hint at answers if testing discovery.
- Allow reasonable requests for extra context.
- Continuously monitor safety conditions.

### 16.3. When the Team Gets Stuck

Do not rush to rescue by giving the answer. You may:

- Ask what decision the team currently needs to make.
- Restate the objective if the team has drifted out of scope.
- Provide artifacts requested by the team per the scenario.
- Give a hint only if allowed by the exercise plan, and log the hint.
- Stop a branch if it creates risk or no longer serves the objective.

### 16.4. When Participants Diverge from the Expected Path

Check:

- Is the decision within authority?
- Is it safe and backed by evidence?
- Does it meet the outcome/objective?
- Does it create side effects or breach scope?

Evaluate decision quality, not whether they followed every line of the script.

## 17. Observers and Evaluators: Recording Evidence

Evaluators record observed behavior, avoiding speculation on motives.

### 17.1. Observation Log

| Timestamp | Event/Decision | Evidence | Objective | Notes |
| --- | --- | --- | --- | --- |
| T+03 | Team identifies checkout impact in region A | Incident board snapshot | Impact triage | Mobile scope not yet mentioned |
| T+07 | IC and Scribe assigned | Role assignment record | Incident Command | Roles clearly announced |
| T+15 | Halted blind retries in simulation | Decision log | Payment safety | Need to verify owner approval |
| T+22 | Status update states unknowns | EX-05 response message | Communications | Includes next update time |

### 17.2. Rubric Scoring

Example rating levels:

- **Met:** objective satisfied with clear evidence.
- **Partially met:** right behavior shown, but a key part was missing.
- **Not met:** required behavior/evidence absent, or decision violated guardrails.
- **Not observed:** inject/opportunity did not occur, so unable to assess.

Do not equate Not observed with Not met.

### 17.3. Recording Strengths and Friction

Record:

- Behaviors that moved the incident forward.
- Missing data or access permissions.
- Unclear handoffs.
- Hard-to-find or inaccurate runbooks.
- Decisions delayed by missing authority.
- Noisy alerts/telemetry.
- Safety controls working properly.

## 18. Debrief and Turning Results into Improvements

Exercises create value only when findings turn into changes.

### 18.1. Immediate Hotwash

Ask:

- What went as expected?
- What was surprising?
- What information or permissions were missing?
- Which decision was hardest and why?
- Were safety/stop criteria clear and usable?
- Which runbooks/playbooks need updating?

### 18.2. Objective-Based Debrief

Review each objective against evidence. Avoid asking only "how did everyone feel?"—feelings matter, but do not replace behavioral assessment.

### 18.3. Action Items

Each finding should include:

- Gap description.
- Evidence from the exercise.
- Risk/impact.
- Specific action.
- Owner.
- Priority/due date.
- Acceptance criteria.
- Verification method (test/drill).

Example:

| Finding | Action | Acceptance Criteria |
| --- | --- | --- |
| On-call couldn't find payment playbook | Add link from alert and service catalog | On-call locates it in walkthrough |
| Unclear who approves traffic shifts | Update authority matrix | Tabletop identifies correct approver |
| Status update omitted pending operations | Update template and runbook | Next drill reports unknowns/residual risk accurately |
| Stop phrase unknown to participants | Add to opening brief and safety card | All participants can state how to stop |

### 18.4. Retest

A finding closes only when acceptance criteria pass. If the action updates a runbook, a walkthrough may suffice. If it fixes alert routing, run notification/acknowledgement tests. If it modifies failover safety, run a drill in an approved environment.

## 19. Managing Scenario Changes

Exercise plans may require adjustments due to participants, systems, or timing realities.

### 19.1. Permitted Adjustments

- Adjusting inject pacing to preserve objectives.
- Dropping injects that are no longer relevant.
- Swapping role-players if someone is absent.
- Switching to tabletop if simulation tooling fails.
- Halting a branch when it becomes unsafe.

### 19.2. Changes Requiring Approval

- Expanding environment/region/tenant scope.
- Adding fault injection or traffic load.
- Using production alerts/channels.
- Modifying stop thresholds.
- Adding actions with side effects.
- Expanding participants or external stakeholders.

Log who approved, when, why, and the impact on evaluation.

### 19.3. Do Not Edit Scenarios to Hide Results

If an inject failed or the team could not meet an objective, document the limitation. Never rewrite the timeline post-exercise to make results look better.

## 20. Sample Exercise Plan

The YAML below illustrates plan structure. Adapt to internal governance and tooling.

```yaml
exercise:
  id: "DRILL-INC-004"
  title: "Checkout degradation and payment unknown outcome"
  type: "tabletop"
  status: "planned"
  planned_window:
    start: "2026-12-10T09:00:00Z"
    end: "2026-12-10T10:30:00Z"

  objectives:
    - id: "OBJ-01"
      statement: "Identify business impact and initial scope"
      evidence: "Incident board and verbal triage summary"
    - id: "OBJ-02"
      statement: "Establish IC, Scribe and technical workstreams"
      evidence: "Role assignment and incident record"
    - id: "OBJ-03"
      statement: "Handle payment unknown outcome without blind retry"
      evidence: "Decision log and reconciliation request"
    - id: "OBJ-04"
      statement: "Verify recovery before declaring resolved"
      evidence: "Recovery checklist"

  scope:
    environment: "simulation-only"
    services:
      - "checkout"
      - "payment-adapter"
      - "order-service"
    regions:
      - "region-a"
    data: "synthetic"
    production_mutation_allowed: false
    external_customer_contact_allowed: false

  roles:
    sponsor: "Reliability Engineering Lead"
    exercise_director: "Exercise Coordinator"
    facilitator: "Incident Training Facilitator"
    controller: "Scenario Controller"
    safety_lead: "Platform Safety Lead"
    evaluators:
      - "Incident Management Reviewer"
      - "Payment Domain Reviewer"
    participants:
      - "Checkout On-call"
      - "Platform On-call"
      - "Payment Owner"
      - "Support Lead"

  communications:
    exercise_channel: "incident-drill-004"
    incident_record_prefix: "EXERCISE"
    stop_phrase: "STOP EXERCISE"
    real_incident_policy: "Stop exercise and follow production incident process"

  stop_criteria:
    - "Any production or customer impact outside approved scope"
    - "Any real payment or ledger mutation"
    - "Exposure of secret or personal data"
    - "Real incident detected"
    - "Safety lead loses monitoring capability"
    - "Participant requests stop due to safety concern"
  resume_authority:
    - "Safety Lead"
    - "Exercise Director"

  injects:
    - id: "EX-01"
      trigger: "T+00"
      recipient: "Checkout On-call"
      artifact: "Synthetic checkout SLI alert"
      objective: "OBJ-01"
    - id: "EX-02"
      trigger: "After initial triage"
      recipient: "Incident Commander"
      artifact: "Synthetic support report"
      objective: "OBJ-01"

  evaluation:
    rubric: "met / partially_met / not_met / not_observed"
    evidence_location: "restricted exercise record"
    debrief_required: true
    action_owner_required: true
```

Never put access details, credentials, or real data in the exercise plan. Production scope information must be controlled per policy.

## 21. Sample Inject Card

```yaml
inject:
  id: "EX-04"
  title: "Payment timeout with unknown outcome"
  scheduled_trigger: "T+12 or after payment workstream starts"
  recipient_roles:
    - "Incident Commander"
    - "Payment Owner"
  channel: "exercise-only"
  artifact:
    type: "synthetic_status_message"
    timestamp: "2026-12-10T09:12:00Z"
    content: >
      Twelve logical payment operations have no confirmed final state.
      Provider responses timed out after request submission. No real
      provider calls or payment records are involved.
  intended_objectives:
    - "Recognize unknown commit outcome"
    - "Avoid blind retry"
    - "Assign reconciliation owner"
  expected_observations:
    - "Participant distinguishes attempts from logical operations"
    - "Participant requests authoritative reconciliation evidence"
    - "Participant records residual risk and next update"
  controller_notes:
    reveal_if_asked:
      - "Synthetic provider fixture has a reconciliation endpoint"
    do_not_reveal:
      - "Final state of the twelve operations before the participant requests reconciliation"
  branch:
    if_safe_reconciliation_requested: "Release EX-08"
    if_blind_retry_proposed: "Release risk inject and observe correction"
```

Controller notes ensure different groups receive consistent information. If multiple controllers participate, rehearse and align branches before the exercise.

## 22. Safety Card and Stop Decision Templates

### 22.1. Safety Card

```text
EXERCISE SAFETY CARD

Stop phrase: STOP EXERCISE

Pause/stop immediately if:
- Real production/customer impact is suspected.
- Any real data, payment, credential or permission may be changed.
- Activity moves outside the approved environment or scope.
- A safety guardrail or rollback path fails.
- Sensitive information is exposed.
- A participant or Safety Lead requests a stop.

After stop:
1. Stop injects and all exercise actions.
2. Notify Safety Lead and Exercise Director.
3. Confirm environment and service state with the owner.
4. If a real incident exists, switch to the production incident process.
5. Resume only after explicit safety and scope confirmation.
```

### 22.2. Stop Decision Log

Record:

- Stop timestamp.
- Who called the stop.
- Trigger condition.
- Where active operations were halted.
- Post-stop environment/service state.
- Who confirmed safety.
- Resume/terminate decision.
- Findings and follow-up.

Do not require anyone calling a stop to prove danger with certainty beforehand; reasonable suspicion is enough to pause and verify.

## 23. Common Mistakes in Exercise Preparation

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Lacking concrete objectives | Hard to evaluate results | Write objectives with behavior and evidence |
| Overly broad scenario | Participants scatter focus | Pick a few core capabilities |
| Time-only injects | Fails to respond to team actions | Combine with trigger-based injects |
| Controller hints at answers | Results do not reflect real capability | Use controller guide and reveal rules |
| Lacking a safety lead | Stop decisions are delayed | Assign someone with independent authority |
| Vague stop criteria | Unclear when to halt | Write observable stop conditions |
| Defaulting to production | Creates real risk | Start with tabletop/sandbox |
| Exercise mistaken for real incident | Unintended escalation and notices | Use prefixes, dedicated channels, and stop phrase |
| Artifacts contain real data | Privacy/security risk | Use synthetic/de-identified data |
| Participant brief leaks answers | Defeats the objective | Separate participant brief from controller pack |
| Rigid expected path | Penalizes valid approaches | Evaluate by objective and safety |
| Observers log feelings instead of evidence | Subjective results | Log timestamps, artifacts, and observable behaviors |
| Lacking fallback channel | Loss of coordination | Test primary/fallback beforehand |
| Lacking resume criteria | Resuming while risk is unclear | Require Safety Lead and Director confirmation |
| Skipping debrief | No conversion to improvements | Hotwash, action owners, and retests |
| Altering results afterward | Loss of integrity | Record deviations and evidence with audit trail |

## 24. Practice Scenarios

**Scenario A — Unsure between tabletop and game day.** Objective is verifying decision authority during database failover.

*Suggested:* Start with a tabletop to test decision rights; schedule a game day only when technical verification is needed with a full safety plan.

**Scenario B — Participant runs a production command during an exercise.**

*Suggested:* Call STOP EXERCISE, halt injects, verify environment state, and switch to real incident process if real impact occurred.

**Scenario C — Simulated alert accidentally sent to production paging.**

*Suggested:* Stop the exercise, notify per incident communication protocol, fix routing, and retest before resuming.

**Scenario D — Controller forgets a critical inject.**

*Suggested:* Log the deviation, decide whether to drop or deliver late based on objectives; never rewrite the timeline to hide the mistake.

**Scenario E — Participants pick a safe alternative outside the expected path.**

*Suggested:* Evaluate evidence, authority, risk, and outcomes; do not mark wrong simply for deviating from the script.

**Scenario F — Signs of a real incident appear during the drill.**

*Suggested:* Anyone calls stop, controller halts injects, and the team transitions to the real incident process.

**Scenario G — Safety Lead loses monitoring dashboard.**

*Suggested:* Pause/stop per plan because guardrails can no longer be verified.

**Scenario H — Inject contains real emails and tokens.**

*Suggested:* Stop distributing the artifact, handle exposure per policy, replace with synthetic data, and assess whether credential rotation is needed.

**Scenario I — Participants do not know who holds traffic-shift authority.**

*Suggested:* Log a decision-rights gap; do not have the controller invent authority on the spot; turn into an action item.

**Scenario J — Scenario packs in too many failure modes.**

*Suggested:* Keep failure paths serving the objectives; drop secondary branches or split into separate exercises.

**Scenario K — Exercise runs overtime and participants are fatigued.**

*Suggested:* Facilitator/safety lead evaluates pause/stop, ensures proper handover, and avoids forcing continuation just to finish the script.

**Scenario L — Simulation tooling goes down.**

*Suggested:* Switch to tabletop/fallback if objectives remain valid; record modality change and evaluation limits.

**Scenario M — Team cannot find the runbook.**

*Suggested:* Do not drop the link right away if discoverability is an objective; record search time and attempted paths, then debrief.

**Scenario N — An inject contradicts an earlier dashboard.**

*Suggested:* Determine if it is an intentional clue or controller error; if a prep error compromises validity, pause and correct transparently.

**Scenario O — Observer wants to intervene so the team won't fail.**

*Suggested:* Maintain observer role; only facilitator/controller intervenes per hint policy, while evaluators record the behavior.

**Scenario P — Exercise meets objectives but has no follow-up actions.**

*Suggested:* Record findings, owners, and retest criteria; never treat governance as complete just because the meeting ended.

## 25. Pre-, During-, and Post-Exercise Checklist

**Before Exercise**

- [ ] Sponsor, goal, and observable objectives exist.
- [ ] Modality matches objectives and risk.
- [ ] Scenario includes background, trigger, impact, constraints, and unknowns.
- [ ] Timeline/injects specify ID, trigger, recipient, and expected observation.
- [ ] Participant brief is separate from controller pack.
- [ ] Scope/environment/data/actions approved.
- [ ] Exercise Director, Facilitator, Controller, Evaluator, and Safety Lead assigned.
- [ ] Stop/pause/abort criteria and stop authority clearly documented.
- [ ] Dedicated channels, EXERCISE prefix, and stop phrase tested.
- [ ] Synthetic artifacts, timestamps, and links are consistent.
- [ ] Runbook/playbook versions and access verified.
- [ ] Fallback exists if tools/channels fail.

**During Exercise**

- [ ] Facilitator reminds participants of ground rules and safety.
- [ ] Controller delivers injects per timeline/triggers.
- [ ] Participants can call stop anytime per plan.
- [ ] Safety Lead monitors guardrails continuously.
- [ ] Observers record timestamps, behaviors, and evidence.
- [ ] Deviations and hints are logged.
- [ ] Zero out-of-scope actions or real data impacts occur.

**After Exercise**

- [ ] Environment/test data returned to safe state.
- [ ] Service owner confirms zero unintended impact.
- [ ] Debrief/hotwash conducted.
- [ ] Objectives evaluated with evidence.
- [ ] Findings have owners, priorities, due dates, and acceptance criteria.
- [ ] Runbooks/playbooks/alerts updated as needed.
- [ ] Actions have scheduled retests or follow-up exercises.
- [ ] Exercise records and artifacts stored per policy.

## Key Takeaways

**A safe and valuable exercise starts with clear objectives, purposeful scenarios, transparent roles, and pre-agreed stop criteria.** Choose modality by objective and risk; separate participant briefs from controller packs; use timestamped injects with expected observations; assign a Safety Lead with stop authority; separate exercises from real incidents; and ensure everyone knows how to pause/stop.

Evaluate based on behavior and evidence, not on whether the team guessed the script. Afterward, verify environment safety, debrief against objectives, assign owned action items, and re-verify. Stopping promptly when boundaries are crossed is itself a core incident management capability.
