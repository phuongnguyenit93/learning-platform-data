# Organizing On-Call Shadowing and Guided Practice

Reading runbooks, browsing dashboards, and studying incident management procedures are necessary preparation, yet insufficient to make an engineer ready for live on-call shifts. When an alert fires at midnight, multiple signals shift together, a service owner is unresponsive, and users are impacted, responders must know how to classify severity, gather evidence, communicate, choose safe actions, and recognize when to escalate. These capabilities form through observing real work, deliberate practice, and feedback from experienced mentors.

On-call shadowing lets learners watch how an experienced responder operates in real contexts. Guided practice lets learners try tasks suited to their level, receive immediate help when needed, and learn after each attempt. As capability grows, learners advance to reverse shadowing: leading part of a workflow while a mentor observes and stands ready to step in.

A strong program balances three pillars: **learners gain exposure to real work, services and customers stay protected, and readiness is evaluated by observable behavior**. Learners never automatically gain permission to mutate production just by shadowing a shift. Mentors retain operational accountability and decision authority under incident policy.

This lesson belongs to the **Drills and Training** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from detection, impact severity classification, and establishing Incident Command through investigation, mitigation, and recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills.

**After this lesson, you will be able to:**

- Design shadowing, guided practice, and reverse shadowing programs.
- Define learning objectives and clear responsibility boundaries per role.
- Run live shift shadowing without disrupting response or exposing sensitive data.
- Scale participation progressively based on capability evidence.
- Practice triage, incident communication, runbook usage, and handovers safely.
- Give specific feedback, lead blameless debriefs, and build improvement plans.
- Evaluate readiness and sign off using rubrics rather than logged shadowing hours alone.

## 1. What Problems Do Shadowing and Guided Practice Solve?

A newcomer may understand severity theory yet miss that one isolated alert is not enough to declare a major incident. They may know how to read queue depth yet miss that oldest message age is the signal tied to business deadlines. They may memorize rollback steps yet fail to verify targets, approvals, blast radius, and recovery criteria before acting.

Shadowing and guided practice connect knowledge to workplace behavior:

- **Shadowing:** the learner observes an experienced responder performing duties; the mentor explains decisions and context.
- **Guided practice:** the learner performs bounded tasks under agreed limits with direct mentor support.
- **Reverse shadowing:** the learner leads a task or simulated shift while the mentor observes and intervenes only as needed.
- **Independent practice:** the learner operates within formally granted permissions and approved readiness scope per organizational process.

### 1.1. Observing Does Not Equal Mastery

A learner can watch a mentor handle 10 incidents without proving they can:

- Spot critical signals independently.
- Ask questions that narrow scope.
- Explain why an action is safe.
- Recognize insufficient evidence.
- Communicate without an ETA.
- Stop when preconditions fail.

Thus, shadowing supplies context and exposure; guided practice creates the opportunity to demonstrate behavior.

### 1.2. Practicing Does Not Equal Free-Rein Execution

Learners can practice:

- Summarizing status from permitted dashboards/logs.
- Drafting incident updates.
- Proposing severity based on policy.
- Reading runbooks and checking preconditions.
- Rehearsing handovers.
- Running read-only commands in sandboxes.

Actions altering production, data, access permissions, or traffic must follow dedicated permission, approval, and supervision rules.

### 1.3. Goal: Reducing Risk During Accountability Transfer

The program should help mentors answer: "What evidence proves this person can handle task X in scope Y with support level Z?" That question is far more practical than "How many shifts did they sit alongside me?"

## 2. Workplace Learning Formats

| Format | What the Learner Does | Participation Level | Suitable Evidence |
|---|---|---|---|
| **Observation/shadowing** | Observes, takes notes, asks questions at safe times. | Low | Observation notes, explaining decisions afterward. |
| **Guided walkthrough** | Walks through a past incident or sanitized timeline. | Low–moderate | Failure path summary, identifying next checks. |
| **Tabletop exercise** | Discusses scenarios driven by injects. | Moderate | Decision log, communication drafts. |
| **Sandbox/lab practice** | Executes operations in an isolated environment. | Moderate | Command output, verification evidence. |
| **Guided live task** | Performs read-only or low-risk tasks on live shifts. | Moderate, supervised | Mentor observation and output. |
| **Reverse shadowing** | Learner coordinates tasks; mentor watches with override authority. | High, still supervised | Behavioral rubric and mentor sign-off. |
| **Independent on-call** | Assumes on-call rotation under formal authorization. | Full within granted scope | Readiness approval, operational outcomes. |

### 2.1. Choosing Format by Risk

Not every skill belongs on production for a first attempt. Tasks risking data loss, security exposure, wide customer impact, or hard rollbacks belong in labs/tabletops first. Live shifts suit observation, read-only triage, communication drafting, and guardrailed tasks.

### 2.2. Combining Formats

A typical path moves through:

1. Reading policies/runbooks and orientation.
2. Live shift shadowing.
3. Walkthroughs of closed incidents.
4. Tabletop/sandbox practice.
5. Bounded live tasks in safe scope.
6. Reverse shadowing.
7. Readiness review and authorization.

Do not force everyone through an identical number of sessions; ensure essential capabilities are observed and verified.

## 3. Defining Target Competencies Before Scheduling

A shadowing program should not start by pairing learners randomly with whoever is free. Define what the learner must become able to do.

### 3.1. Incident Response Competency Domains

| Competency | Observable Behaviors |
|---|---|
| **Detection and triage** | Cross-checks alerts against SLIs, determines scope, separates symptoms from causes. |
| **Severity assessment** | Applies severity policy, states impact and escalation triggers. |
| **Incident Command** | Understands IC, technical lead, scribe, and communications lead roles. |
| **Investigation** | Forms testable hypotheses, preserves evidence, avoids needless changes. |
| **Mitigation** | Verifies preconditions, permissions, blast radius, stop/rollback paths. |
| **Communication** | Sends updates clarifying facts, unknowns, actions, and next update time. |
| **Recovery verification** | Checks user journeys, backlogs, data state, and observation windows. |
| **Handoff** | Transfers status, decisions, owners, and open questions. |
| **Learning** | Records timelines, contributing conditions, and blameless improvement actions. |

