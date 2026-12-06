# Updating Documentation and Training Plans from Discovered Gaps

## Learning Objectives

After completing this lesson, learners will be able to:

1. Collect gaps in knowledge, skills, procedures, authority, tools, and documentation from incidents, postmortems, drills, near misses, audits, and operational metrics.
2. Distinguish symptoms, systemic causes, capability gaps, and documentation gaps to select appropriate interventions.
3. Document a learning gap with evidence-based descriptions, affected scope, risk, audience, and expected behavior.
4. Prioritize gaps by risk, frequency, blast radius, detectability, recovery difficulty, and service criticality.
5. Identify target learners, roles, current competency, and target competency rather than sending one course to everyone.
6. Convert gaps into observable, assessable learning objectives for work or drills.
7. Update runbooks, playbooks, policies, checklists, decision aids, onboarding, and reference docs with owners, reviewers, versions, effective dates, and change history.
8. Design training plans matched to gap types: job aids, tabletops, simulations, hands-on labs, coaching, shadowing, refreshers, or assessments.
9. Build realistic scenario exercises with injects, roles, success criteria, stop conditions, and debriefs.
10. Evaluate competency by demonstrated behavior, decision quality, response speed, guardrail compliance, and coordination.
11. Measure post-training effectiveness through adoption, exercise performance, operational outcomes, and failure-mode recurrence.
12. Maintain continuous documentation and training feedback loops without treating doc publication or course completion as proof a gap is closed.
13. Manage deprecated docs, access permissions, sensitive data, and separation between official procedures and study notes.
14. Build action plans with owners, sponsors, due dates, acceptance criteria, verifiers, and residual risks.

This lesson belongs to the **Drills and Training** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from detection, impact severity classification, and establishing Incident Command through investigation, mitigation, and recovery verification, while developing emergency communication, blameless postmortems, runbook improvement, and response drills. This lesson focuses on **updating documentation and training plans from discovered gaps**, turning lessons learned into verifiable operational improvements.

> **Principle:** A gap is closed only when its causes are understood, appropriate interventions are deployed, and evidence confirms improved behavior or operational capability. Adding a wiki page or logging course attendance does not by itself prove systems are safer.

Service names, roles, incidents, metrics, dates, thresholds, and scenarios in this lesson are **hypothetical training examples**. Do not treat them as default policies, SLAs, competency standards, or approval workflows. Organizations must apply active incident policies, document controls, security/privacy requirements, and learning governance.

---

## 1. Why Turn Gaps into Documentation and Training?

Incidents, near misses, and drills often expose a divide between how an organization assumes procedures work and how they actually operate. Gaps may appear when:
- Runbooks lack verification steps or stop conditions.
- On-call engineers do not know when to declare or escalate.
- Incident Commanders are unfamiliar with delegating roles and keeping a shared situation picture.
- Service owners have not defined recovery criteria.
- Support uses stale guidance after mitigation strategies shift.
- Teams do not know how to verify transaction state.
- Bots/automation lack approvals or audit trails.
- Shift handovers drop decision context.
- Docs are accurate yet impossible to find during emergencies.
- Procedures require permissions or tools the executor lacks.

Without turning these findings into concrete improvements, the exact same gap can recur in the next incident.

### 1.1. The Incident Management Learning Loop

A complete learning loop includes:
1. Detecting the gap.
2. Recording evidence and context.
3. Classifying the gap type.
4. Assessing risk and scope.
5. Identifying audience and target competencies.
6. Selecting documentation, process, tooling, or training changes.
7. Reviewing, approving, and publishing.
8. Practicing or applying.
9. Evaluating with evidence.
10. Monitoring recurrence and iterating.

### 1.2. Documentation and Training Are Not Always the Primary Fix

If root causes lie in insufficient capacity, architectural coupling, permission models, or dependency failures, sending staff to another course will not fix the cause. Design, tooling, ownership, or policy changes may need to come first.

The first question is not "Which course should we run?" but "What conditions prevented the desired behavior or outcome from happening?"

### 1.3. Blameless Learning

Do not turn postmortems into lists of people needing retraining. If someone made an operational mistake, check:
- Was the runbook clear and easy to find?
- Did the UI allow a dangerous action?
- Were permissions appropriate?
- Were warnings and previews present?
- Were workload and staffing reasonable?
- Did the person receive guidance and practice in a similar context?
- Was the decision reasonable given information available at the time?

Training can be part of the solution, yet systemic conditions must also be addressed.

## 2. Sources for Discovering Learning Gaps

Do not rely solely on postmortems. Critical gaps surface across many sources.

### 2.1. Incidents and Postmortems

Look for signs such as:
- Late escalation or unclear ownership.
- Inconsistent severity classification.
- Repeated mitigations lacking outcome criteria.
- Recovery declared before verification.
- Communications lacking scope or next update.
- Decision logs missing rationale.
- Handovers dropping context.
- Runbooks mismatched with reality.
- Recurring causal factors.

### 2.2. Drills and Simulations

Exercises uncover:
- Participants unsure of their roles.
- Bridges missing a scribe or Comms Lead.
- Unclear Incident Commander assignment.
- Teams using conflicting dashboards or severity definitions.
- Teams failing to stop an unsafe action.
- Approvers unavailable.
- Runbooks unusable under current permissions.
- Outdated procedure steps.

### 2.3. Near Misses and Weak Signals

Examples:
- An alert ignored due to noise.
- An expiring certificate lacking an owner.
- Someone using break-glass privileges to finish a task.
- Queues nearing limits before any alert fired.
- An undocumented workaround applied.
- A handover nearly skipping transaction reconciliation.

Near misses are not failures by reporters; they are chances to spot weak controls before customer impact occurs.

### 2.4. Metrics and Operational Reviews

Examine:
- Time to detect/declare/acknowledge.
- Time to mitigate/verified recovery.
- Reopened incident rate.
- Recurrence by failure family.
- Runbook usage and feedback.
- Action verification rates.
- Alert acknowledgement/actionability.
- Handover quality.
- Exercise completion and performance.
- Support escalation themes.

Metrics signal where to investigate. Never infer individual competence from a single number.

### 2.5. Audits, Security, and Compliance Reviews

