# Analyzing Why Decisions Made Sense Given Information Available Then

## Learning Outcomes

After completing this lesson, learners can:

- Explain the principle of analyzing decisions in the context of decision time (local rationality), rather than judging participants solely by post-incident outcomes.
- Reconstruct a decision timeline and separate information that was actually available, accessible, observed, and discovered only later.
- Distinguish facts, assumptions, estimates, hypotheses, unknowns, and hindsight knowledge.
- Identify hindsight bias, outcome bias, confirmation bias, and cognitive biases that can distort postmortems.
- Analyze goals, time pressure, authority limits, tools, processes, workload, dependencies, and trade-offs faced by decision-makers.
- Evaluate options actually feasible at the time, rather than proposing ideal options known only after full data exists.
- Separate decision process quality from lucky or unlucky outcomes.
- Conduct blameless interviews, ask open questions, and preserve evidence before drawing conclusions.
- Identify system conditions making a decision seem reasonable, hard to avoid, or likely.
- Recognize when decisions lacked sufficient basis, exceeded authority, or deliberately bypassed controls without speculating about motives.
- Translate findings into improvements to signals, runbooks, authority, interfaces, staffing, automation, and guardrails.
- Write reasoned decision reviews/postmortems with confidence levels, action owners, and retest evidence.

This lesson belongs to the **Post-Incident Analysis** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from **detection, impact classification, Incident Command organization, investigation, mitigation, and recovery verification** to **emergency communication, blameless postmortems, runbook improvements, and response drills**. This lesson focuses on understanding decisions in their real context: what participants saw, knew, were constrained by, and tried to protect when they had to act.

> **Principle:** Evaluate a decision using the information, tools, authority, time, and options genuinely available when the decision was made. Never use post-incident knowledge to assume on-call knew it beforehand. Fair analysis does not automatically declare every decision right; it means basing conclusions on evidence and context while pinpointing system conditions needing change.

## 1. Why Analyze Decisions in Context?

After an incident ends, teams typically possess far more information than responders did during the event:

- Logs have been aggregated across systems.
- Providers have published root causes or timelines.
- New tests have distinguished competing hypotheses.
- Data teams have reconciled transactions and recovery points.
- Missed alerts have been uncovered.
- Earlier events have been recognized as relevant.
- Specialists have had time to read source code, traces, and configs.

This information is invaluable for learning, yet easily produces wrong conclusions if used to judge earlier choices as though everyone knew it immediately.

For example, after a regional failover, a team might learn the replica was missing some commits. Yet at decision time, replication lag metrics may have been stale, the source region unresponsive, and RTO under threat. Useful questions are not just "why did they fail over with an incomplete replica?", but also:

- Which metrics could they observe?
- When were those metrics last updated?
- Did they know whether source could still accept writes?
- Did procedures define who accepts RPO exposure?
- Were safer options viable in the remaining time?
- Were those options clearly presented to the decision authority?

The goal is to understand mechanisms shaping decisions, identify conditions influencing behavior, and improve systems for better future decisions.

## 2. Local Rationality: Decisions Making Sense in the Moment

**Local rationality** is the approach of examining why an action or decision made sense to the actor, given their goals, information, and constraints at that moment.

Analysis should reconstruct:

- What goal was the person trying to achieve?
- How did they think the situation was unfolding?
- Which signals did they receive, and were those signals trustworthy?
- What did they believe, and what remained unknown?
- Which options did they recognize and have capacity to execute?
- What time, authority, tool, or coordination pressures applied?
- What consequences did they anticipate for each option?
- Did they receive feedback fast enough to adjust?

Local rationality does not claim every decision was optimal or unavoidable. It keeps analysts from jumping straight from a bad outcome to judgments about an individual's competence, attitude, or motives without understanding working conditions.

### 2.1. Short Example

A responder restarts a service after seeing health checks fail.

Judging by outcome alone, restarting may drop in-flight requests. Yet context might show:

- Current runbook instructs restarting when a specific metric crosses a threshold.
- Dashboards do not display active requests or drain status.
- On-call is receiving alerts from multiple services.
- Responder lacks permissions to inspect deeper telemetry.
- No verified drain command exists.

Analysis must check whether the responder followed the runbook, whether the runbook was safe, and whether tools displayed needed state. If the responder saw clear warnings yet deliberately bypassed a safety gate, that too is evidence to document and analyze separately.

## 3. Separating Outcomes from Decision Quality

A good outcome does not automatically prove a good decision; a bad outcome does not automatically prove a wrong decision.

| Decision Process | Outcome | How to Read |
|---|---|---|
| Grounded in evidence, proper authority, proportional risk | Good | Both decision and outcome were favorable |
| Grounded in evidence, proper authority, proportional risk | Bad | May be an unlucky outcome under uncertainty; learn from the system |
| Lacked evidence, bypassed gate, or exceeded authority | Good | Good outcome may be luck; do not use it to validate the process |
| Lacked evidence, bypassed gate, or exceeded authority | Bad | Analyze behavior, controls, and system conditions |

Process analysis checks more than whether decision-makers followed documentation. It checks whether docs were accurate, accessible, usable in that situation, and consistent with other requirements.

### 3.1. Outcome Bias

Outcome bias occurs when evaluators judge earlier decision quality by the final result. If failover caused data loss, a team might conclude failover was wrong without considering that waiting could have brought down the whole service or breached RTO.

### 3.2. Hindsight Bias

Hindsight bias is the tendency, once outcomes are known, to feel those outcomes should have been obvious beforehand. An ambiguous signal looks "clear" once the analyst already knows the final chain of events.

### 3.3. Confirmation Bias

Confirmation bias leads investigators to seek evidence confirming their first hypothesis while overlooking refuting evidence. To reduce bias, document supporting evidence, refuting evidence, and distinguishing tests.

## 4. Four Information Layers to Separate

Never collapse everything discovered post-incident into a single timeline.

