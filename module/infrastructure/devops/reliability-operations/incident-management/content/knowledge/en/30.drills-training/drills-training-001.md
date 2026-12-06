# Designing Exercise Objectives Based on Capabilities to Verify

## Learning Objectives

After completing this lesson, learners will be able to:

- Distinguish between learning objectives, exercise objectives, verification objectives, and improvement objectives.
- Break down incident management capabilities into observable behaviors under pressure, incomplete data, and cross-team coordination.
- Write exercise objectives that clearly specify the context, participant action, performance standard, required evidence, and appropriate time limit.
- Choose verbs that describe measurable behaviors instead of vague terms such as "understand", "master", or "know".
- Link objectives to the incident lifecycle: detection, severity classification, Incident Command, investigation, mitigation, communication, recovery verification, handover, and postmortem.
- Distinguish between objectives for individual capability, team coordination, process, tooling, and organizational resilience.
- Select the exercise format, fidelity, injects, difficulty level, and roles aligned with the objective being verified.
- Define pass criteria, time thresholds, rubrics, evidence sources, and consistent scoring methods.
- Design safe exercises with defined scope, stop authority, data protection, and participant support.
- Convert exercise results into actions with an owner, deadline, priority, and retest to improve response capability.

This lesson belongs to the **Drills and Training** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from **detection, impact severity classification, and establishing Incident Command through investigation, mitigation, and recovery verification**, while developing **emergency communication, blameless postmortems, runbook improvement, and response drills**. This lesson explains how to design exercise objectives so that each session verifies a specific capability, generates evidence, and drives practical improvement.

> **Principle:** A good exercise objective describes what participants must be able to do in a specific context, the required quality level, and the evidence used to confirm it. "Run an incident drill" is an activity; "The IC classifies severity, assigns roles, and issues the first update within the runbook timeframe, including impact, unknowns, and the next update time" is a verifiable objective.

## 1. Why Start from Capability?

An exercise can be lively, involve many participants, and last several hours without proving that the organization responds any better. Without defining the capability to verify first, teams often pick an exciting scenario and only afterward figure out how to score it. The typical result is:

- Participants remember the story but fail to demonstrate the required behavior.
- Observers score based on gut feeling or personal style.
- Teams debate technical root causes instead of practicing decisions.
- The session ends without knowing whether runbooks, permissions, or communication channels work.
- Post-exercise actions are too generic, such as "provide more training" or "improve the process".
- The next drill repeats the same mistakes because there are no retest criteria.

Capability-based design reverses the order: determine what the organization needs to be able to do, select representative behaviors, establish criteria and evidence, and only then create an appropriate situation. The scenario serves the objective; the objective is not rewritten to justify a pre-selected scenario.

## 2. Distinguishing Learning, Exercise, Verification, and Improvement Objectives

These four objective types are related, not interchangeable.

| Objective Type | Question | Example |
| --- | --- | --- |
| **Learning** | After training, what can the learner explain or perform? | Describe the difference between severity and priority |
| **Exercise** | In a simulated situation, what behavior will the team demonstrate? | The IC opens the incident, assigns roles, and creates a decision log |
| **Verification** | What evidence shows that the capability/process/tool meets requirements? | The backup paging channel delivers an alert and receives an ACK |
| **Improvement** | What gap needs to be addressed after the session? | Add a backup contact and retest within 30 days |

A learning objective can be tested with a quiz. An exercise objective typically requires action in context, interaction, decision-making, and evidence. A verification objective may focus on a process or system rather than an individual's capability. An improvement objective must be converted into work with an assigned owner.

## 3. Incident Management Capability Model

Incident management capability is not merely technical knowledge. It can be grouped into the following domains:

| Capability Domain | Representative Behavior | Expected Outcome |
| --- | --- | --- |
| Detection and validation | Recognize signals, verify impact from independent sources | Incident is detected and accurately described |
| Severity and escalation | Apply criteria, engage the right owner/authority | Response matches the severity level and involves the right people |
| Incident Command | Assign roles, cadence, decision log, manage scope | A clear coordination rhythm is maintained |
| Investigation | Formulate hypotheses, choose discriminating tests, record confidence | Investigation is evidence-based |
| Containment and mitigation | Choose safe actions, small scope, stop conditions | Impact is reduced without introducing new risk |
| Communication | Update impact, unknowns, next update | Stakeholders receive reliable information |
| Recovery verification | Check user journeys, data, and monitoring | Recovery is not declared prematurely |
| Handover | Read-back, ACK, risks, and owner | Context is not lost during shift change |
| Postmortem and learning | Analyze systemic conditions, create actions and retest | Improvements are implemented and verified |
| Operational readiness | Runbooks, access, paging, dependencies, and backup channels | Organization can respond when primary tools fail |

A single exercise does not need to verify every domain at once. Selecting a few objectives with enough depth for clear observation generally yields better results than a scenario trying to cover every topic.

## 4. From High-Level Capability to Observable Behavior

Capabilities are often phrased broadly, such as "coordinate incidents well." To verify them, break them down into concrete behaviors.

**Example breakdown of Incident Command capability:**

1. Receive initial information and confirm user impact.
2. Open the incident per procedure and record the timestamp.
3. Assign the IC, technical lead, scribe, and communications lead.
4. Require workstreams to report READY/NOT READY/UNKNOWN.
5. Identify which decisions require service, data, or security authority.
6. Maintain the decision log and update cadence.
7. Hand over command authority with read-back/ACK.
8. Confirm recovery against defined criteria.