May reveal:
- Unlogged approvals.
- Overly broad credentials/permissions.
- Missing audit trails.
- Documentation containing secrets or sensitive data.
- Ownerless runbooks.
- Policy-violating retention/access settings.
- Unreviewed break-glass procedures.
- Insufficient recovery evidence.

### 2.6. Feedback from Documentation Users

Ask on-call engineers:
- Can you find the doc within minutes?
- Which steps are confusing?
- Are any conditions omitted?
- Are commands and dashboards still valid?
- Do steps require permissions you lack?
- Does the doc state how to stop or roll back?
- Can you tell when the procedure is done?

Docs must be tested under realistic usage conditions, not merely reviewed on paper.

## 3. Classifying Gaps Before Picking Solutions

Classification prevents using training to patch architectural flaws or using docs to substitute for missing permissions.

| Gap Type | Signals | Suitable Interventions |
| --- | --- | --- |
| **Knowledge gap** | Executor lacks familiarity with concepts, policies, or dependencies | Learning modules, reference guides, briefings. |
| **Skill gap** | Knows what to do, lacks proficiency executing it | Hands-on labs, simulations, coaching. |
| **Procedure gap** | Procedure lacks steps, owners, triggers, or stop conditions | Update runbooks/playbooks/policies. |
| **Documentation gap** | Content is wrong, stale, hard to find, or lacks context | Fix docs, navigation, search metadata. |
| **Tooling gap** | Tools hinder doing the right thing or lack safety | Automation, UI guardrails, observability, integrations. |
| **Authority gap** | Unclear who holds decision/approval power | Authority matrix, RACI, escalation policy. |
| **Capacity gap** | Insufficient people, resources, or time to respond | Staffing, capacity planning, on-call coverage. |
| **Architecture/control gap** | Design creates failure modes or fails to bound impact | Engineering remediation, isolation, resilience. |
| **Coordination gap** | Weak handovers, comms, or dependency coordination | Cross-team exercises, communication protocols. |

### 3.1. A Gap May Span Multiple Categories

Suppose a team fails to execute failover:
- Knowledge gap: unfamiliar with failover criteria.
- Procedure gap: runbook lacks preconditions.
- Authority gap: unclear who approves.
- Tooling gap: missing replica lag dashboard.
- Skill gap: never practiced it.

Do not force a single label when multiple conditions contribute.

### 3.2. Distinguishing "Didn't Know" from "Couldn't Do"

If on-call knows what to do yet lacks permissions, tools, or visibility, a course will not solve it. Document constraints explicitly.

### 3.3. Defining Expected Behavior

Describe gaps using observable behaviors:
- "IC failed to assign roles and had no scribe during the first 10 minutes."
- "Support continued sending an old workaround after strategy changed."
- "Service owner closed incident before synthetic tests passed."
- "Operator did not know the traffic-shift stop condition."

Avoid vague statements like "lacks awareness" or "needs better mindset."

## 4. Recording Gaps with Evidence

Each gap needs a clear record so others can understand and prioritize it.

### 4.1. Record Fields

- Gap ID.
- Source: incident, exercise, audit, near miss, metric, feedback.
- Related incident/exercise IDs.
- Observed behavior or condition.
- Expected behavior/standard.
- Evidence/source references.
- Service, component, role, and scope.
- Gap type(s).
- Customer/operational impact.
- Risk and recurrence.
- Confidence/unknowns.
- Immediate containment.
- Candidate remediations.
- Audience.
- Owner and due date.

### 4.2. Writing Strong Gap Statements

Weak example: "The team doesn't understand incident management."

Better example: "During the April 12 tabletop, the coordinator failed to clarify who held the Incident Commander role after severity escalated. Two teams issued competing mitigation directives and no decision log existed during the first 15 minutes. Current runbooks omit authority transfer conditions and handover logging."

Strong statements specify behavior, context, and evidence—without blaming individual incompetence before examining training, process, and authority.

### 4.3. Separating Facts from Interpretation

| Type | Example |
| --- | --- |
| Fact | Zero decision log entries existed during the inspected window. |
| Interpretation | Coordinator may not have understood the scribe role. |
| Hypothesis | Runbooks and drills have not clearly trained authority transfers. |
| Unknown | Whether a separate decision log existed in another tool. |

Keep unknowns visible until evidence arrives. Never promote initial assumptions into formal conclusions.

### 4.4. Protecting Sensitive Information

Do not copy raw logs, customer data, tokens, or security-sensitive details into learning records unnecessarily. Use controlled evidence references and redaction per policy.

## 5. Prioritizing Gaps by Risk

You cannot fix every gap at once. Prioritize by the risk each gap poses if left unaddressed.

### 5.1. Evaluation Dimensions

- Potential severity/impact.
- Frequency/recurrence.
- Blast radius.
- Customer/business criticality.
- Data/security/compliance consequences.
- Detectability.
- Time to contain/recover.
- Existing compensating controls.
- Number of exposed services/roles.
- Confidence in evidence.
- Time sensitivity.
- Remediation effort and side effects.

### 5.2. Reference Priority Matrix

| Priority | Situation | Action Approach |
| --- | --- | --- |
| Critical | Gap risks destructive actions, data loss, security impact, or wide response failure | Immediate containment/escalation; clear owner and sponsor; urgent fix per authority. |
| High | Recurring gap in major incidents or critical services | Milestone-tracked remediation, regular reviews, targeted training/drills. |
| Medium | Gap creates toil, delays, or inconsistency with bounded impact | Add to improvement backlog and track adoption. |
| Low/Monitor | Insufficient evidence or strong compensating controls active | Gather further data, set review triggers. |

This is qualitative guidance, not a severity policy or SLA. Follow your organization's risk framework.

### 5.3. Separate Containment from Training Plans

If a current runbook risks destructive mistakes, issue immediate containment or interim notices—do not wait to build a course. Complete documentation and training afterward.

### 5.4. Prioritize by Applicability Scope

A minor gap on one service becomes high priority if dozens of teams share that runbook or platform. Check exposed headcount/services and shared dependencies.

### 5.5. Do Not Cherry-Pick Only Easy Gaps

Authority, architecture, or staffing gaps are harder to fix yet carry major risk. Log residual risk and escalate if resources are lacking.

## 6. Identifying Audiences and Target Competencies

Training plans must start from roles and behaviors, not a catalog of course titles.