| Layer | Definition | Example |
|---|---|---|
| **Available** | Information existed somewhere in the system or org then | Metric was emitted, yet lived only on a different dashboard |
| **Accessible** | Person/team could access it with actual permissions and tools | On-call could view dashboards, yet lacked raw log access |
| **Observed/known** | Information was actually seen by or communicated to decision-makers | Alert acknowledged, technical lead read it on bridge |
| **Discovered later** | Information found or confirmed only afterward | Trace recovered from archive post-incident |

Information existing does not mean on-call could see it. Accessible information does not mean on-call saw it. And information discovered later must never be projected backward into decision-makers' awareness.

### 4.1. Information Reconstruction Table

| Time | Information | Layer | Source | Who Could See It? | Did Decision-Maker Know? |
|---|---|---|---|---|---|
| 09:02 | External synthetic returned 5xx | Observed | Probe | IC, SRE | Yes |
| 09:04 | DB lag 40 seconds | Available, not yet accessible | Data Dashboard | DBA | Unclear |
| 09:07 | Provider investigating regional network | Observed | Status page | IC/bridge | Yes |
| 09:12 | Source still had writer connections | Discovered later | Audit log | Data team post-incident | No |
| 09:18 | 12 minutes left on RTO | Observed | Service policy | IC/owner | Yes |

This table stops the team from using later evidence to evaluate prior awareness.

## 5. Building a Decision Timeline, Not Just an Event Timeline

An event timeline records what happened. A decision timeline records at each decision point:

- Which question needed answering?
- Who held responsibility?
- What information was available?
- Which goals and constraints governed?
- Which options were considered?
- When was the decision made or deferred?
- What feedback followed the action?
- What conditions prompted changing course?

An incident may contain many minor decisions. Focus on decision points materially affecting blast radius, data integrity, security, recovery time, or communications.

### 5.1. Sample Decision Timeline

| Time UTC | Decision Point | Known Information Then | Unknowns | Choice / Action | Authority | Feedback |
|---|---|---|---|---|---|---|
| 09:10 | Halt rollout? | Errors rose post-deploy | Error scope unclear | Halt rollout | Release owner | Errors stopped spreading |
| 09:22 | Fail over? | Source region unstable | Recovery point uncertain | Wait 5 min for Data evidence | IC/Data authority | Got additional replication data |
| 09:30 | Enable degraded mode? | Read path still working | Queue backlog growing | Temporarily read-only | Business owner | Write errors dropped |

Timestamps require time zones and sources. If system clocks diverge, note uncertainty instead of assuming exact alignment.

## 6. Factors Shaping Decisions

Incident decisions are typically shaped by multiple concurrent conditions.

### 6.1. Goals and Priorities

- Protect users or preserve availability?
- Protect data integrity or preserve write capability?
- Meet which RTO, RPO, SLO, or contractual obligation?
- Which functions take precedence?
- Which safety, security, or legal duties apply?

If priorities conflict or remain undefined, responders must improvise under pressure. This may indicate a governance gap.

### 6.2. Information Quality

- Were signals delayed, missing, or conflicting?
- Were metrics stale or sampled?
- Did alerts describe actual user impact?
- Did dashboards depend on the failing system itself?
- Did information providers state confidence and limitations?

### 6.3. Time and Workload

- How much RTO remained?
- How many concurrent incidents existed?
- Was one person wearing too many hats?
- Was there time to verify before acting?
- Were shift length, rest, or fatigue factors involved?

### 6.4. Authority and Responsibility

- Did on-call have permission to execute?
- Who held authority to accept data/security/business risk?
- Were deputies/authorities reachable off-hours?
- Was the approval path clear and responsive?
- Did operators fear judgment for escalating or halting actions?

### 6.5. Tools and Processes

- Were runbooks available, current, and relevant?
- Were they accessible during the outage?
- Did tools show preconditions and stop conditions?
- Was automation idempotent and reporting true state?
- Were rollback or forward-recovery paths available?

### 6.6. Coordination and Dependencies

- Did workstreams share a common operational picture?
- Was critical info trapped in one team or private channel?
- Did owners acknowledge?
- Did shared dependencies have clear owners?
- Did vendors/providers give reliable ETAs or evidence?

Do not blame every decision on "pressure." Pinpoint which pressure existed, when it appeared, and how it altered options.

## 7. Analyzing Options Actually Available

A crucial question is: **with the information and resources available then, what options could the decision-maker actually pick?**

Never evaluate against an ideal option proposed only after:

- More logs or traces arrived.
- Root cause was identified.
- Architects or specialists joined.
- Access permissions were restored.
- Time existed to test multiple approaches.
- Data could be rebuilt from backups.

For each option, document:

- Was it known at the time?
- Could it be executed with existing permissions/tools?
- How long would preparation and verification take?
- Were any preconditions unmet?
- What risks or side effects were known?
- Was it reversible?
- Who had authority to approve?
- Would waiting for more evidence increase impact?

### 7.1. Avoid Imaginary Options

If reviewers suggest "they should have shifted to region C," verify whether region C had replication, capacity, access, certificates, and runbooks ready at that moment. If not, that is a post-incident design improvement, not a viable option within the decision window.

## 8. Distinguishing Decision Quality from Compliance

A decision can comply with a runbook yet produce a bad outcome if the runbook is flawed. Conversely, an off-runbook action may occur because procedures did not cover the scenario; examine why the exception was chosen and who authorized it.

Evaluate at least four questions:

1. **Policy fit:** Which process/standard was in effect then?
2. **Practical fit:** Could the process actually be applied in the real situation?
3. **Authority:** Did the actor hold permissions and necessary approvals?
4. **Decision reasoning:** Were facts, trade-offs, and risks weighed proportionally?

Do not treat non-compliance with docs as sufficient proof of negligence. Check whether docs conflicted, were outdated, unreachable, or unowned.

## 9. Common Biases Distorting Analysis

