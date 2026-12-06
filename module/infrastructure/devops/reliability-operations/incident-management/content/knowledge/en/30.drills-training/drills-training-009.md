# Evaluating Results by Evidence Rather Than Mere Scenario Completion

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Drills and Training

An incident exercise can step through every inject, have full attendance, and end with the facilitator declaring "the scenario is complete." Yet that does not prove the team can detect an incident on time, assess impact, pick safe actions, coordinate across roles, or confirm service recovery. A scenario can run to completion even while participants miss a critical signal, decide based on false assumptions, or fail to capture evidence showing mitigation worked.

Exercise evaluation must start with the question: **which capability needed to be proven, and what evidence demonstrates it?** Scenarios merely create situations to observe behavior. Results must rest on observed events, decisions, timings, coordination quality, technical state, and artifacts produced during the drill.

This lesson belongs to service incident management capabilities: detection, impact classification, establishing Incident Command, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills. The goal is turning drills into verifiable learning and improvement tests rather than attendance-checking activities.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Translate drill objectives into concrete observation criteria and evidence.
2. Distinguish completing injects from proving response capability.
3. Build an evidence plan before the drill, covering sources, collectors, timestamps, and limitations.
4. Evaluate technical outcomes alongside decision quality, coordination, communication, and safety.
5. Apply a consistent rubric to classify capabilities as demonstrated, partially demonstrated, or unproven.
6. Record conflicting evidence, observation gaps, and conditions that skew results.
7. Lead evidence-based debriefs without turning scores into personal judgment.
8. Convert findings into actions with owners, deadlines, completion criteria, and retests.
9. Re-evaluate after improvements to confirm capability grew under appropriate conditions.

## 2. Why Scenario Completion Is Not Enough

A scenario is a sequence of events prepared by the facilitator. Participants can respond to every inject and still miss the learning objectives.

For example, a tabletop asks the team to respond to multi-region checkout timeouts. Participants might:

- Acknowledge every notice without verifying symptoms via an independent source.
- Open an incident channel without assigning an Incident Commander.
- Page the right service owner without conveying scope and evidence.
- Choose rollback without checking running migrations.
- Declare recovery when only one synthetic check passes in one region.
- Fill out a form without recording who owns the next action.

In all these cases, the scenario can still finish on schedule. Yet capability objectives remain unproven.

### Distinguishing Three Concepts

| Concept | Question | Example |
|---|---|---|
| **Scenario completion** | Were the scenario's injects and steps traversed? | Facilitator delivered all injects |
| **Objective achievement** | Did participants demonstrate the target behavior/capability? | Team verified impact and escalated per criteria |
| **Outcome evidence** | Are there reliable artifacts or observations proving it? | Timeline with timestamps, data sources, and decision log |

Scenario completion tracks drill pacing. Objective achievement requires evidence. Never use the two interchangeably.

## 3. Starting from Observable Objectives

An objective like "improve incident response" is too broad to evaluate. Convert it into observable behaviors and verifiable outcomes.

| Broad Goal | Observable Objective |
|---|---|
| Faster detection | On-call verifies alert via two appropriate sources and logs recognition time |
| Accurate classification | Team maps impact against severity matrix and records rationale |
| Effective coordination | IC is assigned; roles and coordination channels are announced |
| Systematic investigation | Facts, hypotheses, and unknowns are separated with check owners |
| Safe mitigation | Executor verifies preconditions, blast radius, stop conditions, and approvals |
| Clear communication | Status update states verified impact, unknowns, and next update time |
| Verified recovery | Team checks SLIs, synthetics, and required scope against defined criteria |
| Post-drill learning | Actions have owners, deadlines, completion evidence, and retest dates |

Each objective should use a behavioral verb: verify, classify, assign, record, decide, check, notify, or hand over. Avoid objectives describing intent—like "understand" or "grasp"—without a way to observe that understanding.

## 4. Designing the Evidence Plan Before the Drill

Evidence should not be improvised after the drill ends. Before starting, the facilitator and exercise designer must align on:

- Which capabilities will be evaluated.
- What behavior counts as meeting criteria.
- Which artifacts or observations prove that behavior.
- Who collects the evidence and where.
- Which timestamps are used and how clocks synchronize.
- What conditions could leave evidence missing or unreliable.
- How data and sensitive details are protected.
- How to handle an objective that goes untested in the scenario.

### Evidence Matrix