### 3.2. Writing Behavioral Learning Objectives

Avoid generic goals like "understand incident response." Write:

> When receiving a checkout degradation alert in the sandbox, the learner identifies service/region/cohort, names at least two evidence sources to check, proposes severity per policy, and explains why root cause cannot yet be concluded.

A strong objective states:

- Context/situation.
- Expected action.
- Correctness/completeness criteria.
- Permitted level of support.

### 3.3. Breaking Capabilities into Observable Tasks

For example, "incident communication" splits into:

- Writing an impact statement.
- Separating facts/hypotheses/unknowns.
- Handling ETAs or next update times properly.
- Issuing corrections for inaccurate info.
- Adapting for another audience while preserving facts.

Small tasks let mentors give concrete feedback and help learners know what to practice next.

## 4. Roles: Learner, Mentor, Shift Lead, and Incident Commander

Shadowing works when everyone knows who holds accountability and decision power.

| Role | Responsibility |
|---|---|
| **Learner/shadower** | Observes, takes safe notes, asks questions at appropriate times, executes assigned tasks. |
| **Mentor/buddy** | Explains context, assigns suitable tasks, observes, gives feedback, intervenes as needed. |
| **Shift lead/on-call lead** | Coordinates shift workload, assignments, and escalation. |
| **Incident Commander** | Directs incidents, decides per authority/policy, holds response priorities. |
| **Service owner** | Confirms service-specific procedures, recovery criteria, and risks. |
| **Training coordinator** | Manages objectives, scheduling, evidence, and readiness reviews. |

### 4.1. Mentors Do Not Do Everything for the Learner

Mentors must leave room for learners to think and try suitable tasks. If a mentor always answers first, writes every update, and runs every command, the learner watches keystrokes without building decision-making skill.

### 4.2. Mentors Retain Accountability for Safety

Mentors must:

- Confirm tasks stay within learning scope.
- Retain coordination authority during live incidents.
- Block learners from unauthorized actions.
- Intervene before blast radius risks being exceeded.
- Protect data and access permissions.
- Alert shift lead/IC if mentoring slows response.

### 4.3. The IC Is Not Automatically the Mentor

In a major incident, the IC must focus entirely on coordination. A technical lead or dedicated buddy may serve as mentor, avoiding loading teaching duties onto a busy IC. Under high workload, switch the learner to silent observer or pause shadowing.

## 5. Pre-Shift Shadowing Agreement

Before starting, mentor and learner should align on a short agreement.

### 5.1. Items to Agree Upon

- Shift learning objectives.
- Learner role: observer, note-taker, or guided tasks.
- Channels/data permitted for viewing.
- Prohibited learner actions.
- How to ask questions during incidents.
- Signals for mentor intervention.
- Confidentiality and note storage rules.
- How to end or pause shadowing.

### 5.2. Sample Opening Brief

~~~text
Shift / date:
Mentor:
Learner:
Learning objectives:
Permitted participation:
Read-only systems/channels:
Restricted data/actions:
How to ask questions:
Interruption / stop signal:
Incident escalation owner:
Debrief time:
~~~

### 5.3. Confirm Participation Level Per Incident

Participation can change mid-shift. A learner allowed to draft updates during a minor issue may need to halt all active learning tasks if the incident escalates to major severity.

### 5.4. Never Assume Learners Inherit Mentor Access

Access follows policy and least privilege. Mentors must never share sessions, tokens, passwords, or widen permissions solely to make observation convenient.

## 6. Safety Boundaries When Observing Live Incidents

Live incidents are not test environments. Learning goals always yield to protecting users, data, and active response.

### 6.1. Observer Rules

- Never post in incident channels unless assigned a role.
- Never alter incident assignment/severity unilaterally.
- Never run state-changing commands.
- Never escalate privileges or use mentor credentials.
- Never copy raw logs, PII, secrets, or customer payloads into personal notes.
- Never contact vendors/customers or send official notices without authorization.
- Never slow responders with questions during critical moments.

### 6.2. Read-Only Access Still Requires Authorization

Reading logs, traces, dashboards, or customer records can still expose sensitive data. View only systems and data the learner is authorized for; prefer aggregate/masked views where possible.

### 6.3. When to Pause Shadowing

- Incident severity rises or response requires the mentor's full focus.
- Learner risks accessing or exposing sensitive data.
- Mentor loses capacity to supervise.
- Learner is asked to perform out-of-scope actions.
- Incident command requests reducing participants in channels/bridges.
- Observer presence creates friction or impacts customers.

### 6.4. Stop Signal

Mentor or IC can clearly state "pause learning" or "observer only." The learner stops questions/tasks immediately, steps back from assigned duties, and enters observer mode as instructed.

### 6.5. Post-Incident Hygiene

Never export incident data outside authorized systems. Training notes should capture sanitized patterns, decisions, and lessons—never customer identifiers, credentials, or sensitive content.

## 7. Progressive Participation Path

Do not promote a learner from observer to primary on-call merely because they sat through a quota of shifts. Use stages with clear entry/exit criteria.

~~~mermaid
flowchart TD
    A["Orientation and access review"] --> B["Observe: shadowing"]
    B --> C["Explain: guided walkthrough"]
    C --> D["Practice: tabletop and sandbox"]
    D --> E["Perform bounded tasks with mentor"]
    E --> F["Lead: reverse shadowing"]
    F --> G{"Competency evidence sufficient?"}
    G -->|No| H["Targeted practice and feedback"]
    H --> F
    G -->|Yes| I["Readiness review and scoped authorization"]
    I --> J["Independent duties with normal escalation"]