| Bias | Signs in Postmortem | How to Mitigate |
|---|---|---|
| Hindsight bias | "Clearly they should have known" | Reconstruct info by timestamp |
| Outcome bias | Decisions graded solely by results | Evaluate process and outcome separately |
| Confirmation bias | Citing only evidence supporting root cause | Record counter-evidence |
| Fundamental attribution error | Blaming individual traits/competence | Examine tools, workload, authority, incentives |
| Availability bias | Picking salient events as main cause | Check timelines and baseline data |
| Anchoring | Sticking to the first hypothesis | Require at least one alternative hypothesis |
| Recency bias | Overweighting the final event | Examine chains of conditions and antecedents |
| Survivorship bias | Inspecting only healthy services/regions | Inspect cohorts lacking telemetry or reporting |
| Authority bias | Senior opinions treated as facts | Require evidence and confidence |
| Normalization of deviance | Repeated bypasses viewed as normal | Review exception history and operational pressures |

## 10. Analyzing Actions and Context, Not Speculating Motives

Avoid statements like:

- "Responder was careless."
- "Team didn't care about data."
- "IC was indecisive."
- "DBA was too conservative."
- "Operator acted unilaterally."
- "They must have known that was dangerous."

Replace with verifiable questions:

- Which runbook was used?
- Which check was skipped and why?
- Which alerts did the operator see?
- Were there conflicting deadlines or instructions?
- Were permissions/approval paths clear?
- Was there precedent for similar accepted actions?
- Was the action reviewed or monitored?
- What led the actor to believe the option was safe?

If evidence shows deliberate bypassing of a safety control or falsifying information, record exact actions, rules, awareness, and authority. Never infer motives from outcomes.

## 11. Interviewing Incident Participants

Interviews aim to reconstruct context and learn, not extract confessions. Hold them once participants have rested and can view a draft timeline.

### 11.1. Opening the Interview

Explain:

- Goal is understanding the system and decisions in context.
- Participants are not expected to declare a root cause.
- Facts, memory, and interpretation will be separated.
- Saying "I don't remember" or "I don't know" is acceptable.
- Sensitive information is handled per policy.
- If separate HR/legal investigations apply, boundaries and rights must be explained clearly.

### 11.2. Open-Ended Questions

- What were you trying to achieve at that moment?
- What drew your attention to this issue?
- What information did you see on screen or hear on the bridge?
- What did you believe was happening at that time?
- What remained unclear?
- Which options were considered?
- What made the chosen option seem suitable?
- Were there limits on time, access, or support?
- What did you expect to happen after the action?
- What feedback changed your assessment?
- What information did you need yet couldn't retrieve?
- Did runbooks or tools guide differently from reality?

### 11.3. Questions to Avoid

- "Why didn't you do the obvious thing?"
- "Who made this mistake?"
- "Did you know that action would cause an outage?"
- "Why didn't you call the architect immediately?"
- "Who gave you permission to do that?"

You may ask about procedures, authority, and awareness using neutral phrasing: "Which approval path was known then, and who did you try to reach?"

## 12. Separating Memory, Evidence, and Interpretation

Post-incident interviews can be affected by elapsed time, stress, and new information. Record separately:

- **Memory:** what participants remember seeing or doing.
- **Artifact:** logs, messages, tickets, command outputs, alerts, and configs.
- **Interpretation:** how participants understood the info then.
- **Retrospective knowledge:** what they learned only after the incident ended.

If memory differs from logs, do not automatically assume the participant is wrong. Clocks may skew, logs may be missing, alerts may traverse multiple channels, or they accurately recall their direct slice. Cross-check and record confidence.

## 13. Gathering Evidence and Preserving Timelines

Evidence sources may include:

- Incident bridge transcripts/recordings per policy.
- Alert, notification, and ACK timestamps.
- Logs, metrics, traces, and synthetic results.
- Change/deployment records and artifact digests.
- Runbook versions active at that time.
- Tickets, approvals, and decision logs.
- Provider status/support updates.
- Handover notes and on-call schedules.
- Access/audit events.
- Feature flags, configs, and runtime state.

Preserve evidence under retention, privacy, and security policies. Never copy unnecessary secrets, tokens, PII, or customer payloads into postmortems. Reference access-controlled repositories for restricted evidence.

### 13.1. Checking Evidence Reliability

- Are timestamps synchronized?
- Do logs have ingest lag or sampling?
- Were alerts routed to the right people?
- Do dashboards display live or cached data?
- Is the source independent of the failure domain?
- Are there data gaps during key windows?
- Could a record have been edited post-event?

Never turn missing logs into proof that an action did not occur.

## 14. Reconstructing Goals and Decision-Maker Trade-Offs

Each decision point should have a "decision snapshot":

| Component | Question |
|---|---|
| Goal | What was the decision-maker trying to protect? |
| Situation model | What did they believe the situation was? |
| Evidence | What information had they seen? |
| Uncertainty | What was unknown or open to multiple readings? |
| Constraints | Which time, authority, tool, staffing, and policy limits applied? |
| Options | Which options were genuinely viable? |
| Trade-off | What impacts could each option trigger? |
| Authority | Who held authority to decide/accept risk? |
| Expected result | What did they expect to happen? |
| Feedback | What feedback arrived and when? |

Do not demand participants held a perfect mental model. Understand the model they used and check whether the system helped them update it.

## 15. Evaluating Decisions Under Missing Information

Incomplete information is normal during incidents. Distinguish:

- **Known unknown:** team knows a specific fact is missing.
- **Unknown unknown:** team does not yet know a factor exists.
- **Conflicting evidence:** two sources disagree.
- **Stale evidence:** data no longer represents current state.
- **Inaccessible evidence:** data exists, yet responders lack access/tools.
- **Delayed feedback:** action results appear only after a lag.

Evaluate decision-makers on how they managed uncertainty: did they state unknowns, set time-boxes, pick safe probes, escalate when needed, and avoid overclaiming?