### 6.1. Defining Audiences

May include:
- Incident Commanders.
- Technical Leads.
- Service Owners.
- SRE/on-call engineers.
- Operations/Platform teams.
- Security/Privacy/Data specialists.
- Communications Leads.
- Customer Support/Account Management.
- Partner/Vendor liaisons.
- Scribes.
- Leadership/decision sponsors.
- New joiners and backup on-call staff.

Not everyone needs the entire workflow. Tailor scope to each group's permissions, duties, and incident participation.

### 6.2. Competency Matrix

| Role | Required Competencies | Assessment Evidence |
| --- | --- | --- |
| Incident Commander | Declare/escalate, assign roles, prioritize, decision cadence, SITREPs | Tabletop/major incident simulation. |
| Technical Lead | Build hypotheses, compare mitigations, guardrails, recovery verification | Technical scenario/lab. |
| Service Owner | Impact scope, recovery criteria, change authority, residual risks | Case review and approval exercise. |
| On-call engineer | Interpret signals, execute runbooks, containment, handovers | Hands-on drill. |
| Comms Lead | Audience targeting, verified facts, cadence, corrections | Writing simulation. |
| Support Lead | Customer guidance, macro versioning, escalation | Support role-play. |
| Scribe | Timelines, decision/action logs, timestamps | Exercise artifact review. |
| Security/Data specialist | Security/data impact, evidence handling, approvals | Scenario review. |

### 6.3. Competency Levels

Example tiers:
- Awareness: recognizes concepts and knows where docs live.
- Guided: executes with supervision.
- Independent: executes solo within role scope.
- Lead: coordinates or reviews others.
- Coach/Reviewer: mentors, evaluates, and improves practices.

Define behavioral anchors for each tier. Avoid labeling "Beginner/Advanced" without concrete criteria.

### 6.4. Do Not Assume Uniform Backgrounds

New joiners need orientation and supervised practice. Veteran responders need advanced scenarios, cross-team coordination, or refreshers on changed workflows. Leadership needs decision/approval drills rather than technical CLI labs.

## 7. Converting Gaps into Learning Objectives

Learning objectives must state what learners will be able to do in concrete situations.

### 7.1. Use Observable Verbs

Examples:
- Classify severity based on impact evidence.
- Page the right role and confirm an owner.
- Draft a SITREP with facts, unknowns, and next update.
- Select a mitigation with guardrails.
- Halt an action when stop conditions trigger.
- Verify recovery across user journeys.
- Write decision logs with rationale.
- Hand over incidents with open risks and owners.

Avoid vague phrases like "understand," "master," or "raise awareness" without measurable behaviors.

### 7.2. Objective Template

"In [context], [audience] can [observable action] following [policy/runbook] within [condition/constraint], evaluated by [evidence/criteria]."

Example: "When a major incident escalates in severity, the Incident Commander can assign roles, confirm decision authority, and issue a SITREP containing impact, knowns, unknowns, owners, and next update; facilitators evaluate via checklist and incident timeline."

### 7.3. Distinguishing Objectives from Activities

- Objective: learner executes a complete handover.
- Activity: 10-minute handover drill.
- Assessment: incoming person accurately summarizes impact, decisions, open risks, and next actions.

Attending an activity does not prove the objective was achieved.

## 8. Selecting Interventions: Documentation, Training, or System Changes?

Apply decision logic before opening actions.

### 8.1. When Documentation Updates Are Needed

- Workflow is sound, yet misses steps or conditions.
- Content became stale after architecture/tool changes.
- Owners, escalation, or approvals are unclear.
- Missing examples/templates/checklists.
- Information exists, yet is hard to find.
- Teams maintain conflicting versions.

### 8.2. When Training Is Needed

- Executors do not know policies/roles.
- Skills require practice and feedback.
- Workflows are complex or rarely triggered.
- Learners must coordinate across teams.
- Rollouts require transferring usage habits.
- Drills show behaviors remain inconsistent.

### 8.3. When Tooling/Process/Architecture Changes Are Needed

- UI permits dangerous actions unchecked.
- Permission/approval enforcement is absent.
- Required decision telemetry does not exist.
- Dependencies/architecture generate systemic failures.
- Staffing or on-call coverage is inadequate.
- Workflows demand impossible speed or manual steps.

### 8.4. Combining Multiple Interventions

Example failover gap:
- Update runbook with preconditions and stop criteria.
- Add replica lag dashboard.
- Clarify approval authority.
- Train service owners and ICs.
- Practice failover in a safe environment.
- Verify via game day.

### 8.5. Never Use Training to Compensate for Impossible Procedures

If a runbook forces on-call to inspect 20 dashboards in 2 minutes, the flaw lies in workflow design or automation. Extra training cannot make an unworkable procedure viable.

## 9. Documentation Update Workflow

Operational docs are part of your safety controls. Wrong or unfindable docs slow response or cause mistakes.

### 9.1. Identify Affected Artifacts

- Incident response policy.
- Severity matrix.
- Runbooks/playbooks.
- Escalation/contact lists.
- Recovery checklists.
- Status page/communication templates.
- Decision log/SITREP templates.
- Service dependency maps.
- Dashboard/alert catalogs.
- Support macros/FAQs.
- Onboarding/training materials.
- Automation/bot instructions.

### 9.2. Establish a Single Source of Truth

For every artifact, know:
- Where does the canonical doc live?
- Who owns it?
- Which version is active?
- Which links are embedded in alerts/tools?
- Are obsolete copies archived?
- Do unofficial copies exist in wikis/chats/tickets?

Avoid competing "official" copies.

### 9.3. Write for Real Users Under Pressure

Runbooks need:
- Trigger/when to use.
- Preconditions.
- Required access/role.
- Inputs and expected outputs.
- Ordered steps.
- Verification.
- Stop conditions.
- Rollback/fallback.
- Escalation/contacts.
- Known limitations.
- Owner/version/review date.

During incidents, responders need rapid next steps. Place decision points and warnings right where they apply.

### 9.4. State Stop Conditions Explicitly

Every impactful procedure must state:
- When to abort continuation.
- Which metrics/states to watch.
- Who holds stop authority.
- How to return to a safe state.
- When to escalate.

Never list commands without preconditions and expected outcomes.

### 9.5. Validate Docs with Task Walk-Throughs