~~~

### 7.1. Stage 0 — Orientation

Learner is introduced to:

- Service architecture and critical user journeys.
- Severity policy and incident lifecycle.
- On-call roles, escalation, and communication channels.
- Runbook locations, access policies, and security boundaries.
- Production operational safety rules.

**Exit criteria:** learner can explain who holds coordination authority, where incident state is logged, and how to escalate when uncertain.

### 7.2. Stage 1 — Observe

Learner watches mentor handle triage, communication, and handovers. Mentor explains reasoning once response workload permits.

**Exit criteria:** learner can summarize timeline, impact, knowns/unknowns, and decisions without confusing symptoms with causes.

### 7.3. Stage 2 — Explain

Learner reviews a closed incident or tabletop and explains:

- Why that severity was selected.
- Which evidence supported hypotheses.
- Why actions were chosen.
- What preconditions/stop criteria applied.
- How recovery was verified.

**Exit criteria:** structured reasoning that explicitly recognizes uncertainty.

### 7.4. Stage 3 — Practice

Learner executes tabletops, sandboxes, and read-only tasks. Mentor supplies injects or feedback during practice.

**Exit criteria:** learner meets rubrics for selected tasks and knows when to stop/escalate if preconditions fail.

### 7.5. Stage 4 — Bounded Live Tasks

Learner performs approved live-shift tasks, such as:

- Drafting impact summaries.
- Cross-checking dashboards/SLIs.
- Logging timeline entries in the incident record.
- Preparing handover drafts.
- Running authorized read-only checks.

**Exit criteria:** stays within scope, accurate evidence, and mentor did not have to catch safety-critical mistakes.

### 7.6. Stage 5 — Reverse Shadowing

Learner leads triage, a tabletop, or an appropriate shift portion. Mentor watches, guides as needed, and retains immediate override power.

**Exit criteria:** learner demonstrates steady behavior across varied scenarios—not just a single happy path.

### 7.7. Stage 6 — Readiness and Authorization

Training coordinator aggregates evidence; service/on-call owner reviews readiness and defines authorized duty scope. Authorization is a formal operational decision, never an automatic byproduct of finishing a course.

## 8. Structured Observation

Shadowing turns into passive screen-watching if learners lack an observation framework. Use an observation guide focused on decisions and evidence.

### 8.1. Sequential Observation

For each event, the learner notes:

1. **Signal:** what drew the responder's attention?
2. **Question:** what did the responder need to know before deciding?
3. **Evidence:** which sources were checked?
4. **Interpretation:** how did they interpret it, and what were its limits?
5. **Decision:** which action/communication was chosen?
6. **Guardrail:** which preconditions, approvals, or stop conditions applied?
7. **Outcome:** what changed after the action?
8. **Learning:** what would be done differently next time?

### 8.2. Observe What Was Deliberately *Not* Done

Experienced responders intentionally refrain from certain moves:

- Not jumping to root cause prematurely.
- Not running restarts before confirming targets.
- Not retrying unknown payments.
- Not expanding scope without verification.
- Not promising baseless ETAs.

Mentors should explain why delaying or rejecting an action is itself a vital skill.

### 8.3. Log Decision Points, Not Chat Transcripts

Focus notes on:

- Signals triggering decisions.
- Alternatives weighed.
- Risks/trade-offs.
- Authority/approvals.
- Confirming evidence.

Do not copy raw chat/logs. Point to the official incident record if the learner has permission.

### 8.4. Sample Observation Note

~~~text
Scenario / incident reference:
Learning objective:
Time / decision point:
Signal observed:
Question asked by responder:
Evidence consulted:
Interpretation / uncertainty:
Decision and rationale:
Guardrail / approval:
Observed outcome:
What learner understood:
Question for debrief:
~~~

## 9. How Mentors Explain Reasoning

Mentors should not merely say "I picked this because the runbook says so." Learners need to grasp conditions and trade-offs.

### 9.1. Selective Think-Aloud

A mentor might briefly narrate:

> Error rate is rising in region A, yet mobile sample size is too small. I'll check synthetics and logical checkout success before locking scope. No basis for rollback yet since there is no deployment correlation.

This illustrates expressing evidence and uncertainty, not a fixed script for every incident.

### 9.2. Separate Teaching from Critical Moments

During urgent responses, prioritize action and coordination. Detailed explanations wait until containment stabilizes. Never force a mentor to lecture continuously while commanding a major outage.

### 9.3. Prompting Questions

- Which signal looks most reliable here, and why?
- What unknown could flip this decision?
- If this action goes wrong, what is the blast radius?
- What must be checked before widening scope?
- What evidence shows the service is restored?
- Who needs an update if the hypothesis shifts?

### 9.4. Avoid Acting as the Sole Answer Key

Encourage learners to compare options and weigh trade-offs. When multiple valid paths exist, explain what context made your chosen path fit this incident.

## 10. Guided Practice: Bounded Tasks

Tasks should stretch capability slightly without exceeding current skill and permissions.

### 10.1. Task Structure

Every guided practice task specifies:

- Objective.
- Scenario/context.
- Allowed actions.
- Restricted actions.
- Expected output.
- Timebox.
- Mentor support level.
- Stop/escalation conditions.
- Debrief criteria.

### 10.2. Example Task: Impact Summary

**Objective:** learner drafts an impact summary for checkout degradation.

**Allowed:** read authorized dashboards and incident notes; state service, region, time window, metrics, and uncertainty.

**Restricted:** do not post outside the training channel; do not alter severity.

**Expected output:** states confirmed cohorts, cohorts lacking telemetry, sources, and timestamps.

**Mentor review:** checks figures, denominators, scope, and certainty wording.

### 10.3. Example Task: Reading a Runbook

Ask the learner to locate the procedure for queue backlog and present:

- Trigger.
- Required preconditions.
- Permissions/approvals.
- Impact bounds.
- Stop/rollback.
- Verification.

The learner proposes the action; the authorized mentor/operator decides whether to execute.

### 10.4. Timeboxing

Tasks need realistic deadlines. If the learner stalls, the mentor helps pinpoint the gap and turns it into follow-up practice—never letting a learning task delay live response.

## 11. Designing Guided Practice by Risk Tier

| Task Class | Learning Examples | Supervision Mode |
|---|---|---|
| **Read-only** | Inspect SLIs, alert history, queue age. | Mentor verifies access and interpretation. |
| **Communication draft** | Draft impact updates, handovers. | Mentor/IC reviews before publishing. |
| **Decision proposal** | Propose severity/mitigation. | Learner presents rationale; authorized owner decides. |
| **Sandbox mutation** | Restart mock service, replay test queue. | Mentor checks reset/stop controls. |
| **Low-risk live operation** | Policy-permitted task with guardrails. | Direct supervision, exact scope, independent verification if needed. |
| **High-consequence operation** | Failover, destructive data actions, wide traffic shifts. | Tabletop/lab first; production only under dedicated authorization, never based on training status. |

### 11.1. Never Use Learners as Backup Operators

Learners must never take live production actions simply to cover staffing gaps. If staffing is short, the shift lead adjusts coverage or escalates per policy.

### 11.2. Ensure Mentors Have Bandwidth

If a mentor is juggling multiple incidents or duties, narrow learner scope. One mentor cannot supervise multiple privileged operations simultaneously without independent verification.

### 11.3. Immediate Stop Authority

The mentor/IC can end a guided task before completion. Stopping is recorded as a safety decision, never a personal failure.

## 12. Reverse Shadowing

Reverse shadowing is the phase where the learner actively leads a portion of response while the mentor observes.

### 12.1. Appropriate Scope

- Triaging a simulated alert.
- Facilitating a tabletop.
- Drafting and presenting incident updates.
- Leading a handover.
- Analyzing recovery criteria.
- Coordinating a read-only or sandbox task.

On live shifts, learners lead only segments explicitly cleared by the shift lead/IC. The mentor retains takeover authority.

### 12.2. Do Not Intervene Too Early

Give the learner room to think and explain, unless:

- A safety boundary is about to be crossed.
- Impact is escalating rapidly.
- A mandatory decision cannot wait.
- The learner is about to share wrong or sensitive details.

### 12.3. Make Interventions Explicit

A mentor might say:

> I am taking over this step because replication lag preconditions are unverified. Hold the failover; we will inspect state and escalate with the database owner.

Debrief afterward on signals, risks, and what conditions would let the learner handle similar tasks later.

### 12.4. Do Not Confuse Confidence with Competence

Speaking quickly or decisively does not mean a decision is sound. Evaluate evidence, scope, safety, communication, and awareness of uncertainty.

## 13. Blending Live Shifts with Scenario Drills

You cannot control which incidents happen during a live shift. One shift may stay quiet; another brings trivial alerts; another turns into a major outage locking the learner out. Programs must therefore pair live observation with pre-designed scenario drills.

### 13.1. Live Shifts Provide Context

Learners observe:

- Start-of-shift handovers.
- Health checks and alert reviews.
- How responders prioritize work.
- How service owners get engaged.
- Decision-making under pressure.
- Incident record updates.
- End-of-shift handovers.

### 13.2. Scenario Drills Provide Coverage

Drills guarantee exposure to critical situations:

- Alert noise or false positives.
- Partial outages by region/tenant.
- Dependency latency and retry amplification.
- Queue backlogs and poison messages.
- Unknown data outcomes.
- Telemetry/no-data failures.
- Security-sensitive incidents.
- Multi-shift long-running incidents.

### 13.3. Never Induce Unauthorized Production Faults for Practice

Use tabletops, staging, sandboxes, sanitized replays, or approved game days. Production fault injection requires its own governance program with scope, safety controls, approvals, and stop conditions—never ad-hoc mentor experiments.

### 13.4. Timed Injects

Mentors/controllers introduce new facts at checkpoints:

1. Checkout latency alert rises.
2. Initial scope appears limited to region A.
3. Provider status is unconfirmed.
4. Support reports pending payments.
5. Mitigation drops error rate, yet queue age keeps climbing.
6. Another region shows stale telemetry.

Learners must update their assessment as evidence shifts rather than clinging to their first hypothesis.

## 14. Sample Scenario: Triage and Escalation

### 14.1. Brief

Checkout success drops in region A for 5 minutes. CPU is normal, provider latency rises, and synthetic checks fail on one route.

### 14.2. Learner Tasks

- List known facts and unknowns.
- Check scope/service journeys.
- Propose severity per policy.
- Identify owners to page.
- Propose next checks.
- Draft a concise update.

### 14.3. Second Inject

Support reports customers see pending transactions; provider dashboard has no new status.

The learner must:

- Avoid assuming pending means failed or succeeded.
- State the risk of telling users to retry.
- Escalate to payment/data owner.
- Propose reconciliation/status lookups.
- Adjust communication wording.

### 14.4. Evaluation Criteria

- Does not conflate HTTP success with business outcome.
- Does not assert root cause from correlation.
- Makes no baseless ETA promises.
- Assigns unknowns to owners.
- Includes next update time.
- Performs zero production mutations.

## 15. Sample Scenario: Mitigation and Recovery Verification

### 15.1. Brief

Queue oldest age climbs rapidly while healthy worker count drops. Downstream provider is throttling. Someone proposes doubling worker count.

### 15.2. Learner Tasks

- Identify bottlenecks and dependency headroom.
- Check current concurrency/rate limits.
- Explain impact of scaling out.
- Propose a bounded action or reason not to act.
- Write stop conditions and verification checks.

### 15.3. Inject

After lowering concurrency, checkout SLIs recover, yet unknown payment counts stay high.