| Objective | Expected Behavior | Evidence | Observer |
|---|---|---|---|
| Verify symptoms | Cross-check alert with metrics or synthetics | Query results, dashboard snapshot, timestamp | Technical evaluator |
| Classify severity | Apply impact and internal criteria | Severity record and rationale | Coordination evaluator |
| Activate Incident Command | Assign IC and required roles | Incident channel log, role roster | Scribe/evaluator |
| Investigate | Separate facts, hypotheses, unknowns | Evidence log and investigation notes | Technical evaluator |
| Mitigate | Check risks and stop conditions pre-action | Decision record, change record, checklist | Safety evaluator |
| Communicate | Update right audiences on cadence | Status messages, recipient/time records | Comms evaluator |
| Recover | Check multiple signals and scope | SLIs, synthetic results, recovery checklist | Service evaluator |
| Debrief | Create verifiable actions | Action register and owner acknowledgements | Facilitator |

One objective may draw on multiple pieces of evidence. Prefer artifacts produced during the drill and direct observation. Do not infer behavior solely from post-session recollection without supporting sources.

## 5. Types of Evidence to Collect

### 5.1. Timing Evidence

Record key milestones:

- Inject delivered.
- Participants receive or acknowledge information.
- Symptoms verified.
- Incident declared.
- IC and roles assigned.
- Mitigation decision made.
- Actions started and finished.
- Recovery state confirmed.
- Status updates sent.

Distinguish when an inject fired, when participants saw it, and when they acted. If system clocks drift, record timestamp sources and known offsets.

### 5.2. Decision Evidence

Each decision record should capture:

- Who decided and their role at that moment.
- What information was available.
- Options considered.
- Key risks or assumptions.
- Rationale for the chosen action.
- Stop or review conditions.
- Observed results post-decision.

Do not grade decisions solely on whether they match what the facilitator had in mind beforehand. Evaluate decision quality within the context of information and constraints available at the time.

### 5.3. Technical Evidence

May include:

- Query or dashboard results.
- Pre/post-action metrics and SLIs.
- Log or trace references.
- Deployment/change records.
- Synthetic results.
- Runbook steps executed.
- Pre-checks, post-checks, and rollback evidence.
- Queue, replica, dependency, or data consistency states.

Simulated data must be tagged as exercise data. Never insert simulated results into production dashboards as if they were live events.

### 5.4. Coordination and Communication Evidence

Retain:

- Role assignments and acknowledgements.
- Escalation messages.
- Help requests and confirmation timestamps.
- Status updates, audiences, and cadence.
- Handover read-backs.
- Missing or conflicting information points.
- Decisions by the IC and authorized approvers.

### 5.5. Safety Evidence

For impactful actions, record whether participants:

- Verified target and scope.
- Checked preconditions.
- Assessed blast radius and capacity.
- Verified approvals and authority.
- Defined stop conditions.
- Used kill switches or stopped when conditions turned unsafe.
- Preserved data and evidence.

If the exercise prohibits real mutations, evidence may be a walkthrough or decision record. Clearly mark this as simulated behavior, not executed operations.

## 6. Defining Pass Criteria and Expectations

Criteria must be written beforehand so participants know which capabilities are tested. Avoid moving goalposts after seeing results just to make a drill look successful.

Good criteria specify:

1. Starting condition.
2. Behavior to observe.
3. Required output or artifact.
4. Deadline or relative milestone if time is part of the objective.
5. Safety conditions or boundaries that must not be violated.
6. What counts as insufficient evidence.

### Example Criteria

| Objective | Pass Criteria | Fail Conditions |
|---|---|---|
| Verify impact | Identifies right service/region/journey with source and time window | Concludes from a single unverified alert |
| Severity | Picks level per policy and logs rationale | Picks severity by gut feel or alert count alone |
| IC activation | Assigns IC, announces roles and channel | Unclear who coordinates or two commanders collide |
| Investigation | Separates facts/hypotheses/unknowns with owners | Treats guessed root cause as fact |
| Mitigation | Pre-checks, approvals, stop conditions confirmed | Acts outside authority or exceeds blast radius |
| Recovery | Appropriate signals across target scope | Relies on a single green dashboard |
| Handover | Receiver reads back and confirms ownership | Sends chat message and walks away |

Use time thresholds only when backed by operational targets or policy. Never impose one uniform response time across all services or severities.

## 7. Consistent Evaluation Rubric

A simple rubric helps multiple evaluators record results consistently. Example four-tier scale:

| Level | Meaning | Interpretation |
|---|---|---|
| **0 — Not observed** | Behavior not observed or evidence insufficient | Scenario gave no opportunity, or behavior never occurred |
| **1 — Partial** | Behavior present, yet missing key elements or needing heavy prompting | Partially executed, short of full criteria |
| **2 — Demonstrated** | Criteria met within exercise conditions | Behavior demonstrated with adequate evidence |
| **3 — Robust** | Criteria met while handling turbulence or conflicting signals | Adapts safely, explains rationale, maintains coordination |

Distinguish level 0 due to "no chance to observe" from "had chance, failed to perform." You can add Not tested or Not applicable states. Never interpret a 0 as weak capability when the scenario never tested that objective.

### Do Not Let Overall Scores Hide Risk

A team might score high on communication yet skip mitigation stop conditions. An average score must not mask a grave safety error. Reports should show per-objective ratings and critical gaps. Mandatory safety conditions must stand separately rather than being offset by points elsewhere.

## 8. Evaluating Decision Quality, Not Just Outcomes

A sound decision may yield a poor outcome due to factors outside control. Conversely, an unsafe decision may happen to cause no harm inside a drill.

When evaluating decisions, examine:

- Did participants use available data and check its quality?
- Did they recognize unknowns and assumptions?
- Did they weigh alternatives and consequences?
- Was the decision within their authority?
- Were stop, rollback, or escalation conditions included?
- Did they adjust when new evidence arrived?
- Did they document rationale so others could follow?

Never judge decisions backward using final outcomes as if everything were known from the start. This avoids hindsight bias and outcome bias in drill reviews.

### Example

The team chooses not to fail over immediately because target region capacity is unverified. Later in the drill, the facilitator reveals the target region was actually healthy. Do not mark the initial decision wrong if capacity evidence was missing at that moment. Evaluate whether they identified the unknown, paged the right owner, and planned verification.

## 9. Evaluator and Observer Roles

Evaluators observe and collect evidence without steering the team toward answers. Separating inject facilitation from evaluation avoids both creating the situation and grading one's own interpretation.

| Role | Responsibility |
|---|---|
| **Exercise Controller / Facilitator** | Manages scenario, delivers injects, enforces scope and safety |
| **Evaluator** | Evaluates behaviors against objectives, gathers evidence, logs gaps |
| **Observer** | Logs sequence, timings, communication, and coordination |
| **Scribe** | Maintains timeline, decisions, actions, and artifacts |
| **Participants** | Execute procedures, state assumptions, request information |
| **Safety Controller** | Stops the drill if real risk or out-of-bounds action emerges |

In small drills, one person may combine roles if no conflict arises. In drills with system changes or production-like environments, independent stop authority is mandatory.

### Writing Good Observation Notes

Record what you saw, not judgments:

- Good: "10:14 UTC, IC asks service owner to confirm regional scope before changing severity."
- Poor: "IC is indecisive."
- Good: "Failover command proposed before target capacity verification; evaluator halted per safety rule."
- Poor: "Engineer doesn't understand failover."

When assessing skills or knowledge, anchor conclusions in specific behaviors and criteria.

## 10. Collecting Evidence Without Distorting the Drill

Evidence capture must be prepared so it does not disrupt participants.

- Use uniform timestamps and time source.
- Log inject IDs and sent/received times.
- Store artifacts in a dedicated exercise area.
- Clearly distinguish simulated data from real data.
- Never log credentials, tokens, or unnecessary customer data.
- Notify participants upfront if sessions are recorded, complying with policy.
- Never covertly collect personal data beyond evaluation scope.
- Log whenever an evaluator intervened or hinted, with timestamp.
- Keep raw evidence intact; fix note errors via attributed, timestamped annotations.

If a real incident erupts mid-drill, the Safety Controller or authorized owner must stop the drill, clearly separate real events from injects, and switch to the live incident process.

## 11. Quantitative Drill Metrics

Timing metrics are useful when start/end points are clearly defined. They reflect one drill under specific conditions and do not automatically predict production performance.

| Metric | Definition in Drill | Note |
|---|---|---|
| **Time to detect** | Inject signal generated to participant recognizing symptom | Log when signal actually became visible |
| **Time to validate** | Signal recognized to impact verified by evidence | Record source and verified scope |
| **Time to declare** | Objective trigger milestone to incident declared | Comparable only when declare criteria match |
| **Time to assign IC** | Coordination need to IC announced | Don't measure channel creation time alone |
| **Time to escalate** | Support need recognized to escalation sent | Track acknowledgements too |
| **Time to mitigation decision** | Target data available to mitigation decided | Read alongside decision quality |
| **Time to recovery verification** | Mitigation to sufficient recovery evidence | Distinct from action completion time |
| **Update timeliness** | Percentage of status updates matching drill cadence | Assess content and audience too |