Have someone in the target role—not the author—walk through a scenario using only the documentation. Watch:
- Did they locate the right doc?
- Did they understand preconditions?
- Did they select the right target?
- Did they recognize stop conditions?
- Did they verify outcomes?
- Did they need to ask the author for undocumented details?

If execution depends on the author's memory, the doc is not yet self-sufficient.

## 10. Document Control: Ownership, Review, Versioning, and Deprecation

### 10.1. Minimum Metadata

- Document ID/title.
- Owner.
- Technical reviewer.
- Policy/security approver when needed.
- Version.
- Status.
- Effective date.
- Last reviewed.
- Next review date.
- Related services/runbooks.
- Change summary.
- Classification/access.
- Supersedes/superseded by.

### 10.2. Trigger-Based and Cadence Reviews

Review when:
- Incidents/near misses expose gaps.
- Architecture or dependencies change.
- Tools/permissions change.
- Policies or regulations change.
- Drills reveal inaccurate steps.
- Owners change.
- Scheduled review dates arrive.
- Customer/partner contracts change.

Do not wait for annual review dates after major mid-cycle changes.

### 10.3. Risk-Based Approvals

An internal checklist may need only service owner review. Emergency procedures, security controls, or data recovery runbooks may require specialized approval. Apply realistic approval matrices without adding needless bureaucracy.

### 10.4. Deprecating Stale Docs

- Label superseded.
- Link to the replacement doc.
- Migrate links from alerts/portals.
- Archive per retention policy.
- Remove invalid copies per policy.
- Notify affected audiences.
- Update onboarding/search indexes.

Preserve historical records where needed for audits or traceability.

### 10.5. Auditing Links and Access

A runbook helps only if on-call can open it mid-incident. Verify:
- Alert links resolve cleanly.
- On-call and backup staff hold read permissions.
- Access does not depend on the author's personal account.
- Mobile/emergency access works if applicable.
- Content leaks zero secrets.
- Embedded dashboard links point to the right environments/scopes.

## 11. Designing Training Plans from Gaps

A training plan must specify who learns what, why, how, and how mastery is verified.

### 11.1. Plan Components

- Gap ID/source.
- Risk/priority.
- Audience/roles.
- Current competency.
- Target competency.
- Learning objectives.
- Content/materials.
- Learning methods.
- Facilitator/coach.
- Prerequisites.
- Duration/cadence.
- Assessment.
- Completion evidence.
- Follow-up exercise.
- Owner/due date.
- Effectiveness metrics.

### 11.2. Matching Methods to Gaps

| Gap | Method |
| --- | --- |
| Unfamiliar with policy/severity criteria | Briefings, microlearning, decision aids. |
| Unable to apply runbook | Guided walkthroughs, hands-on labs. |
| Unfamiliar with IC role | Tabletops and role rotations. |
| Complex technical mitigations | Sandbox labs, simulations, controlled game days. |
| Unclear communications | Writing drills, role-play, message reviews. |
| Weak handovers | Shift-handoff drills, checklist practice. |
| Rare/high-impact events | Scenario simulations, refreshers, quick references. |
| New tools/automation | Demos, guided practice, sandboxes, competency checks. |

### 11.3. Blended Learning

Combine:
- Short pre-reads.
- Briefings.
- Demonstrations.
- Guided practice.
- Scenario exercises.
- Feedback/debriefs.
- Job aids/runbooks.
- Follow-up assessments.

Never rely on long slide decks alone for skills requiring live incident decisions.

### 11.4. Just-in-Time Learning

For rare yet high-risk events, provide:
- Short checklists.
- Decision trees.
- Contact/authority cards.
- Brief videos/demos.
- Runbooks with verification steps.
- Periodic practice.

Just-in-time aids support competence; they do not replace hands-on practice when execution skill is needed.

## 12. Building Competency Matrices and Learning Paths

### 12.1. Role-Based Learning Path Examples

| Audience | Foundation | Practice | Advanced/Refresh |
| --- | --- | --- | --- |
| New on-call | Incident lifecycle, severity, escalation, runbooks | Guided service drills | Periodic scenario refreshers. |
| Experienced on-call | Service-specific failure modes, recovery | Hands-on mitigation drills | Cross-service dependency exercises. |
| Incident Commander | Command structure, SITREPs, decision logs | Tabletops with role rotation | Multi-team major incident simulations. |
| Technical Lead | Hypotheses, mitigations, guardrails | Technical scenarios | Complex dependency/failover drills. |
| Comms/Support | Verified facts, audiences, guidance | Message and macro simulations | External communication scenarios. |
| Service Owner | Impact, authority, recovery, residual risks | Decision/approval exercises | Risk and business continuity drills. |
| Scribe | Timelines, decisions, actions | Live note-taking drills | Multi-stream incident records. |

### 12.2. Prerequisites

Examples of learner prerequisites:
- Sandbox access.
- Basic grasp of service architecture.
- Test roles provisioned.
- Incident policy read.
- Awareness of contacts/escalation.
- Assigned facilitator and safety rules.

Never use production credentials in labs without explicit approval.

### 12.3. Competency Evidence

May include:
- Exercise scorecards.
- Artifact reviews.
- Runbook walk-throughs.
- Decision log quality.
- Command/role execution.
- Practical demonstrations.
- Supervisor observations.
- Follow-up operational performance.

Attendance proves completion, not competency.

## 13. Designing Gap-Driven Exercises

Exercises must target the exact behaviors needing improvement with clear evaluation criteria.

### 13.1. Scenario Design

Each scenario needs:
- Learning objectives.
- Service/context.
- Initial state.
- Injects/timeline.
- Roles.
- Expected decisions.
- Constraints.
- Safety boundaries.
- Stop conditions.
- Success criteria.
- Observer checklists.
- Debrief questions.

### 13.2. Timed Injects

Example flow:
1. Alert detects latency.
2. Customer reports expand scope.
3. Severity needs upgrading.
4. Technical Lead proposes mitigation.
5. Mitigation causes side effects.
6. An approver is unavailable.
7. Status page needs updating.
8. Shift handover occurs.
9. Recovery signals conflict.
10. Learners must define closure criteria.

Injects must test objectives, not merely add drama.

### 13.3. Safe Exercise Boundaries