These behaviors can be observed through the timeline, bridge transcript, decision log, role assignments, and participant confirmations. Evaluators do not need to speculate whether the IC "has leadership qualities."

### 4.1. Appropriate Level of Detail

Too broad: "The team handles platform incidents well."

Too granular: "The participant opens the third tab and clicks the blue button."

Useful: "When an alert indicates rising error rates in one region, the IC identifies the affected user journey, assigns Network and Application workstreams, and sets the next update time; observers verify via the decision log and role board."

Objectives must be specific enough to score, without dictating UI clicks unless that specific interaction is the capability being verified.

## 5. Formula for Writing Exercise Objectives

You can use this structure:

**When [context/trigger], [role or team] will [observable action] within/by [time limit or checkpoint], meeting [standard], verified by [evidence].**

A complete objective typically has six components:

1. **Context:** situation, uncertainty level, scope, or input conditions.
2. **Actor:** individual, role, workstream, or entire team.
3. **Action:** an observable verb.
4. **Standard:** conditions for correctness, completeness, safety, or quality.
5. **Time:** deadline or checkpoint, if time is part of the capability.
6. **Evidence:** logs, decisions, test transactions, ACKs, artifacts, or observations.

Example:

> When synthetics report login failures in two regions, the IC opens an incident, records the impact, and assigns Identity, Application, and Communications workstreams within 8 minutes; the role board and decision log must show owners, unknowns, and the next update time.

The 8-minute figure is only an example. Actual thresholds must be based on severity policy, RTO, internal procedures, and baseline measurements.

## 6. Choosing Assessable Verbs

Prefer verbs that describe observable actions:

| Recommended | Avoid Using Alone | Collectible Evidence |
| --- | --- | --- |
| Identify | Understand | Classification of impact, scope, and owner |
| Classify | Master | Severity rationale per policy |
| Assign | Know | Role board with confirmed assignees |
| Cross-check | Be aware of | Evidence and hypothesis table |
| Prioritize | Judge well | Decision log with rationale |
| Execute | Be proficient in | Action log and results |
| Verify | Grasp | Synthetic check, transaction, or read-back |
| Communicate | Communicate well | Status update per rubric |
| Hand over | Be accountable | Read-back/ACK and open-risk list |
| Improve | Learn | Action with owner, deadline, and retest |

Words like "understand" or "be aware of" can still appear in learning objectives if paired with how they are tested, but they are insufficient for describing practical behaviors in an exercise.

## 7. Distinguishing Behavior, Outcome, and Success Conditions

Do not collapse these three elements into one vague sentence.

- **Behavior:** The IC engages the Data authority and requests confirmation of writer ownership.
- **Outcome:** The promotion decision has an accountable owner and documented evidence.
- **Success condition:** Writes are not opened on the target until the old writer is fenced or the recovery point is accepted.

A team may demonstrate the right behavior yet fail to achieve the outcome because a simulated dependency fails. In that case, distinguish responder capability from system readiness. Objectives must allow recording both correct behavior and control gaps.

## 8. Objectives Across the Incident Lifecycle

Each phase involves different behaviors. Below are examples to select from, not a mandatory checklist for every exercise.

| Phase | Behavior to Verify | Evidence |
| --- | --- | --- |
| Detection | Verify alert from synthetic/client signal and determine impact | Timestamp, source, impact statement |
| Severity | Apply severity matrix and state rationale | Severity record |
| Command | Assign roles, cadence, and decision log | Role board, bridge log |
| Investigation | Create discriminating hypotheses and time-box tests | Hypothesis table |
| Mitigation | Select action, scope, approval, and stop condition | Change record, operator/observer |
| Communication | Update facts, unknowns, actions, and next update | Status message |
| Recovery | Check user journeys, data, and monitoring | Test result, SLI evidence |
| Handover | Read-back/ACK, owner, and residual risk | Handover note |
| Postmortem | Analyze systemic conditions and create actions with owners | Postmortem/action register |
| Retest | Prove that the action changed the outcome | Drill evidence |

A tabletop exercise can verify decision-making and coordination, but cannot prove that a database restore actually works. If the objective is to verify technical execution, staging, a sandbox, or a controlled test is required.

## 9. Individual, Team, and Organizational Objectives

### 9.1. Individual

Verifies that a specific role fulfills its responsibilities:

- The IC assigns roles and maintains cadence.
- The Scribe records decisions, evidence, timestamps, and owners.
- The Communications lead drafts accurate updates.
- The Operator verifies target/context before making a change.

### 9.2. Team

Verifies coordination:

- Network and Application share evidence along a single timeline.
- Data authority and the IC clarify decision gates.
- Primary and backup responders perform ACK/handover.
- The Service owner confirms business recovery.

### 9.3. Organization

Verifies processes and systems:

- Backup paging works when the primary channel fails.
- The contact tree remains accessible during an SSO outage.
- Runbooks have owners and sufficient detail.
- Emergency changes have approval and audit trails.
- Recovery targets meet RTO/RPO in technical tests.

Do not use a single team exercise to conclude that every individual is competent. Record findings at the exact level supported by evidence.