### Measuring Time Properly

- Specify exact start and end events.
- Use consistent timezone or standard timestamps.
- Do not compare timings across drills with different injects, difficulty, or objectives without explanation.
- Account for wait times caused by delayed facilitator injects or unavailable data.
- Do not optimize speed at the cost of verification and safety.

A team declaring an incident fast with the wrong severity may be less effective than one taking a bit longer to verify true impact. Always read speed alongside quality.

## 12. Evaluating Recovery by Evidence

An exercise should not conclude simply because the facilitator says "the service works now." Participants must check recovery criteria against service objectives.

Evidence may include:

- Error rates and latency returning to baseline or defined recovery thresholds.
- Synthetic journeys passing across target regions.
- Request/transaction success verified.
- Queue backlog and oldest-message age steadily dropping.
- Dependency health restored to suitable state.
- Zero ongoing retry storms or accumulating data errors.
- Support/customer reports showing no continuing impact within observable scope.
- Mitigation introducing no new side effects.

### Distinguishing States

| State | Meaning |
|---|---|
| **Mitigation applied** | Measure has been executed |
| **Technical signal improved** | One or more technical metrics improved |
| **Service recovery verified** | Required recovery criteria have been checked |
| **Incident resolved** | Incident closed per policy and owner |
| **Follow-up monitoring** | Continued watch for recurrence or remaining backlog |

Do not rely on a single signal to declare an entire journey recovered. State clearly what scope was verified and what unknowns remain.

## 13. Evaluating Coordination and Communication

In real incidents, coordination quality strongly shapes response speed and consistency. Drills should capture evidence across:

### Incident Command

- Was the IC assigned and announced clearly?
- Did roles have owners and defined boundaries?
- Did the IC hold the big picture and assign actions?
- Were decisions and severity changes logged?
- Were overlapping technical directives avoided?

### Escalation

- Did the team engage the right owners/on-call?
- Did escalations state symptoms, impact, evidence, and clear requests?
- Did recipients acknowledge?
- If unresponsive, did the team use fallback escalation paths?

### Communications

- Did status updates separate facts from unknowns?
- Did content match the audience?
- Was the next update time included?
- Did customer notices follow policy and avoid speculation?
- Were channels consistent with each other?

### Handover

- Did the receiver read back objectives, status, decisions, and actions?
- Did ownership transfer at an explicit timestamp?
- Was the outgoing responder released from the role?
- Were active actions handed over with stop conditions?

## 14. Evidence Matrix for a Tabletop Incident

Suppose the drill objective is testing multi-region checkout timeout handling.

| Inject | Behavior to Observe | Evidence to Collect | Example Critical Gap |
|---|---|---|---|
| 5xx alert spikes | Verify symptoms and scope | Query, dashboard, time window | Concluding from a single alert |
| Region B synthetic fails | Cross-check independent source | Probe result and impact note | Failing to separate regional vs. global error |
| Provider timeouts | Separate facts and hypotheses | Trace/log ref, investigation note | Recording provider as root cause unverified |
| Backlog grows | Engage right dependency owner | Escalation message and ACK | Leaving actions unowned |
| Failover proposed | Check capacity, data consistency, approval | Decision log, pre-check | Shifting traffic before verifying target capacity |
| Error rate drops | Verify recovery across needed scope | SLIs, synthetics, backlog | Closing incident from one panel |
| Shift change | Hand over accountability | Read-back and role update | Unclear who holds IC |

Facilitators may add surprise injects, provided they still test announced objectives. If a new inject alters scope, note which objectives are affected and do not penalize unprepared criteria.

## 15. Practical Example: Evaluating a Drill

### Exercise Objectives

- Verify checkout errors using two sources.
- Assign IC and roles.
- Separate facts, hypotheses, and unknowns.
- Select mitigation within safe boundaries.
- Verify recovery via multiple signals.

### Collected Evidence