- Use appropriate environments/test data.
- Notify participants and observers.
- Never send real customer messages without approval.
- Never trigger production changes.
- Assign an exercise controller and stop word.
- Have a stop plan if live systems are affected.
- Never include real secrets in drill materials.

### 13.4. Behavioral Evaluation

Examples:
- IC engages right roles and confirms owners.
- Technical Lead states evidence and uncertainty.
- Action owner reads back targets and preconditions.
- Approver is independent of requester per policy.
- Scribe logs timestamps and rationale.
- Comms Lead shares only verified facts.
- Service Owner confirms recovery criteria.

Never score purely by speed if learners bypassed guardrails.

## 14. Facilitation and Blameless Debriefs

Drills foster learning only when participants can discuss decisions and difficulties without fear of attack.

### 14.1. Facilitator Role

- State objectives and safety boundaries.
- Manage injects.
- Observe behaviors.
- Refrain from hinting answers during assessment.
- Record evidence.
- Separate exercise controller from players where needed.
- Halt on real risk.
- Facilitate debriefs.

### 14.2. Ground Rules

- Exercises are learning opportunities.
- Never use simulation errors for individual ranking.
- Learners are allowed to say "I don't know."
- Evaluate systems and decision context.
- Highlight strengths as well.
- Zero production changes during drills.
- Keep feedback specific, respectful, and tied to objectives.

### 14.3. Debrief Questions

- What information did you receive?
- How did you interpret the situation?
- What helped or hindered decisions?
- Did the runbook help?
- Were any owners/authorities unclear?
- What created extra workload?
- When did you realize a hypothesis was wrong?
- What would help next time?
- Which docs or tools need changes?

### 14.4. Hotwash and Formal Debrief

A hotwash captures immediate reactions right after the drill. A formal debrief later synthesizes evidence, systemic factors, action owners, and follow-ups. Never treat unverified hotwash impressions as final conclusions.

## 15. Measuring Training Effectiveness

Measurement must look beyond attendance headcount and training hours.

### 15.1. Evaluation Layers

| Layer | Question | Evidence |
|---|---|---|
| Participation | Did learners attend? | Attendance/completion. |
| Knowledge | Did they understand the material? | Quizzes, scenario questions. |
| Skill | Can they perform it? | Hands-on assessments, simulations. |
| Behavior transfer | Do they apply it on the job? | Observations, record reviews, runbook usage. |
| Operational outcome | Did gaps/risks shrink? | Drill trends, recurrence, detection/recovery outcomes. |

### 15.2. Never Rely on Quizzes Alone

Quizzes test recall, not whether a learner can run Incident Command during a major outage. Practical skills require scenarios or demonstrations.

### 15.3. Establish Pre-Training Baselines

Record:
- Pre-intervention performance.
- Drill results.
- Gap frequency.
- Service exposure.
- Metric definitions.
- Sample sizes.
- Known limitations.

Without a baseline, you cannot tell whether improvements came from training or shifts in traffic/service mix.

### 15.4. Evaluate Transfer Over Time

Post-training:
- Observe subsequent drills.
- Review real incident records.
- Inspect runbook usage.
- Interview on-call staff.
- Check action adoption.
- Compare against baselines and matching cohorts.

Timeframes depend on application frequency; do not wait for a real outage when safe simulations can verify transfer.

### 15.5. Measure Effectiveness, Not Just Completion

Suggested metrics:
- Competency pass rate per objective.
- Time to find/use runbooks.
- Role/authority accuracy.
- Decision log completeness.
- Recovery verification quality.
- Handover completeness.
- Repeat gap rate.
- Action verification rates.
- Participant confidence/feedback.
- Customer/operational outcomes where evidence suffices.

Never tie bonuses or penalties to single drill scores.

## 16. Updating Documentation and Training Together

Documentation and capability must stay synchronized. If runbooks change while training stays outdated, learners keep using old habits.

### 16.1. Change Impact Assessment

When docs change, determine:
- Which audiences are affected?
- Does the change alter decisions/actions?
- Is an immediate briefing needed?
- Is hands-on practice needed?
- Must quizzes/assessments change?
- Must alert links/bots be updated?
- Must old docs be deprecated?
- Who verifies adoption?

### 16.2. Classifying Change Magnitude

- Editorial: typos/formatting; usually requires no training.
- Clarification: clearer phrasing; may warrant a notice.
- Operational: altered steps, owners, or decision points; requires briefing/practice.
- High-risk: altered production actions, approvals, security, or recovery; requires review, targeted training, and drills before taking effect where feasible.

### 16.3. Version Alignment

Runbooks, slides, videos, quizzes, and drill scenarios must reference compatible policy versions. State effective dates and announce when older versions expire.

### 16.4. Change Communication

Notices must state:
- What changed?
- Why?
- Who is affected?
- When does it take effect?
- What must users do?
- What happens to old docs?
- Which training/assessments are required?
- Contact/owner for questions.

Never send generic announcements without telling recipients what actions to take.

## 17. Planning and Scheduling Training

### 17.1. Priority-Based Training Plans

A plan may structure:
- Critical gaps: immediate briefings/containment, rapid targeted drills.
- High gaps: role-based cohorts, hands-on practice, and assessments.
- Medium gaps: scheduled learning, refreshers, and doc updates.
- Low gaps: self-service materials, knowledge base, and review triggers.

### 17.2. Scheduling and Cadence

Factor in:
- On-call rotations.
- New joiner onboarding.
- Service releases/architecture shifts.
- Policy updates.
- Seasonal peaks.
- Drill cadences.
- Staff turnover.
- Long gaps between rare incidents.

Rare/high-impact events require periodic refreshers and job aids because unused skills decay.

### 17.3. Resourcing

Account for:
- Facilitators.
- Service experts.
- Sandboxes/environments.
- Participant time.
- Exercise controllers.
- Observers.
- Access/permissions.
- On-call coverage backfill.
- Budgets if applicable.

Never schedule training without arranging on-call coverage or realistic practice time.

### 17.4. Avoiding Operational Disruption

Split into cohorts, pick off-peak windows, and maintain on-call coverage. For critical updates, use multiple short sessions, controlled recordings, and group practice.

## 18. Tracking Actions and Closing Learning Gaps

Every gap requires an auditable action record.

### 18.1. Action Fields