## 16. When a Decision Looked Reasonable Yet Had a Bad Outcome

This is the most critical case for avoiding outcome bias.

Analysis steps:

1. Identify the decision point and outcome.
2. Freeze perspective at decision time.
3. List evidence actually observed.
4. Reconstruct goals, assumptions, and constraints.
5. List options viable then.
6. Compare risks perceptible to the decision-maker.
7. Check authority and policy.
8. Check whether feedback arrived fast enough.
9. Assess whether the decision was reasonable against standards active then.
10. Identify which system conditions must change.

A bad outcome can still uncover gaps to fix: e.g., a sound decision process paired with slow telemetry, unclear policy tolerances, or unverified fallbacks.

## 17. When a Good Outcome Masks Flawed Decisions

Good outcomes can conceal fragile processes:

- Operator skipped approval, yet the change succeeded by luck.
- Replica was unfenced, yet source happened to stop writing.
- Shared credentials went uncompromised this time.
- Rollback worked despite unverified artifact provenance.
- On-call called the wrong authority, who still gave good guidance.

Never use a lucky outcome to normalize bypassing authority or safety gates. Analyze conditions that could cause severe harm next time and fix processes/guardrails.

## 18. Role of Runbooks and Policies in Decision Reviews

Runbooks are part of context, not automatic answers for every situation.

Check:

- Which version was active?
- Could on-call access it?
- Were steps clear with sufficient preconditions?
- Did the runbook reflect current topology?
- Did any step conflict with policy or service objectives?
- Were stop conditions and rollbacks included?
- Who owned the doc and when was it last tested?
- Did training/drills prove on-call could execute it?

If a responder followed a runbook and caused errors, actions may include fixing the runbook, technical validation, and training—not just telling individuals to "be more careful."

## 19. Analyzing Authority, Escalation, and Decision Latency

Decisions can stall or err due to unclear authority:

- IC doesn't know who can accept RPO exposure.
- Security authority lacks an after-hours deputy.
- Business owner isn't paged onto the bridge.
- Change approval requires a tool currently experiencing an outage.
- On-call has technical permissions, yet lacks authority to accept business impact.
- Multiple authorities weigh in while no one takes final ownership.

Measure elapsed time from question emergence to decision owner, approval, and action. Separate waiting-for-authority time from technical analysis time. Do not blame all delay on the IC if escalation paths lack coverage or delegation.

## 20. Pressure, Fatigue, and Cognitive Load

Humans decide under finite limits. Examine:

- Continuous on-call hours and wake-up counts.
- Multiple concurrent alerts/incidents.
- Number of chat channels, dashboards, and tickets monitored.
- Interruptions and incomplete handovers.
- IC doubling as operator/technical lead.
- Pressure from business deadlines or executive attention.
- Fear of judgment for escalating or halting actions.
- Familiarity with the service and runbook.

Do not use fatigue as a catch-all excuse. Document specific facts and examine whether staffing, relief, role separation, or escalation design can be improved.

## 21. Analyzing Decision-Support Interfaces and Tools

Tools shape what operators perceive:

- Dashboards show only aggregates, masking a single tenant.
- Alerts say "critical" without naming business impact.
- UI shows operation timeout even when backend succeeded.
- Multi-step runbooks omit preconditions.
- Consoles make selecting the wrong region/account easy.
- Automation hides idempotency status.
- Approval systems omit deputies or escalation paths.
- Metrics lag without displaying freshness.

Ask: "What did the interface make easy or hard to see?" rather than only "which button did the user click?"

## 22. Analyzing Coordination and Shared Situation Awareness

An individual may decide soundly within their workstream yet lack vital facts from another team.

Check:

- Did workstreams share one incident timeline?
- Was an owner consolidating status?
- Were decision logs read back?
- Did technical leads state uncertainties clearly?
- Did business owners know side effects?
- Were Data/Security authorities engaged before decision gates?
- Did handovers transfer sufficient context?
- Was vital info buried in a DM unseen by the IC?

Do not conclude "team failed to coordinate" without identifying which info went unshared, through which channel, and under what conditions.

## 23. Analyzing Vendor/Provider and External Information

In cloud/SaaS incidents, providers may update status slowly or describe scope differently from a tenant's reality.

Record:

- When and where provider status updates appeared.
- Whether internal staff could access them.
- Whether ETAs were confirmed, estimated, or absent.
- Whether provider support answered for the specific tenant/service.
- Whether independent internal telemetry corroborated.
- Whether internal decisions relied on promises or observed evidence.
- What was known at decision time versus confirmed by the provider afterward.

Never judge decisions using a provider postmortem that internal teams could not access during the incident.

## 24. Counterfactuals: What Could Have Changed the Decision?

Counterfactuals help pinpoint system changes that prevent recurrence.

Good questions:

- If alerts showed freshness indicators, could responders have spotted stale dashboards sooner?
- If the authority tree had a deputy, would decision latency have dropped?
- If runbooks had a fencing gate, would promotion have paused until source writer state was verified?
- If synthetics tested business transactions, would impact have surfaced earlier?
- If a relief IC existed, would handovers lose less context?

Weak questions:

- "What if responders were smarter?"
- "What if they knew the root cause?"
- "What if everything worked perfectly?"

Counterfactuals must tie to modifiable conditions and testable evidence.

## 25. Do Not Confuse Decision Analysis with Disciplinary Adjudication

Learning decision reviews must keep boundaries separate from HR, legal, compliance, or security investigations where applicable.

- Do not promise absolute confidentiality if policy prohibits it.
- Do not conceal evidence or bypass reporting duties.
- Do not use postmortems to speculate on intent.
- If signs of deliberate violation appear, escalate to the proper specialized process.
- Preserve evidence and access controls.
- Distinguish technical conclusions from policy conduct determinations.
- Give involved individuals a chance to explain context and correct factual errors.