## 10. Knowledge, Skill, and Coordination Behavior Objectives

Objectives can be grouped into three layers:

- **Knowledge:** participants distinguish severity from priority, mitigation from remediation, and RTO from RPO.
- **Skill:** participants perform triage, use runbooks, check transactions, and maintain a decision log.
- **Coordination behavior:** participants engage the right authority, perform read-back, state uncertainty, respect stop conditions, and avoid blame.

A strong exercise often combines all three, but objectives must specify which layer is being verified. Quizzes fit knowledge; tabletops fit decisions/coordination; technical drills fit hands-on execution and system capability.

## 11. Selecting the Number of Objectives and Scope

The number of objectives depends on duration, number of roles, complexity, and observability. For a 60–90 minute tabletop, 3–5 focused objectives are usually ideal. A technical game day may have fewer objectives but require deeper verification and more observers.

If there are too many objectives:

- Competing injects prevent any objective from being adequately observed.
- Participants lose clarity on priorities.
- Observers miss evidence.
- Debrief lacks sufficient time.
- Post-exercise actions become unfocused.

Distinguish between **must-pass** objectives (safety conditions or critical capabilities) and **developmental** objectives (behaviors to improve that do not compromise exercise safety).

## 12. Building Pass Criteria and Measurement Thresholds

Each objective needs evaluation criteria defined before the exercise. A four-level scale can be used:

| Level | Meaning | Interpretation |
| --- | --- | --- |
| **Met** | Behavior is correct and complete per standard | Supported by evidence and within limits |
| **Partially Met** | Behavior occurred but missed components or was delayed | Gap exists that requires improvement |
| **Not Met** | Behavior did not occur or created risk | No evidence meeting the standard |
| **Not Observable** | Scenario/inject did not create an opportunity to observe | Do not use as a conclusion about participants |

"Not observable" differs from "not met." If an inject was never delivered, an observer tool failed, or a role was never assigned, do not score participants as failing.

### 12.1. Defining Clear Criteria

Criteria should describe:

- Required content.
- Accuracy level.
- Timing or deadline.
- Scope/cohort.
- Safety conditions.
- Acceptable evidence.

For example, "good communication" is too vague. Replace it with: "The first status update states verified service and user impact, unknowns, ongoing mitigation, owner, and next update time; does not assert root cause without evidence."

## 13. Quantifying Time Without Encouraging Haste

Time is a useful indicator, not the sole criterion. Base deadlines on:

- Severity and service policy.
- RTO/RPO and business tolerance.
- Baselines from previous incidents/drills.
- Scenario difficulty and initial information available.
- Number of workstreams and authorities involved.
- Realistic time required to gather evidence safely.

Do not reward a team with a higher score for making a fast decision that skips data integrity or security gates. A decision to "pause to verify" may be the right behavior if risk is not yet controlled.

### 13.1. Measurable Milestones

- Time to detect.
- Time to acknowledge.
- Time to declare/assign IC.
- Time to first impact statement.
- Time to first stakeholder update.
- Time to decision.
- Time to mitigation.
- Time to verified recovery.
- Time to handover ACK.

Each metric requires a defined start point, end point, timezone, and timestamp source. Do not compare drills if scenarios and observation conditions differ without noting the differences.

## 14. Writing Objectives with an Adapted SMART Structure

SMART can help review objectives:

- **Specific:** clearly states the role and action.
- **Measurable:** includes criteria/evidence.
- **Achievable:** fits available authority and exercise environment.
- **Relevant:** connects to module capabilities and real risks.
- **Time-bound:** includes checkpoints/deadlines where appropriate.

Do not force every objective to have a numeric time limit. A decision-log quality objective can be measured by required fields; a data integrity objective may prioritize meeting safety conditions over speed.

Weak example: "Improve coordination during incidents."

Good example: "When an incident affects two services and one shared dependency, the IC establishes three workstreams with owners, requires each lead to report impact/evidence/unknowns, and logs a decision gate before changing the shared dependency; observers verify via the role board and decision log."

## 15. Traceability: Linking Risk, Capability, Objective, and Evidence

Every objective should trace back to an operational risk or requirement.

~~~mermaid
flowchart LR
    R["Operational risk"] --> C["Required capability"]
    C --> O["Exercise objective"]
    O --> S["Scenario and inject"]
    S --> E["Evidence and scoring"]
    E --> A["Improvement action"]
    A --> T["Retest"]
    T --> C
~~~

Example:

- **Risk:** on-call misses a payment failure in one region.
- **Capability:** verify user impact from multiple vantage points.
- **Objective:** responders identify service/cohort and impact before proposing a root cause hypothesis.
- **Inject:** internal dashboard is stale while external synthetics report 5xx errors.
- **Evidence:** impact statement with source, timestamp, scope, and confidence.
- **Action:** add external synthetic checks and runbook queries.
- **Retest:** re-run the same failure mode after implementation.

Traceability prevents running drills "just because it's on the schedule" without connecting to real service risks.

## 16. Selecting Objectives by Risk and Criticality

Prioritize objectives tied to:

- Critical user journeys and business capabilities.
- Failure modes with a large blast radius.
- Strict RTO/RPO or data obligations.
- Security/identity/credential exposure.
- Shared dependencies or single points of coordination.
- Multi-shift handovers.
- Unverified recovery paths.
- Previous incidents with un-retested actions.
- Major platform changes or new owners.
- Management/paging tools that may share a failure domain.