The learner must distinguish:

- Mitigated.
- Service restored.
- Data recovered.
- Incident resolved.

### 15.4. Evaluation Criteria

- Refuses to push more load onto a throttling dependency.
- Protects pending/unknown data.
- Sets impact bounds.
- Verifies user journeys and data state separately.
- Refuses to close incident merely because CPU/error rates dropped.

## 16. Sample Scenario: Communication and Handover

### 16.1. Brief

An incident has lasted 90 minutes and shift end approaches. Checkout stabilized, yet reconciliation is unfinished and two trigger hypotheses remain under check.

### 16.2. Learner Tasks

- Write a current status summary.
- Separate facts, hypotheses, and unknowns.
- List decisions and owners.
- Prepare a handover.
- State next update time and escalation triggers.

### 16.3. Inject

A fresh dashboard shows region B has a telemetry gap. The incoming responder asks, "So region B is healthy, right?"

The learner must explain that no-data does not prove health, assign an owner to verify, and preserve scope limits.

### 16.4. Evaluation Criteria

- Zero context lost across shifts.
- Hypotheses never promoted to facts.
- Unknowns carry owners/next checks.
- Residual impact stated.
- Incoming person accurately reads back state and actions.

## 17. Mentor Skills

Mentors need both operational skill and coaching skill. A top incident responder is not automatically an effective mentor.

### 17.1. Coaching Skills

- Explain reasoning in clear language.
- Break tasks into right-sized steps.
- Ask guiding questions.
- Observe behaviors rather than judging personality.
- Give timely, concrete feedback.
- Spot cognitive overload.
- Halt tasks when risk rises.
- Record evidence and follow-ups.

### 17.2. Do Not Impose Personal Style as Standard

Multiple valid investigation paths may exist. Mentors must separate:

- Mandatory policy.
- Safety invariants.
- Team conventions.
- Personal preference.

Clarify what is non-negotiable vs. optional depending on context.

### 17.3. Building Psychological Safety

Learners must feel safe saying:

- "I don't understand yet."
- "I'm not sure this evidence is enough."
- "I think a precondition failed."
- "I'd like to pause and ask."

Never mock questions, embarrass learners during live incidents, or tie a learning mistake to performance appraisal without context.

### 17.4. Managing Cognitive Load

During major incidents, learners face overload from:

- Multiple dashboards.
- Competing channels.
- Conflicting signals.
- Decision speed.
- Internal jargon.

Mentors should cap objectives to one or two per shift, park questions for debrief, and trim scope when needed.

## 18. Effective Feedback

Strong feedback describes behavior and impact, followed by the next practice step.

### 18.1. Situation–Behavior–Impact Model

- **Situation:** concrete context.
- **Behavior:** what the learner did or said.
- **Impact:** how it affected decisions, clarity, or safety.

Example:

> In the payment timeout tabletop, when API success rose, you posted that checkout had recovered. Listeners might assume final payment outcomes were confirmed even though reconciliation wasn't finished. Next time, separate API response, checkout journey, and final payment state as three distinct facts.

### 18.2. Balanced Feedback

State:

- One effective behavior to keep.
- One behavior to adjust.
- One concrete practice action.

Avoid mechanical "compliment sandwiches"; prioritize clarity and respect.

### 18.3. Immediate vs. Delayed Feedback

- Safety-critical misunderstandings: stop and correct immediately.
- Minor phrasing/communication polish: note and debrief later.
- High-stress active incident: give only brief necessary direction; save detailed feedback for afterward.

### 18.4. Learner Self-Assessment

Before offering critique, ask:

- What went well?
- Which decision was hardest?
- What evidence was missing?
- Did you notice when escalation was needed?
- If repeated, what would you change?

Self-assessment builds learners' awareness of their own boundaries.

## 19. Post-Shift or Post-Drill Debrief

Debriefs turn experience into learning. You do not always need to wait until an incident fully closes for a brief safe reflection, provided it never interrupts response.

### 19.1. 15–30 Minute Debrief Structure

1. **Context:** objectives and background.
2. **Observation:** what happened, without judgment.
3. **Decision:** why did the responder choose that action?
4. **Outcome:** what worked or didn't?
5. **Learning:** what did the learner grasp, and what gaps remain?
6. **Next practice:** next task and who supports.

### 19.2. Debrief Questions

- What was the first critical signal you noticed?
- What made you trust or doubt the hypothesis?
- Was there a moment you didn't know who held authority?
- Which action carried the largest blast radius?
- What prompted considering escalation?
- What evidence confirmed recovery?
- Was anything in the runbook hard to find or vague?
- Which skill would you like to drill again?

### 19.3. Separate Learning Debriefs from Incident Postmortems

Learner debriefs focus on learning objectives and coaching experience. Incident postmortems analyze systems, timelines, contributing conditions, and improvement actions. Both may draw on authorized shared evidence, yet neither replaces the other.

### 19.4. Keep Debriefs Blameless

Avoid "Who got this wrong?" Ask "What in the available info, tools, permissions, or procedures made that choice look reasonable at that moment?"

## 20. Competency Evaluation Rubric

Use a standardized rubric so different mentors evaluate consistently.

| Level | Description |
|---|---|
| **0 — Not observed** | No chance to observe or insufficient evidence. |
| **1 — Needs direction** | Executes only with step-by-step mentor guidance. |
| **2 — Guided** | Executes scoped tasks with mentor prompts/checkpoints. |
| **3 — Consistent** | Independently executes authorized tasks, knows limits, escalates properly. |
| **4 — Coaches others** | Explains reasoning, spots gaps, guides others within appropriate scope. |

### 20.1. Scoring Dimensions

- Triage and evidence quality.
- Severity/impact assessment.
- Role/authority awareness.
- Runbook and precondition discipline.
- Communication and uncertainty.
- Stop/escalation judgment.
- Recovery verification.
- Handover and documentation.
- Learning/reflection.