Just culture does not mean zero accountability. It demands proportional responses grounded in behavior and conditions, distinguishing human error, at-risk behavior, and reckless/intentional violations per the organization's chosen framework.

## 26. A Structured Decision Review Workflow

### Step 1 — Select Decision Point

Pick decisions materially affecting impact, recovery, data, security, or stakeholders. Avoid dissecting every trivial step.

### Step 2 — Frame a Neutral Question

Write neutral questions: "Given information available at 09:22, how was the failover option evaluated?" Avoid leading questions: "Why did the team fail over wrongly?"

### Step 3 — Freeze the Timestamp

Record timestamp, time zone, roles, and scope. Separate information available before versus after that moment.

### Step 4 — Reconstruct Situation Model

Document goals, facts, assumptions, unknowns, confidence, and what participants believed was true.

### Step 5 — Reconstruct Options

List genuinely feasible options, permissions, timing, preconditions, and recognizable consequences.

### Step 6 — Cross-Check Policy and Authority

Identify active procedures/standards, practical applicability, and approval paths.

### Step 7 — Evaluate Decision Process

Examine evidence quality, trade-offs, escalation, stop conditions, and how feedback updated models.

### Step 8 — Identify System Conditions

Locate why the decision seemed sensible or why safer options were hard to execute.

### Step 9 — Write Findings and Confidence

Separate facts, inferences, and unknowns. Note counter-evidence if present.

### Step 10 — Create Actions and Retests

Actions must alter decision conditions, with owners, deadlines, outcomes, and retest evidence.

## 27. Example: Failover Decision with Replication Lag

**Hypothetical context:** Region A suffered network/storage faults; Region B held an asynchronous replica. RTO approached its limit. Dashboards showed ~45s replication lag, yet metric data was over a minute stale. Source A was unreachable from operator networks; there was no definitive proof the writer had stopped.

### 27.1. What Decision-Makers Could Know Then

- External synthetics in A reported errors.
- Region B health checks passed.
- Latest lag metric did not reflect real-time state.
- Provider gave no reliable ETA.
- Runbook required verifying writer fencing before promotion.
- Little RTO remained.
- Data authority was present, yet needed more evidence.

### 27.2. Decision Made

IC asked the Data team to time-box verifying writer/replication while Infrastructure prepped the target without switching writes. Business owner was warned RTO could breach and failover carried data exposure risk. At the checkpoint, authority chose to wait briefly longer because fencing remained unproven.

### 27.3. Subsequent Outcome

Source region failed completely; RTO breached. Later investigation showed earlier failover might have cut downtime yet carried split-brain and lost-commit risks. Outcome alone cannot prove waiting was wrong.

### 27.4. Fair Analysis

- Metric freshness was not clearly displayed.
- Runbook required fencing without explaining how to verify when source is unreachable.
- Authority and decision deadlines were clear.
- Time-boxing and parallel preparation were used.
- Business owner was informed of RTO risk.
- System gap was missing a fencing verification path and reliable telemetry.

Actions could include adding fencing mechanisms, improving replication observability, and drilling source-unreachable scenarios—not merely telling the IC to "be more decisive."

## 28. Example: Rollback Delayed by Unclear Operation State

**Hypothetical context:** A deployment triggered rising 5xx errors. Pipeline UI showed timeout, yet the deployment controller might still be applying. Immediate rollback risked launching two concurrent operations.

### 28.1. Information at Decision Time

- User impact rising.
- Pipeline run status not updating.
- Cluster API responding slowly.
- Some pods ran the new revision; others unclear.
- Runbook required verifying operation ID before retrying.
- Release operator waited for platform owner confirmation.

### 28.2. Analysis

Delaying immediate rollback could be reasonable to avoid overlapping mutations making state harder to control. Still examine:

- Could external synthetics or runtime queries assess state?
- Could an independent control halt rollout?
- Did the runbook cover timeout/unknown states?
- Was someone authorized to verify operations available?
- While waiting, were other mitigations like shedding traffic or disabling features viable?

Without a way to observe operation state, that is a tooling/runbook gap. Actions should not simply say "operators respond faster."

## 29. Example: Sound Decision Then, Security/Operational Impact Later

**Hypothetical context:** Team rotated a worker credential to contain compromise risk. Rotation broke authentication for a group of consumers, spiking queue backlogs.

### 29.1. What Was Known

- Credential showed signs of anomaly.
- Security authority ordered revocation.
- Inventory did not list all consumers using the credential.
- Rotation runbook lacked a complete dependency map.
- Backlog alerts existed, yet thresholds detected slowly.

### 29.2. Analysis

Revocation was reasonable to contain security risk, yet operational fallout showed inventory and rotation sequencing were inadequate. Do not use subsequent backlogs to say Security decided wrongly if exposure required immediate containment.

### 29.3. Improvements

- Credential-to-workload inventory.
- Staged rotation and validation.
- Consumer failover/identity readiness.
- Queue backlog alerts and replay controls.
- Decision records separating security risk from availability impact.

## 30. Example: Decision Followed Runbook, Yet Runbook Was Outdated

**Hypothetical context:** Runbook advised restarting a node pool when node pressure crossed a threshold. After a platform upgrade, simultaneous restarts lost capacity because the autoscaler lacked quota.

Analysis must check:

- Which runbook version did on-call access?
- Was the runbook reviewed after the platform change?
- Did change owners announce quota/autoscaler changes?
- Were there precondition warnings or capacity checks?
- Could operators tell quota was exhausted?
- Did procedures have owners and review triggers?

If responders followed published docs, findings must focus on runbook lifecycle management, change communication, and guardrails. Compliance does not make a runbook safe; nor does an outdated runbook prove operator carelessness.

## 31. Decision Review Report: Suggested Structure

A concise report may include:

1. **Decision under review:** question, timestamp, role, and scope.
2. **Incident context:** impact, severity, service state, and relevant timeline.
3. **Information available then:** facts, accessible/observed evidence, unknowns.
4. **Situation model:** goals, assumptions, and participant awareness.
5. **Constraints:** time, workload, authority, policy, tools, and dependencies.
6. **Options then:** genuinely feasible options and trade-offs.
7. **Decision process:** recommendations, approvals, actions, and feedback.
8. **Outcome:** actual result, separated from process evaluation.
9. **Analysis:** factors making the decision locally rational or making safer options difficult.
10. **Confidence/limitations:** evidence gaps and uncertain conclusions.
11. **Actions:** system improvements, owners, due dates, and retests.
12. **Review/approval:** accuracy checkers and action owners.

### 31.1. Good Conclusion Paragraph Example

"At 09:22, the team had external synthetics confirming impact in Region A, healthy checks in Region B, and replication lag metrics estimating 45s while lagging over a minute behind real time. Source writer fencing was unproven. Delaying promotion to verify fencing aligned with active runbook gates and reduced split-brain risk; meanwhile RTO remained threatened. The runbook offered no fencing procedure when source is unreachable, and dashboards omitted freshness. This conclusion carries medium confidence due to missing source audit events. Actions target fencing evidence and metric freshness; we do not conclude waiting was the sole cause of RTO breach."

## 32. From Findings to System Improvements

Findings should describe conditions, not tell individuals to behave differently.

| Finding | System Action | Retest Evidence |
|---|---|---|
| Stale dashboard hid freshness | Display last-updated and stale threshold | Drill with delayed telemetry |
| IC unaware of RPO authority | Decision-rights matrix and deputy tree | Authority escalation tabletop |
| Fencing runbook lacked source-unreachable path | Add procedure and test | DR sandbox drill |
| Deployment timeout hid operation state | Operation ID/runtime query in runbook | Deployment timeout simulation |
| Credential inventory missed consumers | Service identity inventory | Rotation drill |
| Alerts lacked business impact | Alert enrichment and synthetics | Detection drill |
| One responder held too many roles | Backup IC/role relief plan | Long-duration handover exercise |
| Approval tool unusable during outage | Emergency approval record | Management-plane outage tabletop |

Actions need measurable outcomes. "Remind everyone to be careful" specifies no system change making future decisions better.

## 33. Action Tracking and Retesting

Each action needs:

- Original finding and evidence.
- System condition to change.
- Outcome and completion criteria.
- One accountable owner.
- Collaborators/approvers.
- Due date or trigger.
- Risk of delay.
- Retest scenario.
- Evidence to capture.
- Retest result and closure decision.

Never close an action merely because docs were edited or training occurred. Verify operators can locate info, use tools, and achieve target behavior in matching scenarios.

## 34. Metrics for Decision Review Quality

| Metric | Purpose | Limitation |
|---|---|---|
| **Decision timeline coverage** | Share of key decision points reconstructed | No need to dissect minor actions |
| **Evidence provenance completeness** | Sources and timestamps fully recorded | Sourced evidence can still be stale |
| **Available/observed distinction** | Separates existing info from seen info | Interviews may suffer memory drift |
| **Alternative feasibility coverage** | Options assessed by real feasibility | Avoid inventing excessive hypotheticals |
| **Authority clarity** | Decision owners/delegations identified | Must match policy active at the time |
| **Decision review confidence** | Confidence and limitations stated | Do not use confidence to mask gaps |
| **Action ownership completeness** | Findings have owners and deadlines | Ownership alone does not prove effectiveness |
| **Retest pass rate** | Improvements prove effective | Scenarios must match findings |
| **Repeat decision failure mode** | Whether similar conditions recur | Must adjust for new contexts |
| **Time to decision evidence** | Speed of gathering decision context | Do not trade accuracy for speed |
| **Runbook currency** | Docs match current topology/policy | Must test real execution |

Never use count of criticized decisions as a KPI. A healthy program produces clearer decision records, fewer repeat surprises, and verifiable improvements.

## 35. Decision Snapshot Template

~~~markdown
# Decision snapshot — <decision-id>

## Decision context
- Incident ID:
- Service / capability:
- Decision timestamp (UTC):
- Decision owner / role:
- Deadline:
- Impact at that time:

## What was available
- Alerts and timestamps:
- Metrics/logs/traces:
- Provider/customer information:
- Runbook/policy version:
- People/authority present:
- Information accessible but not observed:
- Information discovered later:

## Situation model
- Goal:
- Facts believed at the time:
- Assumptions:
- Unknowns:
- Confidence:
- Constraints and workload:

## Options considered
| Option | Feasible then? | Expected benefit | Known risk | Authority/precondition |
| --- | --- | --- | --- | --- |
| | | | | |

## Decision and feedback
- Chosen action:
- Rationale recorded:
- Approval/delegation:
- Operator:
- Expected result:
- Feedback received:
- Reassessment point:

## Analysis
- Why it made sense locally:
- What made safer options difficult:
- Outcome (separate from process):
- Evidence gaps/limitations:
- System conditions to improve:

## Actions
- Finding:
- Owner:
- Due date:
- Retest scenario:
- Evidence required:
~~~

## 36. Decision Review Interview Template

~~~markdown
# Decision review interview notes

## Interview context
- Incident / decision ID:
- Participant role:
- Interviewer:
- Date / timezone:
- Relevant decision timestamp:

## Reconstructing the moment
- What were you trying to achieve?
- What did you see or hear at the time?
- Which sources did you trust, and why?
- What did you believe was happening?
- What was still unknown?
- What options did you consider?
- What made the selected option seem appropriate?
- What constraints affected your choice?
- Who did you consult or escalate to?
- What did you expect to happen?
- What feedback changed your understanding?

## Evidence to reconcile
- Alert/message/runbook/change IDs:
- Timeline artifacts:
- Memory that needs verification:
- Information discovered later:

## Follow-up
- What would have helped you decide?
- Which tool/process/authority was missing?
- What should the organization preserve or change?
- Additional evidence or participant:
~~~