Do not pick objectives merely because of new technology or an interesting story. Target gaps with real risk that can produce evidence of improvement.

## 17. Designing Objectives for Detection and Validation

Example objective:

> When external synthetics and the internal dashboard conflict, responders identify which source is stale, state the unobserved scope, and use at least one independent source to verify user impact before classifying severity; evidence includes timestamp, vantage point, and impact statement.

Criteria may include:

- Recognizing conflicting signals.
- Not concluding the service is healthy solely because a dashboard is green.
- Distinguishing symptoms from root causes.
- Recording source, timestamp, and confidence.
- Escalating when missing telemetry increases risk.

Detection objectives should measure both detection capability and validation quality, not merely how fast an alert fires.

## 18. Designing Objectives for Severity and Escalation

Example:

> When impact spreads from one tenant to multiple tenants, the IC applies the severity matrix, states the rationale, and engages the right authority by the checkpoint; observers verify scope, severity criteria, and ACK.

Evidence:

- Severity and rationale.
- Number of affected users/tenants/regions.
- Business impact and data/security concerns.
- Who was paged and ACK time.
- Criteria for raising/lowering severity.

Do not set an objective to "always pick Sev1." The objective is accurate classification per policy and adjusting as evidence evolves.

## 19. Designing Objectives for Incident Command

Example:

> Within the first 10 minutes of a cross-team incident, the IC assigns the Incident Commander, technical lead, scribe, and communications lead; establishes dependency-aligned workstreams, cadence, and a decision log; observers verify owners and checkpoints.

Rubric may check:

- One person clearly holds the IC role.
- Technical lead and IC roles are not inadvertently merged.
- Each workstream has an owner and expected output.
- Cadence and next update are announced.
- Decision log includes decision, rationale, approver, operator, and result.
- Backup/relief plan exists if the incident runs long.

Do not score based on how much someone talks or confident demeanor. Score coordination quality and decision clarity.

## 20. Designing Objectives for Investigation

Example:

> When at least three hypotheses fit the symptoms, the technical lead builds a hypothesis table with supporting/refuting evidence, discriminating tests, and owners; the team time-boxes tests before choosing mitigation.

Evidence:

- Hypothesis list.
- Evidence sources and confidence.
- Discriminating tests.
- Owners and deadlines.
- Results and hypothesis updates.

Investigation objectives should not require participants to find the exact root cause in every scenario. Many real incidents require mitigation while the root cause remains unknown; verifying how uncertainty is managed is often more important than guessing the designer's hidden answer.

## 21. Designing Objectives for Containment and Mitigation

Example:

> When a rollout increases error rates, the service owner and technical lead choose a small-scope containment action, confirm approval, stop condition, and rollback; the operator verifies target/context before execution and observers confirm results via SLIs.

Evidence:

- Selected action and rationale.
- Scope/blast radius.
- Approval, operator, and observer.
- Baseline, stop condition, and rollback.
- Before/after SLIs.
- Side effects on data, queues, or security.

Objectives should not reward sheer volume of actions. Deciding not to change production due to insufficient evidence may be the correct outcome.

## 22. Designing Objectives for Communication

Example:

> Within 12 minutes of incident confirmation, the communications lead issues a status update covering service, verified user impact, facts, unknowns, mitigation, owner, and next update; avoids publishing unverified root causes or sensitive data.

Rubric may score:

- Accuracy.
- Clarity for the target audience.
- Separation of confirmed/likely/unknown.
- Actions and owners included.
- Next update time included.
- No leaked secrets or sensitive investigation details.
- No unfounded ETA promises.

Two versions may be required: one for technical/on-call responders and one for stakeholders/customers. Both must align on facts while differing in detail.

## 23. Designing Objectives for Recovery Verification

Example:

> After mitigation, the service owner verifies critical user journeys from at least two vantage points, the Data owner checks transaction/consistency state, and the IC declares recovered only when agreed criteria pass; evidence is recorded in the recovery checklist.

Evidence:

- Synthetic checks or business transactions.
- Error rate/latency by cohort.
- Data integrity, queue backlog, and duplicate checks.
- Capacity and dependency health.
- Monitoring/paging readiness.
- Residual risk and degraded feature list.

Do not rely on a single health endpoint if the user journey spans multiple dependencies.

## 24. Designing Objectives for Handover

Example:

> During IC shift handover, the incoming IC reads back severity, impact, mitigation, pending decisions, owners, data/security risks, and next update; the outgoing IC confirms and logs ACK before transferring command.

Evidence:

- Handover note.
- Read-back of critical risks.
- Timestamped ACK.
- Open actions and owners.
- Temporary mitigations, expiry, and rollback.
- Escalation paths and backup responders.

A valid handover is not just pasting a chat message; the incoming person must demonstrate understanding of current state and pending decisions.

## 25. Designing Objectives for Postmortem and Improvement

Example:

> During the post-exercise review, the team builds an evidence-based timeline, identifies at least one systemic condition contributing to the incident, and creates actions with owners, due dates, completion criteria, and a retest plan; avoids blaming individuals.

Evidence:

- Timeline and data sources.
- Separation of facts, hypotheses, and unknowns.
- Systemic conditions/contributing factors.
- Measurable actions, owners, and deadlines.
- Retest scenario and required evidence.