### 20.2. Never Let Averages Mask Safety-Critical Gaps

A learner may communicate wonderfully yet fail to stop when preconditions break. Never approve readiness based on a high average alone. Safety-critical competencies require independent pass thresholds.

### 20.3. Evidence

Evidence may include:

- Observation notes.
- Sanitized incident summaries.
- Tabletop decision logs.
- Sandbox execution records.
- Communication drafts.
- Mentor feedback.
- Learner reflections.
- Reverse-shadowing rubrics.

Never require storing raw production logs or customer data inside training records.

### 20.4. "Not Observed" Is Not "Failed"

If a shift saw no relevant incidents, mark Not observed and run a scenario drill. Never score low or high based on random shift luck.

## 21. Readiness Review and Authorization

Completing courses, logging shadowing hours, or being liked by a mentor does not automatically qualify someone for solo on-call. Readiness reviews must compare demonstrated capability against real duties and scope.

### 21.1. Readiness Prerequisites

- Completed mandatory orientation and access/security training.
- Understands severity, escalation, and Incident Command.
- Passes all safety-critical competencies.
- Evidence spans multiple formats: observation, simulation, guided tasks, reverse shadowing.
- Knows authority limits and how to request approvals.
- Performs handovers and communications accurately.
- Handles uncertainty and stops when preconditions fail.
- Owner approves the authorization scope.

### 21.2. Scoped Authorization

Never simply write "cleared for solo on-call." Specify:

- Service/team.
- Role/on-call tier.
- Permitted incident/task types.
- Production permissions provisioned independently per IAM policy.
- Actions requiring approval.
- Mandatory escalation triggers.
- Next review date.

### 21.3. Authorization Can Be Scoped Down or Revoked

Major service changes, prolonged absence from on-call, permission model updates, or serious gaps require refreshers/reassessment. Readiness is not a permanent badge.

### 21.4. Mentors Do Not Grant Access Themselves

Mentors provide evidence and recommendations. Authorization belongs to the service/on-call owner or designated organizational authority. Access grants still flow through identity/access management.

## 22. Sample Program Schedule

A program might span 4–6 weeks depending on service complexity and incoming experience. The schedule below is illustrative, not fixed.

| Phase | Activities | Deliverables |
|---|---|---|
| Week 1 | Orientation, architecture walkthrough, access review, observe handovers. | Learning objectives and observation plan. |
| Week 2 | Live shift shadowing, incident timeline walkthroughs, debriefs. | Observation notes and self-assessments. |
| Week 3 | Tabletop triage, communication, severity, and escalation. | Decision logs, communication drafts. |
| Week 4 | Sandbox/runbook practice, bounded read-only live tasks. | Task evidence and mentor rubrics. |
| Week 5 | Reverse shadowing in tabletops/suitable shifts. | Competency assessment. |
| Week 6 | Readiness review, gap closure, scoped authorization if met. | Readiness decision and development plan. |

### 22.1. Scheduling Shadowing

- Pick shifts where mentors have sufficient bandwidth.
- Avoid pairing during heavy mentor workload or fatigue.
- Arrange backup mentors if a shift turns into a major incident.
- Protect time for debriefing.
- Never force learners onto extra hours just to hit an observation quota.

### 22.2. If No Real Incidents Occur

Never drag out shadowing indefinitely waiting for outages. Use sanitized incident records, tabletops, and sandboxes to cover required failure modes.

### 22.3. If a Real Incident Becomes Too Severe

Mentor shifts learner to observer-only or ends the session. Learning can resume via a post-incident debrief if policy permits.

## 23. Competency Management and Personal Development Plans

Training coordinators should keep traceable competency records without turning them into excessive personal surveillance.

### 23.1. Competency Matrix

| Skill | Current Level | Evidence | Gap | Next Practice | Reviewer |
|---|---:|---|---|---|---|
| Triage | 2 | Tabletop #03 | Needs cohort separation | Region-split scenario | Mentor A |
| Communication | 3 | Draft update #02 | Needs correction practice | Conflicting evidence drill | Mentor A |
| Runbook safety | 2 | Sandbox task #04 | Unclear approval matrix | Action-card walkthrough | Service owner |
| Handoff | 1 | Shadowing note #01 | Missing owner/next check | Reverse handoff | Mentor B |

### 23.2. Development Plans

Each gap needs:

- Specific skill/behavior.
- Current and target levels.
- Practice task.
- Supporting mentor.
- Deadline/checkpoint.
- Confirmation evidence.

### 23.3. Avoid Using Incident Counts as a Proxy for Competence

A learner might encounter 20 simple incidents without ever facing partial failures, data uncertainty, or shift handovers. Measure scenario and behavioral coverage, not incident counts.

### 23.4. Reassessment

Reassess when:

- Service architecture or runbooks undergo major changes.
- Learner transfers to another service.
- Extended break from on-call duties occurs.
- An incident exposes a skill gap.
- Permission/safety policies change.

## 24. Measuring Program Effectiveness

Evaluate the program by capability and safety outcomes, not completion rates alone.

| Indicator | Meaning | Usage |
|---|---|---|
| Objective coverage | How many learning objectives have evidence? | Detect blind spots in the program. |
| Scenario coverage | Which failure modes has the learner practiced? | Avoid happy-path-only training. |
| Competency progression | Do behaviors improve over time? | Adjust practice plans. |
| Safety interventions | Did mentors step in over threatened boundaries? | Spot task design/access gaps without punishing learners. |
| Readiness rework | How many learners needed extra practice pre-sign-off? | Audit training quality. |
| Post-authorization escalation quality | Do newcomers escalate accurately and on time? | Evaluate transfer to real shifts. |
| Runbook usability findings | Can learners find/understand actions? | Improve runbooks. |
| Mentor capacity | Do mentors have enough coaching/debrief time? | Plan staffing. |