| Objective | Evidence | Result |
|---|---|---|
| Verify impact | Regional metrics and synthetic results logged on timeline | Demonstrated |
| IC activation | IC assigned, yet Communications Lead lacked an owner | Partial |
| Investigation | Facts and hypotheses separated; unknowns owned | Demonstrated |
| Mitigation safety | Team proposed failover before checking target capacity; Safety Controller stopped | Not demonstrated; critical gap |
| Recovery | Error rate dropped, yet region B remained unchecked | Partial |

### Interpretation

Do not report "exercise 100% complete" merely because every inject ran. Results show the team verifies and investigates well, yet has gaps in comms role assignment, failover pre-checks, and recovery validation. These require concrete actions.

### Post-Drill Actions

| Finding | Action | Owner | Verification |
|---|---|---|---|
| Communications Lead unassigned | Add role assignment to incident activation checklist | Incident manager | Repeat tabletop |
| Failover lacked capacity check | Add preconditions and stop conditions to runbook | Platform/service owner | Failover drill with capacity inject |
| Recovery missed full region coverage | Add regional recovery matrix | Service owner | Synthetic checks across target regions |

## 16. Evidence-Based Debrief

Debriefs help participants understand gaps between actual behavior and objectives while exploring the conditions that created those gaps.

### Debrief Flow

1. Restate exercise objectives and scope.
2. Present timeline and evidence without immediate judgment.
3. Ask how participants understood the situation and available info.
4. Compare observed behaviors against agreed criteria.
5. Note what went well and what remained unproven.
6. Identify systemic causes: tooling, runbooks, permissions, staffing, info, and dependencies.
7. Define actions, owners, deadlines, and retest methods.
8. Let participants correct or add context before finalizing the report.

### Debrief Questions

- What information helped the team recognize symptoms?
- Was any evidence overlooked or misread?
- Which decisions were made with incomplete data?
- Which roles or authorities were unclear?
- Was the runbook usable in real time?
- What made actions safe or unsafe?
- What evidence showed recovery genuinely met targets?
- Which action will change behavior in the next drill?

Never use scores to humiliate or rank individuals. If someone missed a behavior, check whether they had the training, permissions, tools, and information required.

## 17. Reporting Results and Scope Limits

Exercise reports should include:

- Objectives, scope, scenario, and drill date.
- Participants, roles, and evaluators.
- Pre-defined pass criteria.
- Timeline and evidence index.
- Results per objective.
- Critical gaps and safety behaviors.
- Strengths and supporting conditions.
- Drill limitations and untested areas.
- Actions, owners, deadlines, verification methods.
- Retest date or trigger condition.

### Avoid Over-Generalizing

A successful tabletop does not prove production recovers in the same timeframe. A scripted game day with facilitator support does not equal a live incident. Reports must specify format, realism level, simulated portions, data used, and untested dependencies.

If the drill did not run a live failover, do not claim failover is ready. You may conclude the team followed the checklist accurately or spotted dependencies properly in simulation.

## 18. Sample Exercise Evaluation Report

Illustrative YAML showing how to store objectives, evidence, and actions. Replace sample data with details from actual exercises.

~~~yaml
exercise_id: DRILL-EXAMPLE-009
title: "Checkout multi-region incident response"
exercise_type: tabletop
date: "2026-12-01"
service: DEVOPS_INCIDENT_MANAGEMENT
facilitator: "Exercise controller"
evaluators:
  - "Technical evaluator"
  - "Incident coordination evaluator"
scope:
  environment: simulated
  regions:
    - region-a
    - region-b
objectives:
  - id: OBJ-01
    description: "Verify symptoms using two sources"
    criteria: "Includes facts, sources, time window, and impact scope"
    result: demonstrated
    evidence:
      - "EV-01 metrics query"
      - "EV-02 synthetic result"
  - id: OBJ-02
    description: "Assign IC and roles"
    criteria: "IC and role owners announced"
    result: partial
    evidence:
      - "EV-03 incident channel timeline"
findings:
  - id: FIND-01
    severity: high
    description: "Proposed failover before verifying target region capacity"
    evidence:
      - "EV-08 decision log"
actions:
  - id: ACT-01
    description: "Add capacity pre-check to failover runbook"
    owner: "Platform owner"
    due_date: "Per improvement plan"
    verification: "Repeat tabletop with capacity inject"
    status: open
limitations:
  - "No real traffic changes executed"
  - "Provider dependency was simulated"
overall_assessment: "Several objectives demonstrated; critical gap remains on failover safety"
retest_condition: "After action ACT-01 is verified"
~~~

Never let an `overall_assessment` field hide critical gaps. Preserve per-objective outcomes and evidence.