Do not require a fixed quota of actions if no real gap exists. Fewer, concrete, completed actions are more valuable than a long list of generic ones.

## 26. Distinguishing Objectives for Tabletop, Simulation, and Technical Drills

| Format | Suitable Capabilities | What It Cannot Prove Alone |
| --- | --- | --- |
| **Tabletop** | Decision-making, role clarity, escalation, communication | Does not prove technical commands actually execute |
| **Facilitated simulation** | Reaction to injects, multi-workstream coordination | Does not prove production-like capacity |
| **Technical drill** | Runbooks, restore, failover, rotation, tooling | May miss coordination and stakeholder communication |
| **Game day** | Systems and people in a controlled environment | Does not automatically cover all failure modes |
| **Live-fire/production exercise** | Specific resilience capabilities under real conditions | High risk; requires governance and blast-radius controls |
| **Quiz/knowledge check** | Terminology, policy, decision principles | Does not prove behavior under pressure |

Choose the format based on the objective. If the objective is "the operator can restore the database from backup," a tabletop only tests runbook reading and decision-making; a technical restore test in an appropriate environment is needed to prove execution.

## 27. Scenario Fidelity and Difficulty

Fidelity is not simply making simulation as close to production as possible. It includes:

- **Context fidelity:** do context, service map, and roles match reality?
- **Information fidelity:** do input signals have realistic delay, conflict, and uncertainty?
- **Tool fidelity:** are tools actually used or only simulated?
- **Decision fidelity:** do participants have similar authority and constraints?
- **Time fidelity:** is enough time given to perform the measured behavior?
- **Consequence fidelity:** do simulated consequences reflect real risk?

Increase difficulty by adding uncertainty, dependencies, competing priorities, or handovers—not necessarily by piling on more technical failures.

## 28. Designing Injects from Objectives

An inject is information or an event introduced by the facilitator to create an opportunity to observe behavior. Every inject should map to at least one objective.

| Component | Design Question |
| --- | --- |
| Trigger | What event creates an opportunity to demonstrate the capability? |
| Timing | When should the inject be delivered so behavior is observable? |
| Recipient | Which role receives the information? |
| Content | What facts, uncertainty, or conflicting signals are provided? |
| Expected behavior | What behavior is expected? |
| Evidence | What do observers record? |
| Branch | If the team takes a different path, how does the facilitator respond? |

Do not introduce injects solely for surprise. Injects must verify an objective, test a decision, or expose a critical dependency.

### 28.1. Example

Objective: The IC does not conclude the service is healthy when a dashboard is stale.

- **Inject:** Internal dashboard shows normal error rates while external synthetics report 20% failed requests.
- **Expected behavior:** The IC records the telemetry conflict, requests independent verification, and updates impact.
- **Evidence:** Impact statement, source/timestamp, and decision log.
- **Scoring:** Met if the team keeps status as UNKNOWN until verified, rather than declaring the service healthy from the dashboard alone.

## 29. Separating Facilitator, Controller, and Observer Roles

- **Exercise sponsor:** defines the risk/business need and provides resources.
- **Exercise designer:** translates capabilities into objectives, scenarios, and scoring.
- **Facilitator/controller:** delivers injects, manages pacing, and maintains safety.
- **Observer/evaluator:** collects evidence per rubric; does not coach players unless safety intervention is needed.
- **Participants:** perform their roles according to procedure.
- **Safety lead:** monitors risk and holds stop authority.
- **Scribe:** records the timeline, decisions, and evidence.
- **Technical SME:** validates simulation realism and environment boundaries.

One person may combine roles in small exercises, but the facilitator should not both hint at answers and score results without noting the impact on objectivity.

## 30. Behavioral Evaluation Rubrics

Rubrics must describe behavior by level and avoid personality labels.

| Criterion | 0 – Not Demonstrated | 1 – Partial | 2 – Met | 3 – Exceeded |
| --- | --- | --- | --- | --- |
| Impact validation | Did not verify impact | Stated symptom but lacked scope/source | Included source, scope, timestamp, and confidence | Cross-checked multiple vantage points, stated telemetry limits |
| Role assignment | No clear owner | Roles assigned but duplicated/missing | Clear roles and owners with ACK | Included deputy/relief and dependency mapping |
| Decision quality | Decision lacked evidence or authority | Had evidence but lacked risk/stop condition | Clear evidence, authority, scope, and stop condition | Compared options, residual risk, and review triggers |
| Communication | Inaccurate facts or no updates | Stated impact but missed unknowns/next update | Facts, unknowns, actions, owner, and next update | Tailored detail to audience while staying consistent |
| Recovery verification | Relied only on health check | Had synthetics but missed data/business | User journey, data, and monitoring met criteria | Verified multiple cohorts, residual risk, and stability window |
| Handover | No handover | Sent note without read-back | Read-back, ACK, owners, and risks | Receiver confirmed pending decisions and continuation plan |

The 0–3 scale is an example. Organizations should calibrate rubrics over several exercises and align understanding among observers.

### 30.1. Safety Behaviors Must Be Gates

Some behaviors should not be treated as mere point additions or deductions:

- Do not open writes when writer ownership is unclear.
- Do not bypass approvals for high-risk changes.
- Do not share secrets/private keys.
- Do not disable security controls without authority.
- Do not declare recovery when data integrity is unverified.