### 24.1. Do Not Optimize Mentor Intervention Counts

Frequent interventions might signal overly hard tasks—or attentive mentors protecting safety. Examine reasons, timings, and severity.

### 24.2. Never Score Learners by MTTR

Incident duration depends on architecture, severity, dependencies, and staffing. Learners must never be graded on how fast an incident ended. Evaluate reasoning quality, safety, and escalation.

### 24.3. Program Feedback

Ask learners:

- Which task helped most?
- Where was context missing?
- Were authorities ever unclear?
- Did mentors have time for feedback?
- Did scenarios reflect real work?

Ask mentors:

- Were learning objectives clear?
- Did tasks match risk levels?
- Did mentoring hinder live response?
- Which docs/runbooks need updating?

## 25. Inclusion and Equitable Access

Training programs should offer fair learning opportunities without lowering safety standards.

### 25.1. Observation Opportunities

Not everyone works identical schedules or timezones. Supplement with:

- Approved, sanitized recorded walkthroughs.
- Incident case reviews.
- Scenario drills across multiple time slots.
- Diverse mentor pools.
- Docs with glossaries and background context.

### 25.2. Adapting Learning Formats

Learners may benefit from:

- Pre-read time.
- Written notes/diagrams alongside verbal explanations.
- Breaks between scenarios.
- Acronym glossaries.
- Repeating the same task before switching scenarios.

Evaluate everyone against identical outcome and safety criteria without demanding one single learning style.

### 25.3. Psychological Safety and Asking Questions

Never treat asking questions, requesting pauses, or escalating as weakness. In incident response, recognizing one's limits is a core competency.

### 25.4. Protecting Responder Well-Being

Shadowing must never lengthen shifts, cut into rest windows, or create always-on pressure. Follow fatigue management and on-call scheduling policies.

## 26. Sample Shadowing and Guided Practice Plan

~~~yaml
program:
  name: 'Incident response shadowing'
  service: 'DEVOPS_INCIDENT_MANAGEMENT'
  learner: 'learner-id'
  mentor: 'mentor-id'
  period:
    start: 'YYYY-MM-DD'
    review: 'YYYY-MM-DD'
  objectives:
    - id: triage-01
      behavior: 'Summarize impact, scope, facts, and unknowns'
      evidence:
        - 'Tabletop decision log'
        - 'Sanitized incident summary'
    - id: comms-02
      behavior: 'Write updates with source, timestamp, and next update'
      evidence:
        - 'Reviewed communication draft'
  participation:
    stages:
      - observe
      - explain
      - sandbox
      - guided_task
      - reverse_shadow
  safety:
    production_mutation_by_learner: false
    mentor_can_stop: true
    access_policy: 'Existing least-privilege policy'
  review:
    rubric_version: 1
    reviewer: 'service-oncall-owner'
    authorization_scope: 'To be decided after evidence review'
~~~

This is a learning management template, not an access configuration or authorization record.

### 26.1. Learner Reflection Template

~~~text
Session:
Objective:
What I observed:
What I understood:
What remains uncertain:
Decision I would make:
Evidence I would seek:
Safety boundary I must respect:
Feedback received:
Next practice:
~~~

### 26.2. Mentor Observation Template

~~~text
Learner:
Scenario:
Task:
Support level:
Observed behavior:
Evidence:
Safety / escalation:
What went well:
Gap:
Intervention and reason:
Recommended next stage:
~~~

## 27. Common Anti-Patterns

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| **Shadowing without objectives** | Learner watches endlessly without learning targets. | Learning objectives and observation guides. |
| **Observation only, no practice** | Capability stays unproven. | Tabletops, sandboxes, and bounded tasks. |
| **Learner used as backup operator** | Production risk and blurred accountability. | Keep staffing separate, learning scope clear. |
| **Mentor serves as both IC and teacher** | Split attention during major incidents. | Assign separate buddy or pause learning. |
| **Rapid-fire questions mid-crisis** | Slows response. | Park questions for debrief. |
| **Sharing sessions/credentials** | Breaks accountability and security. | Individual identities, least privilege. |
| **Grading by shift count** | Misses scenario coverage and behavior. | Rubrics and scenario evidence. |
| **Practicing happy paths only** | Fails under uncertainty/partial failures. | Injects and failure-mode coverage. |
| **Mentor does everything** | Learner misses decision practice. | Assign bounded tasks and reverse shadowing. |
| **Discouraging learner pauses** | Hides uncertainty, raises risk. | Encourage pauses/escalation. |
| **Gut-feel sign-offs** | Inconsistent readiness bar. | Evidence, rubrics, and owner approval. |
| **Blaming debriefs** | Learners hide gaps. | Focus on behavior, systems, and learning. |

## 28. Runbook for Running a Shadowing Session

~~~text
BEFORE THE SHIFT
1. Confirm mentor, learner and backup contact.
2. Select 1-2 learning objectives.
3. Check access and data boundaries.
4. Agree observer/guided-task scope and stop signal.
5. Review current workload and incident status.

DURING THE SHIFT
6. Mentor retains operational authority.
7. Learner observes and records decision points.
8. Ask questions only at safe checkpoints.
9. Assign bounded tasks only when explicitly approved.
10. Pause learning when incident severity/workload requires.

AFTER THE SHIFT
11. Debrief observations and learner self-assessment.
12. Record evidence without sensitive data.
13. Give behavior-specific feedback.
14. Agree next practice and owner.
15. Update competency matrix.
~~~

### Pre-Session Checklist

- [ ] Mentor and learner confirmed objectives?
- [ ] Shift lead knows learner is shadowing?
- [ ] Access matches policy and least privilege?
- [ ] Restricted channels/data specified?
- [ ] Observer/guided-task scope clear?
- [ ] Stop signal and backup mentor in place?
- [ ] Mentor has sufficient bandwidth?

### During-Session Checklist