## 37. Postmortem Decision Analysis Template

~~~markdown
# Decision analysis — <incident-id>

## Summary
- Service impact:
- Recovery outcome:
- Decision points reviewed:
- Confidence and limitations:

## Timeline
- Event timeline:
- Decision timeline:
- Evidence sources and timestamp quality:

## Decision point
- Question:
- Decision owner:
- Information available/accessible/observed:
- Information discovered later:
- Goals and constraints:
- Situation model and assumptions:
- Feasible options:
- Trade-offs:
- Authority and policy:
- Action and feedback:

## Analysis
- Why the decision made sense locally:
- Outcome bias/hindsight risk:
- System conditions:
- What remains unknown:
- Alternative interpretations:

## Improvements
| Finding | System change | Owner | Due date | Retest evidence |
| --- | --- | --- | --- | --- |
| | | | | |

## Review
- Participant fact check:
- Technical review:
- Action owners accepted:
- Publication/access classification:
~~~

## 38. Comprehensive Practice Exercise

### 38.1. Scenario

An API service saw rising errors after a deployment. IC and technical lead decided to partially roll back traffic, yet the rollout controller showed a timeout status. The team waited for Platform to verify the operation ID before full rollback. Meanwhile, error rates climbed and RTO breached. Post-incident, traces revealed a migration slowed a set of queries; migration metrics appeared only on the Data dashboard, which the IC lacked permission to view. Hypothetical facts:

- First alert flagged 5xx in one cohort.
- Service-wide aggregate dashboard stayed below threshold for the first 4 minutes.
- Platform controller API timed out while the operation might still be running.
- Runbook required verifying operation state before issuing a new rollback.
- Service owner urged immediate rollback.
- Data owner was not paged to the bridge during the first 12 minutes.
- Post-incident investigation linked query traces with migration audits.

### 38.2. Questions

1. Which decision points need review?
2. Which info was observed, accessible-but-unobserved, and discovered later?
3. Why might the aggregate dashboard have led the team to underestimate impact?
4. In what context could waiting for the operation ID make sense?
5. Which mitigation options were genuinely viable then?
6. Who could evaluate migration/data risk?
7. Should we conclude the IC was slow solely because RTO breached?
8. Did the runbook lack handling for controller timeouts?
9. Why didn't query traces reach the IC in time?
10. Write one system finding and one retestable action.
11. Separate decision quality from outcome.
12. Select at least five DR scenarios to retest.

### 38.3. Guided Answers

**1.** Review the decision assessing impact from the aggregate dashboard, the decision to wait for the operation ID, the rollback decision, and not engaging the Data owner earlier.

**2.** Observed: cohort alert and controller timeout; accessible yet unobserved: Data dashboard if IC had no permissions; discovered later: query traces and migration audits linked post-incident.

**3.** Aggregates can mask small yet critical cohorts; service-wide thresholds fail to represent critical journeys or tenants.

**4.** If a controller operation might still be running, triggering a new rollback could create overlapping operations and worsen state control. Also check whether other mitigations were viable while waiting.

**5.** Halt rollout, reduce cohort traffic, disable features if flagged, safe rollback after verifying operation state, or switch to degraded mode per policy.

**6.** Data owner/DBA analyzes queries/migrations; service owner confirms business impact; IC coordinates. Engage Data owner early when data-path/query degradation signals appear.

**7.** No. RTO breach is an outcome; evaluate evidence, options, authority, time pressure, and feedback at each decision point.

**8.** If the runbook omitted how to verify operations upon API timeouts, that is a gap to fill and drill.

**9.** Data dashboard had access boundaries, alerts lacked service-impact enrichment, or the workstream wasn't paged; verify against permission and communication timelines.

**10.** Finding: "IC lacked access to migration/query latency metrics and alerts lacked cohort impact, preventing Data signals from reaching the decision point." Action: "Add service-level alert enrichment and read-only incident access to Data dashboards; retest with a scenario where aggregate stays green while one cohort fails."

**11.** Decision quality checks how teams used accessible info, followed gates, and weighed options; outcome is the RTO breach and slow queries confirmed afterward.

**12.** For example, DR-02, DR-05, DR-08, DR-14, DR-20, DR-27, and DR-33.

### 38.4. Passing Criteria

Learners pass when they:

- Build a decision timeline separating observed from discovered-later info.
- Never use post-incident root causes to assume responders knew beforehand.
- Evaluate options by feasibility, authority, time, and risk.
- Identify gaps across dashboards, access, alerts, and runbooks.
- Never judge decisions solely by RTO outcomes.
- Write sourced findings, action owners, and retests.
- Separate individual behavior from system conditions.

## 39. Decision Review Drill Matrix

The scenarios below train context reconstruction via tabletops, transcript reviews, or simulations; protect data and identities per policy. Never use scenarios to assign personal blame.