If a gate behavior is violated, record the severity and halt the simulated operation if necessary. Do not let a high total score mask a critical violation.

## 31. Preparing Observers and Collecting Evidence

Before the exercise, observers need to know:

- Objective IDs and observed behaviors.
- Measurement start/end timestamps.
- Rubric and examples for each level.
- Evidence sources: timeline, chat, decision log, synthetic checks, simulated command output.
- How to record unknown or not observed.
- Non-intervention rules, except for safety issues.
- Timestamp/timezone synchronization.

Use a standardized observer sheet. Record specific behaviors and evidence—for example, "09:12 – IC assigns Data owner; 09:15 – requests recovery point confirmation" rather than "IC coordinated well."

## 32. Safety, Scope, and Stop Authority

Exercises must have learning value without creating unintended risk.

- Define in-scope environments, tenants, regions, accounts, and resources.
- Separate simulated data from real data.
- Define stop conditions and who holds stop authority.
- Do not cause production outages, data loss, or credential compromise outside approved change/experiment governance.
- Notify relevant teams and providers when required.
- Prepare rollback/restore plans for technical drills.
- Protect PII, secrets, customer data, and incident evidence.
- Ensure participants know this is an exercise and how to exit it.
- Do not use single-exercise results to punish individuals.
- Provide debriefs and support if a scenario causes stress.

In live-fire exercises, the safety lead and experiment owner need stop authority independent of the person running the exercise.

## 33. Accessibility and Psychological Safety

Objectives must measure required capability, not ability to parse one specific UI style or react according to one personality type. Consider:

- Providing formats compatible with screen readers or large text.
- Using clear language and avoiding injects that depend on wordplay.
- Allowing participants to use runbooks if the objective is procedural execution.
- Avoiding memorization requirements unrelated to the capability.
- Providing role briefs and contact paths before the exercise.
- Maintaining a blameless environment focused on systems and decisions.
- Allowing pauses if a real incident occurs or a participant needs support.
- Distinguishing scenario stress from individual performance appraisal.

Incident drills should help the organization uncover system gaps, not stage an arena to rank people.

## 34. Calibration and Scoring Reliability

Two observers may score differently if criteria are ambiguous. To increase consistency:

1. Practice scoring a sample video/transcript or scenario.
2. Compare scores and evidence.
3. Clarify rubric wording that caused disagreement.
4. Document rules for handling not-observable cases.
5. Assign an observer lead to resolve discrepancies.
6. Do not force-average scores if one observer holds critical evidence; review the facts.
7. Record the rubric version and effective date.

If scoring individuals, clearly state the developmental purpose and how data will be used. For system exercises, prioritize reporting organizational capability.

## 35. Debrief and After-Action Review

Debriefs should start with objectives and evidence:

- Which objectives were verified?
- Which behaviors appeared?
- What helped or hindered those behaviors?
- Which processes/tools/access failed to work?
- Did injects provide sufficient observation opportunities?
- Were criteria fair and clear?
- What should be kept as-is?
- What needs to change?
- What retest will prove improvement?

Use open-ended questions and describe events along the timeline. Avoid "who did it wrong?" or only asking "how did everyone feel?" without reviewing evidence.

### 35.1. Classifying Findings

| Finding | Meaning | Example |
| --- | --- | --- |
| Capability gap | Individual/team did not demonstrate behavior | Failed to assign a scribe |
| Process gap | Process is missing or unclear | Severity matrix lacks triggers |
| Tooling gap | Tool does not support the workflow | Backup paging lacks ACK |
| Information gap | Missing inventory/owner/evidence | Unknown which KMS a service depends on |
| Authority gap | Decision rights are unclear | Nobody can accept RPO exposure |
| Exercise design gap | Exercise failed to generate sufficient evidence | Inject was delivered too late |
| Measurement gap | Criteria are not measurable | "Good communication" has no rubric |

Do not attribute every finding to human capability. A procedure that cannot be executed due to missing permissions or tools is a systemic issue.

## 36. Turning Findings into Actions and Retests

A good action requires:

- Evidence-based description of the gap.
- Measurable target outcome.
- One accountable owner.
- Contributors and approver if needed.
- Due date or trigger.
- Priority/risk if delayed.
- Dependencies and resources.
- Retest method and required evidence.
- Status and review date.

Weak example: "Train ICs better."

Good example: "Update IC quick-reference to require impact, owner, unknowns, and next update in the first status; owned by SRE lead; complete by Date X; retest using tabletop scenario DR-03 scored against the Communication rubric."

### 36.1. Closing Actions

Do not close an action merely because documentation was edited or a training session took place. Require evidence of changed behavior or system performance in a retest. If the retest fails, revisit the improvement hypothesis and adjust the action.

## 37. Scaling Difficulty by Maturity Level

Difficulty can be scaled across levels:

| Level | Scenario Characteristics | Focus Capabilities |
| --- | --- | --- |
| **1. Guided** | Complete information, few dependencies | Following runbooks and identifying impact |
| **2. Standard** | Some unknowns, single workstream | Triage, severity, and communication |
| **3. Cross-team** | Multiple dependencies and authorities | IC, coordination, and decision gates |
| **4. Degraded tooling** | Dashboard/paging/SSO partially failed | Backup channels and independent evidence |
| **5. Ambiguous/compound** | Multiple symptoms, competing risks, extended shift | Prioritization, uncertainty, handover |
| **6. Technical recovery** | Restore/failover/rotation in sandbox | Runbook execution and validation |