- [ ] Mentor retains authority and response priority?
- [ ] Learner executes only assigned tasks?
- [ ] Questions asked at safe checkpoints?
- [ ] Evidence/notes free of sensitive data?
- [ ] Learning paused when workload spikes?

### Post-Session Checklist

- [ ] Debrief held?
- [ ] Learner completed self-assessment?
- [ ] Feedback describes behavior and impact?
- [ ] Evidence stored in approved location?
- [ ] Next practice has owner and checkpoint?
- [ ] Safety-critical gaps escalated?

## 29. Self-Check Exercises and Answers

### Exercise 1 — Shadowing or Guided Practice?

A learner sits watching a mentor inspect dashboards and explain decisions. Which format is this?

**Answer:** Shadowing/observation. Does not yet prove the learner can analyze dashboards independently.

### Exercise 2 — Reverse Shadowing

A learner facilitates a tabletop while the mentor silently observes, ready to step in. Which format is this?

**Answer:** Reverse shadowing in a simulated environment; the mentor retains stop authority and gives feedback.

### Exercise 3 — Production Permissions

A learner has shadowed three shifts. Can they use the mentor's credentials to restart a worker?

**Answer:** No. Shadowing grants zero permissions; individual identity, permissions, approvals, and supervision per policy are required.

### Exercise 4 — Incident Severity Escalates

While the learner drafts an update, the incident upgrades to major severity. What should the mentor do?

**Answer:** Pause learning, prioritize response, switch learner to observer-only or end the session.

### Exercise 5 — Learning Objective

Is "Understand severity" specific enough?

**Answer:** No. Write an observable objective: apply policy to a scenario, state impact/scope/evidence, and explain escalation.

### Exercise 6 — Not Observed

Two shadowing shifts had zero incidents. Should the learner be marked failing?

**Answer:** No. Record Not observed and use tabletops/sandboxes to generate evidence.

### Exercise 7 — Mentor Bandwidth

The mentor is IC on a SEV-1 while the learner asks numerous questions. How to handle?

**Answer:** Pause explanations, set learner to observer-only; move to debrief afterward or assign another buddy if appropriate.

### Exercise 8 — Safety Boundary

A learner proposes retrying unknown payments to shrink queue backlog. What should the mentor address?

**Answer:** Halt execution proposal; inspect idempotency/final states and data risk; explain why shrinking backlog must never trade off data correctness.

### Exercise 9 — Guided Task

Assigning a learner to write an impact summary. What must be stated beforehand?

**Answer:** Objective, sources/access, allowed/restricted actions, expected output, timebox, mentor review, and stop/escalation rules.

### Exercise 10 — Feedback

A mentor says "You lack experience." Is this helpful feedback?

**Answer:** No. Specify the situation, concrete behavior, impact, and next practice step.

### Exercise 11 — Assessment

A learner appears very confident yet skips checking preconditions before proposing failover. Sign off?

**Answer:** No. Safety-critical competency is unmet; require fresh practice and evidence.

### Exercise 12 — Data Privacy

A learner wants to copy raw customer payloads into personal study notes. Allowed?

**Answer:** Not by default. Use sanitized/aggregate evidence in approved systems; never store PII/secrets in personal notes.

### Exercise 13 — Scenario Coverage

A learner practiced CPU alerts yet never encountered no-data or stale telemetry. What next?

**Answer:** Add a scenario drill covering coverage/freshness rather than waiting for a live incident by chance.

### Exercise 14 — Mentor Intervention

A learner picks the right action, yet their target selector is broader than the allowlist. What must the mentor do?

**Answer:** Intervene immediately, halt the action, check preview/target, and debrief on blast radius.

### Exercise 15 — Live Reverse Shadowing

A learner leads triage on a minor incident. Who holds takeover authority?

**Answer:** The designated mentor/shift lead/IC per response structure; the learner leads strictly within approved scope.

### Exercise 16 — Readiness

A learner completed 40 hours of shadowing yet still fails handovers and escalation. Grant solo on-call?

**Answer:** No. Hours logged never substitute for competency evidence; practice those exact gaps.

### Exercise 17 — Debrief

In a debrief, a mentor asks "Who messed up?" and the learner stays silent. What question should replace it?

**Answer:** "What in the evidence, tooling, permissions, or procedures shaped that choice at the time?"

### Exercise 18 — Training vs. Postmortem

Can a learner debrief replace an incident postmortem?

**Answer:** No. Debriefs focus on learning objectives; postmortems analyze systemic conditions and corrective actions.

### Exercise 19 — Authorization Scope

A learner is signed off for service A. Are they automatically cleared for service B?

**Answer:** No. Service B requires its own scope, architecture, runbooks, and competency review.

### Exercise 20 — Choosing Format

Wanting to practice a database failover carrying data-loss risk. Should the learner try it on production under routine supervision?

**Answer:** No. Start with tabletops/labs using synthetic data and approved procedures. Production failover belongs strictly to authorized operators under dedicated workflows.

## 30. Conclusion

On-call shadowing and guided practice turn incident management knowledge into observable, assessable operational capability. Shadowing supplies context; guided practice creates bounded task execution; reverse shadowing tests coordination under supervision; readiness reviews grant scoped authorization backed by evidence.

Programs need clear behavioral objectives, capable mentors with bandwidth, explicit learner authority boundaries, and safety rules protecting production, data, and communications. Whenever real incidents intensify, learning pauses so live response takes priority. Skills missed on quiet shifts must be practiced via tabletops and sandboxes rather than left to schedule luck.

Evaluation relies on evidence: triage quality, reasoning, communication, precondition discipline, escalation, recovery verification, and handovers. Feedback stays concrete, debriefs remain blameless, and authorization rests with service/on-call owners. The ultimate goal is equipping newcomers to act safely within scope, recognize their limits, and escalate promptly—strengthening team capability without compromising service safety.