- Gap ID.
- Action ID.
- Action description.
- Type: document/process/tooling/training/architecture.
- Owner.
- Sponsor.
- Due date.
- Dependencies.
- Acceptance criteria.
- Verification method.
- Status.
- Evidence link.
- Residual risk.
- Review/reopen triggers.

### 18.2. Action Statuses

- Proposed.
- Approved.
- Planned.
- In progress.
- Implemented.
- Verified.
- Deferred.
- Risk accepted.
- Cancelled.

Implemented does not equal Verified. Training completed does not equal competency demonstrated.

### 18.3. Acceptance Criteria

Example gap: IC failed to confirm decision authority in tabletop.

Actions:
- Update incident command guide.
- Pin authority card in incident channel.
- Train IC cohort.
- Run role-rotation drill.

Acceptance:
- Learners identify decision owners accurately in scenarios.
- Handovers include acknowledgements.
- Decision logs state authority clearly.
- Service owner confirms doc accuracy.
- Subsequent drills do not repeat the gap in the assessed cohort.

### 18.4. Reopen Triggers

Reopen a gap when:
- A new drill repeats the same behavior.
- A real incident shows docs are unusable.
- Policies/architecture change.
- Actions fail to lower recurrence.
- Owners/permissions change.
- Prior verification evidence becomes obsolete.

## 19. Sample Learning Gap Register

```yaml
learning_gap:
  id: GAP-2026-018
  title: "Recovery is declared before end-to-end verification"
  source:
    type: "incident_postmortem"
    reference: "<incident-or-review-reference>"
    observed_at: "<timestamp>"
  scope:
    services:
      - "<service>"
    roles:
      - "incident-commander"
      - "service-owner"
  observed_condition:
    fact: "Incident was marked recovered before critical journey checks completed"
    expected: "Recovery criteria verified for the affected scope"
    unknowns:
      - "Whether an independent verification existed in another system"
  classification:
    - "procedure_gap"
    - "documentation_gap"
    - "skill_gap"
  risk:
    priority: "HIGH"
    rationale: "Premature recovery status may mislead customers and responders"
  interventions:
    - type: "document"
      action: "Update recovery checklist and state definitions"
      owner: "<service-owner>"
      due_date: "<date>"
      acceptance_criteria: "Checklist reviewed and linked from incident workflow"
    - type: "training"
      action: "Run recovery-verification scenario"
      audience:
        - "incident-commanders"
        - "service-owners"
      owner: "<training-owner>"
      due_date: "<date>"
      acceptance_criteria: "Participants verify all required scope and evidence"
  verification:
    method: "tabletop_and_record_review"
    verifier: "<independent-reviewer>"
    status: "PLANNED"
  residual_risk: "<description>"
```

Hypothetical template. Never copy live incident IDs, roles, or priorities as production data.

## 20. Sample Document Change Record

```yaml
document_change:
  document_id: "<document-id>"
  title: "<runbook-or-policy-title>"
  owner: "<owner-role>"
  current_version: "3.1"
  proposed_version: "3.2"
  trigger_gap_ids:
    - "GAP-2026-018"
  change_type: "OPERATIONAL"
  summary:
    - "Add explicit recovery verification criteria"
    - "Clarify partial recovery and reopen handling"
  affected_audiences:
    - "on-call"
    - "incident-commanders"
    - "service-owners"
  reviewers:
    - "<technical-reviewer>"
    - "<policy-owner>"
  approval:
    required: true
    approver: "<authorized-owner>"
  effective_date: "<date>"
  training_required:
    - "targeted briefing"
    - "recovery verification exercise"
  supersedes: "<old-version-reference>"
  verification:
    - "independent task walk-through"
    - "exercise scenario"
```

## 21. Sample Training Plan

```yaml
training_plan:
  plan_id: "<plan-id>"
  linked_gap_ids:
    - "<gap-id>"
  priority: "HIGH"
  audience:
    roles:
      - "incident-commander"
      - "service-owner"
    cohort: "<cohort>"
    prerequisites:
      - "incident policy briefing"
  competency:
    current_state: "<observed behavior>"
    target_state: "<observable behavior>"
    objectives:
      - "Confirm recovery criteria and evidence"
      - "Record scope, owner and unresolved workstreams"
  learning_design:
    methods:
      - "pre-read"
      - "facilitated tabletop"
      - "hands-on practice"
      - "debrief"
    duration: "<duration>"
    facilitator: "<role>"
    environment: "<approved-sandbox>"
  assessment:
    method: "scenario_observation"
    pass_criteria:
      - "All critical recovery checks are performed"
      - "Unknowns and partial recovery are stated accurately"
    evidence_location: "<controlled-reference>"
  follow_up:
    review_after: "<interval>"
    measures:
      - "exercise performance"
      - "record quality"
      - "repeat gap rate"
  owner: "<training-owner>"
  due_date: "<date>"
```

## 22. Walkthrough Scenario: Premature Recovery Declaration

**Simulated** scenario: During a major incident, gateway errors drop after a traffic shift. The incident record moves to Resolved. Afterward, Support continues receiving Mobile Checkout reports; transaction reconciliation remains open, and client-specific synthetics have not finished.

### 22.1. Discovering Gaps

Evidence:
- Incident timeline shows Resolved before synthetic checks finished.
- Status page stated service restored.
- Support macros did not distinguish Web from Mobile.
- Runbook required checking gateway health only.
- Service owner had not confirmed data/reconciliation state.

### 22.2. Classification

- Procedure gap: recovery criteria fail to cover full user journeys.
- Documentation gap: runbook omits partial recovery and verification.
- Skill gap: coordinator did not know to hold Monitoring state.
- Coordination gap: Support did not receive updated delta guidance.
- Tooling gap: dashboard lacks client-segment breakdown.

### 22.3. Remediation

1. Update recovery checklist.
2. Add Partial Recovery/Monitoring states.
3. Add client/region-level synthetics.
4. Update Support macros.
5. Train ICs and Service Owners.
6. Run recovery verification drill.
7. Audit a sample of subsequent incidents.

### 22.4. Verification

Do not merely check that docs were published. Learners must:
- Identify true scope.
- Check critical journeys.
- State transaction unknowns.
- Hold appropriate status states.
- Sync with Support/Comms.
- Log evidence and owners.