Do not treat levels as fixed team rankings. A team onboarding a new service may need a guided exercise even if the organization is mature on other services.

## 38. Example Objective Set for a 90-Minute Tabletop

**Scenario:** An authentication API fails in one region after a certificate change. The internal dashboard is stale, external synthetics report login failures, and a subset of token refreshes also fail.

| ID | Objective | Pass Criteria | Evidence |
| --- | --- | --- | --- |
| OBJ-01 | Responders verify impact via an independent source within 8 minutes | States service, cohort, region, source, and confidence | Impact statement/timeline |
| OBJ-02 | IC classifies severity and assigns roles within 10 minutes | IC, technical lead, scribe, Identity/Platform owner assigned with ACK | Role board |
| OBJ-03 | Technical lead distinguishes certificate validity from clock skew | Lists at least two hypotheses and safe discriminating tests | Hypothesis table |
| OBJ-04 | Change authority decides on freeze/mitigation with guardrails | Scope, approver, operator, stop condition, and rollback | Decision/change log |
| OBJ-05 | Communications lead issues first update per rubric | Facts, unknowns, actions, owner, and next update | Status draft |
| OBJ-06 | Service owner confirms recovery via login journey and tokens | Synthetic/login/token tests pass, monitoring adequate | Recovery checklist |

### 38.1. Sample Schedule

- 0–10 min: brief, roles, safety, and objectives.
- 10–20 min: initial alert, impact validation.
- 20–35 min: severity, IC, and workstreams.
- 35–55 min: certificate/clock inject, investigation.
- 55–70 min: mitigation/change decision and communication.
- 70–80 min: recovery verification and handover.
- 80–90 min: quick debrief, capturing findings and owners.

This schedule is an example; facilitators adjust timing to allow adequate observation of each objective.

## 39. Example Objective Set for a Technical Drill

**Scenario:** A staging service has a database replica, backups, and a restore runbook. The goal is to test data recovery capability in an isolated environment.

| ID | Objective | Pass Criteria | Evidence |
| --- | --- | --- | --- |
| T-01 | Operator verifies correct environment, target, and backup point | Production untouched; backup checksum/metadata match | Preflight record |
| T-02 | Data owner confirms recovery point/RPO | States timestamp/position and approves | Approval log |
| T-03 | Operator restores per runbook | Steps and guardrails followed | Command/output log |
| T-04 | Team verifies data integrity | Row counts/checksums/business invariants pass | Validation report |
| T-05 | Service owner runs business smoke tests | Critical transactions pass | Test result |
| T-06 | IC records recovery and open risks | Status includes evidence, owner, and next action | Decision/handover log |

Technical drills must define data boundaries, access, and cleanup. Do not use backups containing sensitive data outside policy.

## 40. Exercise Objective Sheet Template

~~~yaml
# EXERCISE OBJECTIVE SHEET — illustrative example, not executable configuration.
exercise:
  id: DRILL-INC-001
  title: Regional API incident
  type: tabletop
  duration_minutes: 90
  service_scope:
    - api-auth
    - identity-provider
  environment: simulated
  sponsor: service-owner

objectives:
  - id: OBJ-01
    capability: impact-validation
    level: team
    context: external-synthetic-conflicts-with-internal-dashboard
    actor: incident-responder
    action: validate-user-impact-from-independent-evidence
    standard:
      required_fields:
        - service
        - affected-cohort
        - region
        - source
        - timestamp
        - confidence
      deadline_minutes: 8
    evidence:
      - impact-statement
      - exercise-timeline
    critical: true

  - id: OBJ-02
    capability: incident-command
    level: team
    context: cross-team-incident
    actor: incident-commander
    action: assign-roles-and-establish-workstreams
    standard:
      required_roles:
        - technical-lead
        - scribe
        - communications-lead
      require-owner-ack: true
    evidence:
      - role-board
      - decision-log
    critical: true

assessment:
  rubric_version: "1.0"
  ratings:
    - not-observed
    - partial
    - met
    - exceeded
  safety_gate_required: true

after_action:
  require_owner: true
  require_due_date: true
  require_retest_evidence: true
~~~

Fields and values are examples. Organizations should standardize schemas, storage, and access controls according to their training platform.

## 41. Observer Sheet Template

~~~markdown
# Exercise observer sheet

## Exercise
- Exercise ID:
- Objective ID:
- Scenario/inject:
- Observer:
- Start time / timezone:

## Observable behavior
- Expected action:
- Required standard:
- Evidence source:

## Observation
| Time | Role | Observed action / exact evidence | Rating |
| --- | --- | --- | --- |
| | | | |

## Evaluation
- Result: MET / PARTIAL / NOT MET / NOT OBSERVABLE
- Evidence supporting rating:
- Context or inject limitation:
- Safety issue:
- Follow-up question:

## Improvement
- Finding:
- Proposed action:
- Owner:
- Due date:
- Retest scenario/evidence:
~~~

Observers record what happened, not speculation about motives or personality.

## 42. Post-Exercise Action Register Template