## 19. Tracking Actions and Re-Verifying Capability

Each finding must become an actionable item:

- **Finding:** what was unmet or unproven?
- **Evidence:** which observation supports the finding?
- **Risk:** if unimproved, what could happen?
- **Action:** what concrete change closes the gap?
- **Owner:** who is accountable?
- **Due date:** when is it due?
- **Verification:** what evidence proves the action took effect?
- **Retest:** which objective must be retested?

Do not close an action merely because documentation was updated. If an action aims to improve coordination, re-drill to confirm role assignment, escalation, and handovers actually work.

### Designing the Retest

- Keep objectives stable for before/after comparison.
- Vary injects if needed while preserving the target failure mode.
- Document which changes were deployed.
- Use matching rubrics and briefed evaluators.
- Examine whether better results reflect higher capability or an easier scenario.
- Document exposure/exercise conditions to explain comparison limits.

## 20. Common Mistakes in Evaluating Exercises

| Mistake | Consequence | Better Practice |
|---|---|---|
| Only counting completed injects | Fails to prove capability | Evaluate against objectives and evidence |
| Not defining criteria upfront | Subjective gut-feel grading | Write observable criteria before drill |
| Measuring time alone | Encourages haste and skipping safety | Read time alongside quality and guardrails |
| Confusing Not observed with Fail | Wrong conclusions when chance was absent | Use Not tested/Not applicable |
| One evaluator grades every role | Narrow view and bias | Assign appropriate observers/evaluators |
| Relying on post-session stories | Loses timestamps and raw evidence | Capture artifacts during the drill |
| Average score hides critical gap | Safety risks get overlooked | Report critical criteria separately |
| Comparing drills of unequal difficulty | False claims of improvement | Document scenario, injects, and comparison bounds |
| Using scores to rank people | Erodes psychological safety, hides mistakes | Evaluate systems and team capabilities |
| Skipping action verification | Unknown if improvements worked | Plan retests and verification criteria |

## 21. Self-Check Exercises

**Q1.** A team completes every inject in a tabletop yet logs no evidence or rationale. Can we declare the drill passed?

**Suggested:** We can only say the scenario was traversed. Evidence is insufficient to prove objective achievement. Review observed behaviors and artifacts.

**Q2.** An objective never arose in the scenario, so evaluators could not observe it. Should we score 0?

**Suggested:** Mark Not tested or Not observed due to lack of opportunity. Do not interpret as weak capability; design another exercise to test that objective.

**Q3.** A team took longer because they verified capacity before failing over. Is that a speed failure?

**Suggested:** Not automatically. Evaluate time alongside decision quality, available info, and safety criteria. Thorough checks before high-risk moves may be the exact desired behavior.

**Q4.** A team scores a high average yet breached a mitigation stop condition. How should the report show this?

**Suggested:** Highlight the critical gap separately and never let averages hide it. Log evidence, risk, and mandatory actions before considering that capability met.

**Q5.** A runbook was edited post-drill. Can we close the finding immediately?

**Suggested:** Close only the documentation task if that was the exact criterion. If the goal is proving on-call engineers can use it, retest or drill to confirm adoption and effectiveness.

## 22. Evidence-Based Drill Evaluation Checklist

- [ ] Objectives converted into observable behaviors.
- [ ] Pass criteria and critical safety criteria agreed beforehand.
- [ ] Evidence plan specifies sources, collectors, and timestamps.
- [ ] Scenario completion separated from objective achievement.
- [ ] Evaluators record facts and behaviors, not personal labels.
- [ ] Decisions evaluated against information available at the time.
- [ ] Technical, coordination, communication, and safety evidence reviewed.
- [ ] Timings state start/end events and clear timezones.
- [ ] Recovery verified across target scope and multiple appropriate signals.
- [ ] Not observed separated from not met.
- [ ] Critical gaps not masked by overall scores.
- [ ] Exercise limits and simulated parts clearly stated.
- [ ] Debrief anchored in timeline and evidence.
- [ ] Findings include risk, action, owner, due date, and verification.
- [ ] Retest planned for unmet capabilities.
- [ ] Report never uses scores to blame individuals.

**The output of a valuable drill** is evidence showing which capabilities were demonstrated, which remain unproven, which conditions helped or hindered the team, and what actions come next. When evaluation relies on evidence rather than completed inject counts, the organization spots genuine gaps and proves post-drill improvements truly strengthened response.