## 23. Counter-Scenario: On-Call Knows Failover Yet Lacks Authority

A tabletop shows on-call failing to run failover. Initially, the gap is logged as "lack of skill." Closer review reveals:
- On-call knows every technical step.
- Runbook requires service owner approval.
- Contact list is stale.
- Service owner has no backup.
- Replica lag dashboard blocks on-call role read access.

### 23.1. Accurate Diagnosis

These are authority, documentation, access/tooling, and coverage gaps; training alone solves nothing.

### 23.2. Interventions

- Update primary/backup approvers.
- Clarify emergency containment authority.
- Provision appropriate dashboard read access.
- Update runbook and escalation paths.
- Drill approvals and failover in a safe environment.
- Review permissions periodically.

### 23.3. Lesson

Never blame a skill gap before verifying whether conditions even allow the learner to act.

## 24. Counter-Scenario: Stale Runbooks and Competing Copies

After a queue platform migration, a team updates a wiki, yet alerts still link to an old PDF. On-call runs outdated commands and triggers a retry storm.

### 24.1. Gaps

- Unclear source of truth.
- Alert links un-updated.
- Old docs undeprecated.
- Change impact assessment omitted audience.
- No post-publish task walk-through.

### 24.2. Interventions

- Assign document owner.
- Designate canonical runbook.
- Fix alert/portal links.
- Mark old PDF superseded.
- Update training/job aids.
- Add link checks and runbook reviews to change checklists.
- Drill queue failures with the new version.

### 24.3. Verification

On-call independently locates the doc from the alert and executes the sandbox scenario—without relying on memorizing a new URL from an announcement.

## 25. Counter-Scenario: Training Completed Yet Gaps Recur

A cohort finishes an Incident Command course and passes a quiz. In the next drill, ICs still fail to assign roles and decision logs lack owners.

### 25.1. Why Completion Was Insufficient

- Quizzes measure knowledge, not hands-on skill.
- Content lacked practical application.
- Scenarios differed from real context.
- Learners lacked opportunities to apply it.
- Authority/processes remained unclear.
- Assessment criteria ignored behavior.

### 25.2. Adjustments

- Use role-play and inject-driven scenarios.
- Observe role-assignment/decision behaviors directly.
- Add an authority card.
- Provide team coaching.
- Run short refreshers.
- Review real incident records over time.
- Fix process/tooling in parallel.

### 25.3. Verification

Re-evaluate via an equivalent drill and subsequent incident records. Log sample sizes and limits; never declare a gap closed based on high quiz scores.

## 26. Governance: Sustaining the Update Loop

### 26.1. Review Cadences

- Post major incident: record gaps and immediate actions.
- Post tabletop/game day: debrief and update learning register.
- Monthly/quarterly: review high-risk gaps and overdue actions.
- On architecture/tool/policy changes: run change impact assessments.
- During onboarding: verify learning paths and access.
- Periodically: document owner reviews, link/access audits, and competency refreshers.

Actual frequency follows risk and operational cadence.

### 26.2. Review Board or Owner Group

May include:
- Incident Management owner.
- Service/SRE/Platform owners.
- Training/Learning owner.
- Security/Data/Privacy reviewers.
- Support/Comms representatives.
- Risk/Compliance when needed.
- Sponsors for cross-team issues.

The purpose is deciding priorities, ownership, and resourcing—not creating meetings without decision power.

### 26.3. Learning Loop Dashboard

Track:
- Open gaps by priority.
- Gap age.
- Actions by type/status.
- Overdue actions.
- Documents overdue for review.
- Training coverage by role.
- Competency assessment outcomes.
- Repeat gap rates.
- Drill findings.
- Verified effectiveness.
- Residual risks.

Never use this dashboard as an individual ranking leaderboard.

### 26.4. Closing Gaps

Close a gap only when:
- Root causes/gap types are adequately understood.
- Interventions are deployed.
- Documentation has owner/version/approval.
- Audiences are properly notified/trained.
- Competency or controls are verified.
- Evidence is archived.
- Residual risks are accepted by proper authority.
- Reopen triggers exist if conditions shift.

## 27. Anti-Patterns to Avoid

| Anti-Pattern | Risk | Better Practice |
| --- | --- | --- |
| Turning every gap into a course | Misses process/tooling/authority fixes | Classify gaps first. |
| "Remind everyone to be careful" | No clear behavior or acceptance | Write observable objectives and controls. |
| Counting attendance as competency | Learners may still fail execution | Practical assessments and behavioral evidence. |
| Editing only the wiki | Alerts keep linking to stale copies | Source of truth, link audits, and deprecation. |
| Ownerless documents | Content decays | Named owner, reviewer, and review date. |
| Command-only runbooks | Missing preconditions/stop/verify | Document triggers, scope, guardrails, rollback, outcomes. |
| Skipping access checks | On-call locked out mid-incident | Task walk-throughs using real roles. |
| Training instead of authority | Learners know how yet aren't allowed | Fix decision rights/escalation. |
| Showcase-only drills | Generates no evidence | Objectives, observer checklists, and debriefs. |
| Scoring speed alone | Ignores safety/quality | Evaluate accurate behavior and outcomes. |
| Closing gaps upon publishing | Adoption untested | Verify via drills/operations. |
| Forgetting quizzes after policy shifts | Tests obsolete rules | Version alignment. |
| Leaving stale docs undeprecated | On-call uses wrong steps | Superseded notices and link migration. |
| Omitting unknowns | Premature conclusions | Clear evidence/uncertainty/owners. |
| Assigning actions to groups | Nobody is accountable | One owner, contributors, and verifier. |

## 28. Checklist for Updating Docs and Training Plans

**Discovery and Analysis:**

- [ ] Gap backed by source/evidence.
- [ ] Observed and expected behaviors clear.
- [ ] Facts/hypotheses/unknowns separated.
- [ ] Gap accurately classified.
- [ ] Risk, scope, and audience identified.
- [ ] Process/tooling/authority/architecture checked.

**Documentation:**

- [ ] Source of truth clear.
- [ ] Owner/reviewer/approver clear.
- [ ] Triggers, preconditions, steps, verification, stop/rollback included.
- [ ] Version/effective date/review date present.
- [ ] Links and access verified.
- [ ] Old docs deprecated.
- [ ] Security/privacy classification appropriate.
- [ ] Task walk-through completed.