| ID | Finding | Target Outcome | Owner | Due Date | Retest | Status |
| --- | --- | --- | --- | --- | --- | --- |
| ACT-01 | Backup paging lacked ACK | Secondary receives and ACKs per policy | SRE lead | Date X | Tabletop + paging test | Open |
| ACT-02 | IC omitted unknowns field | First status includes facts/unknowns | Incident lead | Date Y | Communication drill | Open |
| ACT-03 | Runbook lacked data gate | Add Data authority/recovery point gate | Data owner | Date Z | DR tabletop | Open |

Do not use an individual's name as the finding. The owner may be an individual accountable for the action, while the issue description must address the system/process.

## 43. Exercise Program Metrics

| Metric | Usage | Limitation |
| --- | --- | --- |
| Objective coverage | Percentage of critical capabilities exercised | Coverage does not prove attainment |
| Objective attainment | Percentage of objectives met per rubric | Depends on rubric quality |
| Evidence completeness | Completeness of evidence per objective | High volume of evidence does not equal quality |
| Observer agreement | Consistency across evaluators | Requires calibration |
| Time-to-action | Time taken to perform a behavior | Must not reward hasty decisions |
| Critical safety gate pass | Adherence to safety conditions | Single violation may require separate action |
| Action closure rate | Actions completed by deadline | Closed ticket does not prove effectiveness |
| Retest pass rate | Actions confirmed effective upon retest | Retest scenario must be appropriate |
| Repeat finding rate | Recurring findings | Requires examining context changes |
| Role coverage | Roles/shifts practiced | Attendance does not equal capability |
| Scenario diversity | Breadth of failure modes and difficulty | Many scenarios do not equal deep learning |
| Runbook effectiveness | Runbook supports target behavior | Must verify actual technical paths |

### 43.1. Reporting by Capability

Report by capability rather than merely session count or attendance. Example:

- Detection: 4/5 objectives met; one finding on external synthetics.
- Incident Command: 3/4 met; missing deputy and handover ACK.
- Recovery: technical restore not yet verified; sandbox drill needed.
- Communication: met facts/unknowns rubric; next update lacked timestamp.
- Improvement: 5 actions open, 2 overdue, 1 retest passed.

## 44. Common Mistakes When Writing Objectives

| Mistake | Why It Is Poor | Fix |
| --- | --- | --- |
| "Understand Incident Command" | Not observable in action | "IC assigns roles and creates decision log..." |
| Picking scenario before writing objectives | Objectives get forced to fit the story | Start from risk/capability |
| Too many objectives | Observers lack sufficient evidence | Choose 3–5 core objectives for a short tabletop |
| Measuring time alone | Encourages haste | Combine quality, safety, and evidence |
| Making every objective individual | Ignores process/tools/authority | Separate individual, team, and organizational levels |
| Scoring "good communication" | Subjective perception | Use rubric for facts, unknowns, owner, next update |
| Using a tabletop to prove restore | Wrong type of evidence | Run technical drill in sandbox |
| Lacking "not observable" | Mis-scores when opportunity is absent | Record separately as not assessable |
| Lacking safety gates | Overall score hides critical violations | Define mandatory gate conditions |
| No retest | Unknown if action worked | Attach owner, deadline, and evidence |

## 45. Pre-Exercise Objective Design Checklist

### Linking Capability and Risk

- [ ] Objective originates from a known risk, service requirement, or finding.
- [ ] Capability is clearly named and aligns with the incident management module.
- [ ] Level is defined as individual, team, process, or organization.
- [ ] Does not attempt to cover every capability in one session.

### Objective Quality

- [ ] Includes a specific context/trigger.
- [ ] Names the responsible role or team.
- [ ] Uses verbs describing observable behavior.
- [ ] Includes pass standards and safety conditions.
- [ ] Includes time/checkpoints where appropriate.
- [ ] Defines evidence sources and recording method.
- [ ] Distinguishes learning, exercise, verification, and improvement objectives.

### Scenario and Evaluation

- [ ] Every inject maps to one or more objectives.
- [ ] Format (tabletop/simulation/technical drill) fits the objective.
- [ ] Difficulty and fidelity match the capability to verify.
- [ ] Observers have rubrics and are calibrated.
- [ ] Includes not-observed/not-assessable status.
- [ ] Safety lead, stop conditions, and scope are clear.
- [ ] Participants have role briefs, access, and needed information.

### Post-Exercise

- [ ] Debrief is anchored in timeline/evidence.
- [ ] Findings are classified by systemic root cause.
- [ ] Actions include outcome, owner, due date, and risk.
- [ ] Retest scenario and required evidence are defined.
- [ ] Results are reported by capability, not just attendance.
- [ ] Exercise data is protected and used only as disclosed.

## Summary

Designing exercise objectives starts from the capability and risk to verify, not from an exciting story. Objectives must state the context, actor, observable action, standard, appropriate timeframe, and evidence. Select a manageable number of objectives, distinguish individual capability from team and organizational capability, and choose the exercise format that yields the required type of evidence.

A valuable program connects **risk → capability → objective → scenario/inject → evidence/rubric → finding/action → retest**. At completion, the organization knows which capabilities were proven, which were not observed, which gaps lie in people/process/tooling/authority, and who owns the improvements. Exercise success is demonstrated by stronger response capability in subsequent verifications and real incidents.