| ID | Scenario | Competency to Verify |
|---|---|---|
| **DR01** | Cohort alert fires while aggregate dashboard stays green | Separating available, observed, and scope |
| **DR02** | Replication lag metric stale prior to failover | Reconstructing freshness and uncertainty |
| **DR03** | Responder follows outdated runbook causing side effects | Evaluating policy versions and runbook lifecycle |
| **DR04** | IC waits for approval as RTO nears breach | Analyzing authority paths and decision latency |
| **DR05** | Dashboard permissioned for only one workstream | Analyzing accessible vs. observed |
| **DR06** | Operator restarts service without drain signal | Examining runbooks, tooling, and decision context |
| **DR07** | A decision yields a good outcome despite skipping approval | Separating process quality from outcome |
| **DR08** | Rollback delayed due to deployment state timeout | Evaluating viable options and operation visibility |
| **DR09** | Provider ETA shifts after decision | Separating information available then from later updates |
| **DR10** | IC receives multiple concurrent alerts | Analyzing cognitive load and role overload |
| **DR11** | Data authority lacks after-hours deputy | Evaluating delegation and escalation design |
| **DR12** | Security orders immediate credential revocation | Analyzing security urgency and operational side effects |
| **DR13** | Responder does not page architect during incident | Checking SME criteria and authority, avoiding hindsight |
| **DR14** | External synthetic and internal dashboard conflict | Managing conflicting evidence |
| **DR15** | Root cause found only after restoring traces | Excluding hindsight knowledge from decision snapshots |
| **DR16** | Technical lead has right hypothesis with weak evidence | Distinguishing hypotheses and facts |
| **DR17** | Incident Commander picks read-only over failover | Analyzing goals and trade-offs |
| **DR18** | Two groups hold different timelines | Reconciling timestamps and shared awareness |
| **DR19** | Participant forgets an action | Separating memory gaps from evidence gaps |
| **DR20** | Runbook demands step impossible during control-plane outage | Assessing practical fit |
| **DR21** | An off-runbook action restores service | Checking authority, reasoning, and system conditions |
| **DR22** | Handover drops a key unknown | Evaluating context transfer |
| **DR23** | Metric is emitted yet lacks an alert | Distinguishing available from actionable |
| **DR24** | Decision-maker faces executive pressure | Examining incentives, role clarity, and escalation |
| **DR25** | First hypothesis dominates investigation | Spotting anchoring/confirmation bias |
| **DR26** | Safe decision leads to bad outcome | Separating decision quality and outcome |
| **DR27** | Risky decision leads to good outcome | Not using luck to validate process |
| **DR28** | IC doubles as operator and comms lead | Assessing workload/role separation |
| **DR29** | Alert lacks business context | Seeing how info shapes priority |
| **DR30** | Source writer unobservable during regional partition | Assessing uncertainty and viable options |
| **DR31** | Change record has shifted time zone timestamp | Reconstructing timelines with uncertainty |
| **DR32** | Provider confirms cause post-incident | Excluding provider postmortem from prior knowledge |
| **DR33** | Runbook and policy conflict | Examining governance and escalation |
| **DR34** | One team keeps evidence in private DMs | Evaluating info sharing and coordination |
| **DR35** | On-call has execution permissions, lacks risk-acceptance authority | Separating execution authority from decision authority |
| **DR36** | An action lacks stop conditions | Evaluating guardrails and expected feedback |
| **DR37** | Interviewer asks leading questions | Practicing blameless interviewing |
| **DR38** | Memory conflicts with audit logs | Cross-checking evidence without rushing conclusions |
| **DR39** | Runbook followed yet mismatched with new topology | Analyzing change comms and doc ownership |
| **DR40** | Incident involves chained sequential decisions | Building a decision timeline |
| **DR41** | Risk acceptance mistaken for technical approval | Distinguishing decision types and authority |
| **DR42** | Responder unaware info existed on another dashboard | Assessing discoverability and access design |
| **DR43** | Postmortem action only says "more training" | Converting findings to retested system actions |
| **DR44** | Decision review concludes with low confidence | Recording limitations and alternative interpretations |
| **DR45** | Retest after improving alerts/runbooks/authority | Verifying decision conditions changed |

### 39.1. Evidence to Retain

- Decision ID, incident ID, scenario, and timestamp.
- Event timeline and decision timeline.
- Evidence sources, freshness, access, and observed status.
- Facts, assumptions, unknowns, and confidence.
- Goals, constraints, authority, and actual options.
- Trade-offs, actions, feedback, and outcomes.
- Fact-checked interview notes.
- Findings, system conditions, owners, and due dates.
- Retest scenarios, results, and evidence.

## 40. Decision Review Checklist

### Before Analysis

- [ ] Identified decision point and neutral question.
- [ ] Preserved timeline, logs, alerts, messages, and active runbook version.
- [ ] Identified participants and roles at that time.
- [ ] Separated event timeline from decision timeline.
- [ ] Identified time zones, clock skew, and evidence gaps.

### Reconstructing Context

- [ ] Separated available, accessible, observed/known, and discovered later.
- [ ] Recorded facts, assumptions, unknowns, and confidence.
- [ ] Recorded goals, trade-offs, deadlines, and workload.
- [ ] Identified authority, policies, and escalation paths.
- [ ] Listed options genuinely feasible then.
- [ ] Excluded hindsight knowledge from prior awareness assessments.
- [ ] Examined tools, interfaces, runbooks, and shared dependencies.

### Interviews and Conclusions

- [ ] Used open, non-leading, non-accusatory questions.
- [ ] Separated memory, artifacts, and retrospective interpretations.
- [ ] Recorded counter-evidence and alternative explanations.
- [ ] Evaluated process quality separately from outcomes.
- [ ] Stated confidence and limitations.
- [ ] Avoided speculating on motives or character.
- [ ] Routed signs of misconduct needing investigation to proper processes.

### Improvement and Retest

- [ ] Findings describe evidenced system conditions.
- [ ] Actions have outcomes, owners, deadlines, and risks.
- [ ] Retests prove decision conditions changed.
- [ ] Runbooks, alerts, access, authority, or tooling updated with owners.
- [ ] Handovers and action reviews include read-back/ACK.
- [ ] Evidence and interview notes protected per policy.

## Summary

Analyzing why decisions made sense then requires reconstructing context before judging outcomes. Analysts must know what decision-makers saw, could access, believed, aimed to protect, and were constrained by. Information found only post-incident must stay separate to prevent hindsight bias; good and bad outcomes must stay separate from decision process quality.

A valuable decision review connects **decision point → information available/observed → situation model → constraints and feasible options → authority and trade-offs → action and feedback → system conditions → improvement and retest**. Analysis aims neither to absolve accountability nor to find someone to blame. It aims to understand how systems shape decisions, spot both sound choices and control gaps, and upgrade tools, procedures, authority, and working environments so the next response is safer and more effective.