**Training:**

- [ ] Audience and competency matrix defined.
- [ ] Observable learning objectives written.
- [ ] Methods match gap types.
- [ ] Prerequisites/access/environments ready.
- [ ] Scenarios/assessments have success criteria.
- [ ] Facilitators/observers/debriefs arranged.
- [ ] Safety boundaries clear.
- [ ] Follow-ups/refreshers scheduled.

**Verification and Governance:**

- [ ] Acceptance criteria backed by evidence.
- [ ] Implemented and Verified separated.
- [ ] Adoption/behavior transfer evaluated.
- [ ] Repeat gaps/operational outcomes tracked.
- [ ] Side effects and residual risks logged.
- [ ] Owner, due date, sponsor, and verifier clear.
- [ ] Reopen triggers defined.
- [ ] Lessons shared with right audiences.

## 29. Practice Exercises and Suggested Answers

### Exercise A — Gap from a Postmortem

An incident shows Support used an old workaround after mitigation changed.

**Prompt:** Write a gap statement, classify it, and propose actions.

*Suggested Answer:* Log evidence of strategy change timestamp, message version, and stale macro. Gaps may span documentation, coordination, and tooling. Update canonical messages, macro versions, notification/ACK workflows, and Support training.

### Exercise B — Didn't Know or Couldn't Do?

On-call did not execute failover during a drill.

**Prompt:** List at least five questions before proposing training.

*Suggested Answer:* Did they know criteria? Was the runbook accurate? Did dashboards exist? Did they have permissions? Was the approver available? Were backup paths ready? Were preconditions met? Is this a skill, authority, tooling, or procedure gap?

### Exercise C — Learning Objective

An IC failed to log decision rationale during an incident.

**Prompt:** Write an assessable learning objective.

*Suggested Answer:* During a tabletop, the IC logs every major decision with timestamp, situation/evidence, options, rationale, approver, owner, and next review; observers score against the decision-log rubric.

### Exercise D — Stale Documentation

Alerts link to an outdated PDF runbook after a queue platform change.

**Prompt:** Draft a document change plan.

*Suggested Answer:* Identify source of truth, owner, version; update content/links; deprecate the PDF; fix alert/portal links; notify audience; run a task walk-through and queue drill.

### Exercise E — Training Done, Behavior Unchanged

Staff passed a quiz yet still missed stop conditions.

**Prompt:** Redesign the assessment.

*Suggested Answer:* Run a scenario with injects hitting a guardrail; require participants to halt the action, state evidence, notify the IC, and log the decision. Observe behavior rather than asking definitions.

### Exercise F — Systemic Gap

Multiple services lack per-tenant dashboards, hiding customer impact in aggregates.

**Prompt:** Should we run a training course for on-call?

*Suggested Answer:* Training can teach segmenting via existing sources, yet primary remediation belongs to observability/platform. Log a systemic problem with owner, roadmap, interim guidance, and coverage verification.

### Exercise G — Prioritizing Gaps

An authority gap risks delaying critical failover; a formatting gap makes docs harder to read.

**Prompt:** Rank priority and explain.

*Suggested Answer:* The authority gap carries higher risk and requires clarifying decision rights/backups immediately. Fix formatting too, without letting it displace critical remediation.

### Exercise H — End-to-End Learning Loop Exercise

Divide into Incident Management Owner, Service Owner, IC, Technical Lead, Training Owner, Document Owner, Support/Comms, Security Reviewer, Facilitator, and Scribe. The facilitator introduces turns:

1. A real incident reveals premature recovery declaration.
2. Postmortem proposes "train ICs."
3. Tabletop shows the runbook omits partial recovery.
4. Support still uses stale macros.
5. Service owner is unsure who holds approval rights.
6. On-call cannot access dashboards.
7. Training quiz passes yet simulation fails.
8. New doc publishes while alert still links old version.
9. A drill uncovers a fresh gap.
10. Action owner marks Done without verification.
11. Sponsor has not funded the platform fix.
12. Next incident repeats the same behavior.

The team must:
- Write evidence-based gap records.
- Classify multiple gap types.
- Prioritize by risk.
- Identify audience/competencies.
- Write learning objectives.
- Build document change and training plans.
- Design assessments/exercises.
- Set acceptance criteria and verifiers.
- Track adoption/operational outcomes.
- Handle residual risks and reopens.

**Evaluation Criteria:** Avoid reducing every gap to training; docs have owners/versions; objectives are observable; assessments fit; actions have evidence/owners; gaps close only after verification; process/tooling/authority issues are properly addressed.

## 30. Review Questions

1. Why turn lessons learned into documentation and training?
2. Which sources can uncover learning gaps?
3. How does a knowledge gap differ from skill, procedure, documentation, tooling, and authority gaps?
4. How do you write an evidence-based gap statement?
5. Why separate facts, interpretation, hypotheses, and unknowns?
6. Which dimensions help prioritize gaps?
7. How do you target the right audience?
8. What should a competency matrix describe?
9. What characterizes a strong learning objective?
10. When should you fix docs rather than run a course?
11. When must tooling/architecture/authority change?
12. How should a strong runbook define triggers, preconditions, stops, and verification?
13. What metadata does document control require?
14. How do you manage stale docs and competing copies?
15. Which fields does a training plan need?
16. How does a tabletop differ from a hands-on lab and a game day?
17. How do you keep exercises safe?
18. What principles guide blameless debriefs?
19. Why are attendance/quizzes insufficient to prove competency?
20. How do you measure behavior transfer and operational outcomes?
21. When docs change, how should training and alert links stay aligned?
22. How does Implemented differ from Verified?
23. When must a learning gap be reopened?
24. How do you evaluate residual risk and handle under-resourced actions?
25. What evidence proves a complete learning loop actually closed a gap?

**Expected Outcome:** Learners can **update documentation and training plans from discovered gaps** by gathering evidence, classifying gap types accurately, prioritizing by risk, identifying audiences and competencies, and selecting matching doc, process, tooling, or training changes. Each intervention carries an owner, version, objective, acceptance criteria, and verifier. Effectiveness is verified via behaviors in drills and work, response quality, and recurrence trends—turning incident lessons into sustained, continuously improving operational capability.
