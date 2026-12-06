# Purpose of a Postmortem and Criteria for Conducting One

A payment incident lasted 24 minutes. The on-call team shifted traffic, disabled a feature flag, and restored the new transaction flow. Afterward, the dashboard turned green again. However, there were still timed-out transactions in an unknown state, a group of customers were double-charged, and the support team received many requests without knowing how to reconcile them. If the team only records "rolled back and service returned to normal," the organization will miss the most important lessons: why the change caused impact, why the system failed to detect it early, which response decisions were effective, which data remains at risk, and what needs to be improved to reduce damage next time.

A **postmortem** is a structured post-incident analysis aimed at reconstructing what happened, understanding the conditions and mechanisms that led to impact, evaluating detection/response/recovery capabilities, and turning lessons into owned, verifiable actions. It builds shared understanding to improve service reliability and how the organization operates.

The lesson **"Purpose of a Postmortem and Criteria for Conducting One"** belongs to the **Post-Incident Analysis** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. This lesson explains what goals a postmortem serves, how it differs from defect investigation or individual performance evaluation, when to hold a formal review, when a lightweight review can be used, who needs to participate, what evidence must be prepared, and what outputs help the organization learn from an incident.

> **Principle:** Conduct a postmortem because there is something to learn and improve, not to find someone to blame. Choose an analysis depth proportional to impact, complexity, recurrence risk, and learning value. Every conclusion must distinguish facts, hypotheses, and unknowns.

The timestamps, thresholds, incident levels, and roles in the examples are illustrative only. Organizations must apply their own severity policy, SLOs, legal and security obligations, and internal processes. There is no single SEV threshold or postmortem duration that fits every system.

## 1. Learning Outcomes

After completing this lesson, you can:

1. Explain the purpose of a postmortem and the value of post-incident learning for reliability.
2. Distinguish a postmortem from an incident report, root cause analysis, troubleshooting, audit, and individual performance evaluation.
3. Determine which incidents, near misses, and control failures require a full postmortem, lightweight review, or routine record.
4. Apply criteria based on user impact, data, security, duration, complexity, recurrence, and detectability.
5. Identify cases requiring mandatory review under policy or external obligations.
6. Explain the blameless approach and foster a safe, accountable discussion environment.
7. Prepare timelines, telemetry, change records, customer impact, and relevant evidence.
8. Identify participants and the roles of facilitator, scribe, service owner, and action owner.
9. Facilitate a structured postmortem meeting and convert outcomes into verifiable action items.
10. Track implementation, evaluate effectiveness, and update runbooks, controls, training, or architecture.

## 2. What Is a Postmortem?

A postmortem is a post-incident review aimed at learning. The team reconstructs the context, sequence of events, impact, and response to understand how the system behaved under real conditions.

A good postmortem answers:
- Which users and business operations were affected?
- When did the incident start and end, and under what definition?
- Which systems or changes contributed to the symptoms?
- By which signals did the team detect the incident? Which signals were missing or delayed?
- What information were response decisions based on?
- Which mitigations reduced impact, and which were ineffective or caused side effects?
- Why did recovery take as long as it did?
- What issues remain with data, transactions, security, or customers?
- Which controls worked well, and which controls had gaps?
- What needs to change, who owns it, and how will we know the change is effective?

A postmortem does not necessarily have to find a single root cause. Distributed incidents typically emerge from multiple concurrent conditions: changes, configuration, load, dependencies, data, telemetry, permissions, and operational decisions. The goal is to understand the mechanism well enough to improve the system.

### 2.1. Postmortems Are Not Only for Code Bugs

Learning can come from:
- Releases or config changes causing regressions.
- Provider, network, or database outages.
- Capacity exhaustion or traffic spikes.
- Data corruption, duplicates, or lost transactions.
- Security incidents and anomalous access privileges.
- Alerting, monitoring, or escalation failures.
- Failover, backup/restore, or disaster recovery events.
- Queue backlogs, retry storms, or scheduled jobs.
- Incidents prolonged by coordination, handoff, or communication issues.
- Near misses: incidents that nearly occurred but were prevented before causing major impact.

### 2.2. When There Is No Single Root Cause

Analysis can conclude with a set of mechanisms and contributing conditions supported by evidence. For example:
- A new config increased retries.
- Provider latency increased during the same window.
- Dashboards were not segmented by provider.
- The circuit breaker did not trip because its threshold relied on HTTP errors.
- On-call tried increasing timeouts before verifying the initial change.

Do not force everything into a single "root cause" sentence. A multi-branch causal model is often more accurate and useful.

## 3. Purpose of a Postmortem

### 3.1. Understand Actual Impact

Service dashboards do not always reflect the full consequences. A postmortem must also look at:
- Users unable to complete their journey.
- Partially succeeded transactions or UNKNOWN states.
- Corrupted, duplicated, missing, or inconsistent data.
- Customers forced to retry or contact support.
- Internal teams whose work was disrupted.
- Operational costs, revenue, or service commitments affected.
- Security, privacy, or compliance risks.

Measure impact with clear definitions: number of users/tenants/transactions, region, time window, rates, and denominators. If figures are uncertain, record an estimated range and the data source.

### 3.2. Understand Mechanisms and Contributing Conditions

A postmortem seeks to explain:
- What happened in the system?
- Why could that condition exist?
- Which protective layers prevented, detected, or failed to detect it?
- Which changes and decisions increased or decreased impact?
- Which factors were outside the team's control?

The goal is not to craft a simple story, but a model that can be tested and used for improvement.

### 3.3. Improve Detection and Response

Evaluate:
- Did alerts reflect the right symptom and priority?
- Did on-call have sufficient context and runbooks?
- Was severity classified accurately?
- Was an Incident Commander assigned in time?
- Did teams have clear ownership and communication channels?
- Were status updates accurate and at the right cadence?
- Were mitigations verified after execution?
- Did handoffs and residual work have owners?

### 3.4. Increase Recovery Capability

A postmortem should improve the ability to:
- Reduce blast radius.
- Detect regressions early.
- Stop hazardous changes.
- Roll back or fix forward safely.
- Protect data and handle UNKNOWN states.
- Restore service based on evidence.
- Continue operating when a dependency is unavailable.

### 3.5. Turn Lessons Into Measurable Changes

Outputs are not just documents. They can include:
- Code, config, or pipeline guardrails.
- Alerts, SLIs, or synthetic checks.
- Runbooks or decision trees.
- Permissions or preauthorization.
- Dependency or capacity architecture.
- Tests, chaos exercises, or tabletop drills.
- Support workflows, data reconciliation, or customer communication.
- Training/onboarding and ownership updates.

An action item only has value when it has an owner, deadline or checkpoint, completion criteria, and effectiveness evidence.

## 4. How Postmortems Differ from Other Activities

Activities may share evidence, yet answer different questions.

| Activity | Primary Question | Typical Outputs |
|---|---|---|
| **Incident report** | What happened and what was the impact? | Summary, timeline, status, notifications |
| **Postmortem** | What can the system and organization learn to reduce recurrence/impact? | Analysis, contributing factors, action items |
| **Root cause analysis (RCA)** | What mechanism or causal chain led to the failure? | Causal model/hypotheses and evidence |
| **Troubleshooting** | How do we restore the service right now? | Diagnostics and mitigation actions |
| **Audit/compliance review** | Do processes/controls meet requirements? | Findings, evidence, compliance actions |
| **Performance review** | How did an individual perform their job? | Separate HR feedback/management process |

RCA can be part of a postmortem, but a postmortem is broader: it also examines detection, impact, response, coordination, recovery, and improvements.

### 4.1. A Postmortem Is Not a Blame Session

Do not use a postmortem to:
- Name and shame operators.
- Judge individual competence based on outcomes in low-information situations.
- Pressure participants into admitting fault.
- Find a single person to explain a systemic failure.
- Replace HR processes, security investigations, or handling of intentional misconduct.

If there are signs of intentional violation, fraud, or HR issues, handle them through a separate process and keep boundaries clear. A reliability postmortem still needs to understand the technical/operational conditions that allowed the incident to happen, within an appropriate and safe scope.

## 5. Criteria for Deciding Whether to Hold a Postmortem

Not every alert or minor error needs a full postmortem meeting. A consistent, transparent, and proportional decision mechanism is needed.

### 5.1. Factors to Consider

- **Severity:** impact level per SEV policy.
- **Customer impact:** number of affected users/tenants, journeys, and duration.
- **Business impact:** transactions, revenue, operations, or service commitments.
- **Data integrity:** loss, corruption, duplication, exposure, or unknown state.
- **Security/privacy:** unauthorized access, credentials, sensitive data, or security controls.
- **Duration:** time from impact start to mitigation/restoration.
- **Recurrence:** repeated incidents or the same failure mode across multiple services.
- **Response complexity:** multiple teams, multiple changes, difficult decisions, or complex handoffs.
- **Detection/recovery gap:** late detection, non-functioning alerts, difficult rollback.
- **Near miss:** high potential risk prevented by chance.
- **Learning value:** lessons applicable to multiple services or shared controls.
- **External obligation:** legal, contractual, regulatory, security policy, or customer requirements.

### 5.2. Severity Is an Important Signal, Not the Only Criterion

A SEV1/SEV2 incident typically requires a postmortem under policy. However:
- A lower SEV causing data loss may need a full analysis.
- A security incident affecting a small number of users may still require a mandatory review.
- A near miss with a very large potential blast radius may warrant a review.
- Multiple low SEVs with the same failure mode may indicate a systemic control gap.
- A false-positive alert handled properly, with no impact and no new lessons, may only need a light record.

Do not infer official organizational criteria from SEV labels alone; use the actual severity policy.

## 6. Review-Level Selection Matrix

Three tiers can be used to allocate effort appropriately. Names and thresholds should be adapted to internal policy.

| Review Level | When Appropriate | How to Execute |
|---|---|---|
| **Full postmortem** | High impact, data/security, complex incident, recurrence, recovery gap, or policy-mandated | Facilitator, evidence pack, review meeting, report, and action tracking |
| **Lightweight review** | Limited impact but clear learning, minor response gap, or near miss worth recording | Short review, timeline, findings, and a few owned actions |
| **Routine record** | No significant impact, handled per runbook, no new control gap/learning | Record incident entry, rationale for no deep review, and evidence links |

### 6.1. Full Postmortem

Choose this when one or more signs are present:
- High-severity incident per policy.
- Many users/tenants or critical journeys disrupted.
- Data loss, corruption, duplication, or unknown transaction state.
- Security/privacy impact or suspected exposure.
- Prolonged incident or detection/recovery time exceeding targets.
- Multiple services, dependencies, or teams involved.
- Multiple mitigations or change stacking.
- Rollback, failover, or restore did not behave as expected.
- Recurrence after a previous action item.
- Contractual, legal, regulatory, or executive review requirements.

### 6.2. Lightweight Review

Appropriate when:
- Impact was small and quickly contained.
- An alert detected correctly, but the runbook missed a step.
- A near miss has a simple, easy-to-describe mechanism.
- Non-critical incidents repeat frequently.
- There is a concrete improvement that can be implemented without a large meeting.

Lightweight does not mean skipping evidence or accountability. Still record what happened, why it is worth learning from, what action is needed, and who owns it.

### 6.3. Routine Record

A separate postmortem may be skipped when:
- There is no customer, business, data, or security impact.
- A false-positive alert is confirmed and does not reflect a significant control gap.
- A transient failure self-recovers as designed, with sufficient telemetry and no changes needed.
- Handled routinely per runbook, with no unusual decisions or new learnings.
- No other mandatory requirements apply.

Record the rationale for choosing the review level so the decision can be understood later. If a pattern repeats, aggregate routine records to review them as a cluster.

## 7. Mandatory Review Criteria

Beyond severity, certain conditions should trigger a formal review regardless of the number of affected users. These criteria must be checked against organizational policy.

### 7.1. Data and Transactions

- Data loss, corruption, duplication, or exposure.
- Transactions in an UNKNOWN state whose outcome cannot be determined immediately.
- Reconciliation or restore had to be performed manually.
- Migration, replay, or recovery created unintended side effects.
- Risk to the integrity of ledgers, billing, orders, or entitlements.

### 7.2. Security and Privacy

- Unauthorized access or suspected credential/token exposure.
- IAM, WAF, firewall, or security controls disabled or bypassed.
- Sensitive data may have been accessed or sent to the wrong destination.
- Uncontrolled or unaudited break-glass/elevated access.
- Security response required cross-team coordination or notification obligations.

Security incidents may require a separate security investigation with restricted access. Reliability postmortems must coordinate within permitted scope and never copy secrets, exploit details, or PII into general-audience documents.

### 7.3. Control and Recovery Failures

- Backup/restore or disaster recovery test/operation failed.
- Rollback was unsafe, unavailable, or caused additional impact.
- Failover risked split-brain or data loss.
- Critical monitoring/alerting was missing or failed to operate.
- A change control was bypassed or enforcement did not work as designed.
- Runbook was wrong, outdated, or unowned.
- A previously closed action item failed to prevent recurrence of the failure mode.

### 7.4. Near Misses and Potential Risk

A near miss is worth reviewing when:
- Potential blast radius was large.
- Manual action or chance prevented data loss or security exposure.
- A canary or guardrail caught the issue at the last minute.
- Another dependency or region was nearly affected.
- The same condition has appeared multiple times.
- A good outcome depended on luck rather than intentional controls.

Near misses are valuable learning sources. Do not wait until users suffer harm to improve.

## 8. Decision Tree: Selecting the Postmortem Level

~~~mermaid
flowchart TD
    A["Incident, near miss, or control failure"] --> B{"Mandatory under policy, legal, or security?"}
    B -- "Yes" --> C["Full review as required"]
    B -- "No" --> D{"Data/security impact or integrity risk?"}
    D -- "Yes" --> C
    D -- "No" --> E{"Major severity, impact, recurrence, or recovery gap?"}
    E -- "Yes" --> C
    E -- "No" --> F{"Specific lesson or significant near miss?"}
    F -- "Yes" --> G["Lightweight review"]
    F -- "No" --> H["Routine record and rationale"]
    C --> I["Evidence, facilitator, participants, report"]
    G --> J["Timeline, finding, owner, and action"]
    H --> K["Track patterns and aggregate periodically"]
~~~

### 8.1. Use a Matrix Instead of Mechanical Scoring

A matrix can standardize decisions, but a low score must never offset critical factors like data loss or security exposure. Mandatory criteria must be able to override the review level.

### 8.2. Record the Decision

The incident record should state:
- Chosen review level.
- Decision owner/role.
- Applied criteria.
- Remaining unknowns.
- Rationale for not holding a full postmortem if the incident had notable signals.
- Time to revisit if additional evidence emerges.

### 8.3. Multiple Small Incidents May Require a Joint Review

If one failure mode generates many minor incidents, reviewing each individually can obscure patterns. Consider holding:
- Weekly/monthly trend reviews.
- Service/dependency reviews.
- Thematic reviews by failure mode.
- Reviews following a series of near misses.
- Reliability reviews by control family.

For example, 12 brief timeout alerts in a month may not need 12 full postmortems, but they warrant a joint review of retries, capacity, provider behavior, and alert thresholds.

## 9. When Should a Postmortem Be Held?

Timing must balance timeliness with having sufficient evidence.

### 9.1. Do Not Hold It While the Team Is Still Recovering

While an incident is active:
- Prioritize containment, service restoration, and data safety.
- Scribe still records the timeline, decisions, and change log.
- Do not pull all responders into a long analysis meeting.
- Only gather evidence that does not interfere with response.
- Note questions to investigate afterward.

A postmortem does not replace Incident Command and must not slow mitigation.

### 9.2. Wait Until Stable Enough to Analyze, Not Until Everything Is Closed

Preparation can begin once:
- The incident is mitigated/restored within scope or has transitioned state.
- Key participants are no longer directly coordinating mitigation.
- Critical evidence has been preserved.
- Remaining work can be separated and assigned owners.
- The facilitator can run the review without affecting response.

It is not necessary to wait for every ticket, pending transaction, or customer case to close. Those residuals must be documented and assigned owners.

### 9.3. Deadlines Should Be Defined in Policy

An organization can set internal SLAs, for example:
- Assign a facilitator and review level as soon as the incident ends.
- Prepare evidence within a few business days.
- Hold the review within a window appropriate to severity.
- Publish the draft and action items after the meeting.
- Track action items to completion.

These are operational examples only. Choose realistic deadlines based on complexity, on-call shifts, time zones, security requirements, and evidence availability. Do not delay so long that context is lost.

### 9.4. When Is a Re-Review Needed?

Hold a follow-up if:
- New evidence changes the causal model.
- A transaction or data side effect is confirmed after the review.
- An action item is not met or is bypassed.
- An incident with the same failure mode recurs.
- A new control causes false positives or side effects.
- Additional requests arrive from security, customers, legal, or regulators.

## 10. Blameless Culture: Learning While Maintaining Accountability

Blameless does not mean zero responsibility or that every action was right. It means analyzing decisions within **the context of information, tools, pressures, and options available at that time**, rather than judging with hindsight.

### 10.1. Blameless Questions

Instead of asking:
- Who deployed the bad change?
- Why didn't the engineer know that was dangerous?
- Who forgot to enable the alert?
- Why didn't the team follow the process?

Ask:
- What information did the operator see at the time of the decision?
- How did the UI, pipeline, or runbook display the state?
- What options were available, and what was the cost of each option?
- Were there signals suggesting the operation would be safe?
- Were permissions, reviews, and guardrails appropriate?
- What made a decision seem reasonable at the time?
- How could the system detect or limit an erroneous action?

### 10.2. Blameless Does Not Erase Accountability

We still need to:
- Record actors, timestamps, scope, and actions for audit purposes.
- Assign owners to action items.
- Fulfill security/legal obligations through separate processes.
- Address intentional misconduct or deliberate violations through appropriate channels.
- Ensure decision-makers take responsibility for accepted risks.

The difference is that a reliability postmortem does not turn an individual into the final explanation for a complex incident.

### 10.3. Psychological Safety in the Review Meeting

The facilitator must:
- Clearly state the learning goal and meeting scope.
- Never interrupt to pass judgment.
- Separate facts from speculation.
- Allow participants to say "I don't remember" or "I don't know yet."
- Avoid accusatory questions.
- Acknowledge difficult decisions and trade-offs.
- Protect anyone reporting a near miss or control gap.
- Conclude with improvement actions, not individual rankings.

### 10.4. When Participants Disagree

Do not force consensus by seniority. Record:
- Competing hypotheses.
- Evidence supporting or refuting each hypothesis.
- Unknowns and additional data needed.
- Who will verify and when.
- Interim conclusions if evidence is insufficient.

A good postmortem can state "not yet determined" rather than manufacturing a false certainty around a root cause.

## 11. Who Needs to Participate?

Invite the right people with knowledge and responsibility for the relevant parts. There is no need to invite the entire organization.

| Role | Contribution |
|---|---|
| **Facilitator** | Coordinates review, upholds blameless principles, separates fact/hypothesis, and manages scope |
| **Incident Commander** | Context on severity, decisions, coordination, and incident state |
| **Scribe** | Timeline, change/decision log, evidence links, and capturing questions |
| **Service Owner** | Architecture, user journeys, dependencies, SLOs, and residual risks |
| **On-call/Responders** | What was observed, decisions, actions taken, and practical difficulties |
| **Platform/Release Owner** | Deployment, config, pipeline, rollback, and automation |
| **SRE/Observability** | Alerts, telemetry, SLI/SLOs, detection, and capacity |
| **Data/Domain Owner** | Transactions, migrations, queues, ledgers, and invariants |
| **Security/Privacy** | IAM, exposure, audit, and evidence-sharing boundaries |
| **Support/Business Liaison** | Customer impact, support volume, communication, and business outcomes |
| **Communications Lead** | Update content and timing |
| **Action Owners** | Commitment to implement and verify improvements |

### 11.1. The Facilitator Should Be Appropriately Independent

For complex incidents, the facilitator should not simultaneously be the sole person defending their own decisions. The facilitator can come from SRE/reliability or another group with analytical skills. For smaller incidents, the service owner can serve in this role if they maintain an objective approach.

### 11.2. Invite People with Context, Not Just Titles

An engineer who directly ran mitigation, a support agent handling calls, or a data analyst reconciling records can provide information managers lack. Invite them according to appropriate scope and duration.

### 11.3. External Participants

Vendors, cloud providers, or customers can provide evidence, but:
- Only share permitted data.
- Use a single point of contact.
- Do not let the meeting turn into a contractual liability dispute.
- Record the source and reliability of external information.

## 12. Preparing Evidence Before the Postmortem

Review quality depends on preserved evidence. Prepare a sufficient evidence pack without dumping every log into one document.

### 12.1. Incident Record

- Incident ID, severity, and service.
- Impact start, detection, mitigation, restoration, and resolution timestamps.
- Incident Commander, responders, and workstreams.
- Severity or scope changes throughout the incident.
- Handoffs and escalations.
- Residual work status.

### 12.2. Timeline and Decision/Change Log

- Alerts and when humans became aware.
- Decisions, hypotheses, and rationale.
- Deploy, config, flag, routing, and IAM changes.
- Manual actions and automation.
- Observed results after each action.
- Communication and customer update timestamps.
- Rollback, failover, replay, or recovery actions.

### 12.3. Technical Evidence

- Logs, metrics, traces, and dashboard links.
- SLI/SLOs and error budgets.
- Deployment, artifact, and config revisions.
- Runtime inventory and effective state.
- Dependency and provider status.
- Database, queue, and worker state.
- Capacity, saturation, network, and replication.
- Alert rules, silences, thresholds, and routing.

### 12.4. Customer/Business/Data Evidence

- Number of affected users, tenants, or transactions.
- Good events and eligible events.
- Pending, unknown, duplicate, or missing records.
- Support tickets and customer reports.
- Provider reconciliation or ledger.
- Disrupted business processes.
- Compensation, refunds, or customer remediation if applicable.

### 12.5. Evidence Hygiene

- Preserve timestamps and time zones.
- Record sources, queries, scope, and freshness.
- Distinguish event time from ingestion time.
- Do not screenshot a stale dashboard and treat it as final evidence.
- Never copy secrets, tokens, session cookies, or PII into the report.
- Use secure links and appropriate access permissions.
- Do not alter audit history; if adding annotations, preserve the original.
- Save snapshots or exports according to retention policy.

## 13. Preparing and Facilitating the Postmortem Meeting

A structured review helps the team align on a shared understanding of the event rather than debating differing memories.

### 13.1. Before the Meeting

The Facilitator and Scribe should:
1. Confirm the review level and goals.
2. Assign participants by role.
3. Send the agenda, scope, and blameless principles.
4. Prepare a draft incident timeline and evidence links.
5. Mark facts, hypotheses, and unknowns.
6. Identify data/security sections requiring restricted access.
7. Send preparation questions to responders.
8. Pre-list residual actions needing owners.
9. Accommodate participants across time zones.
10. Agree on who approves the report and where it is stored.

### 13.2. Reference Agenda for a Full Postmortem

| Section | Content | Suggested Duration |
|---|---|---:|
| Opening | Goals, scope, blameless principles | 5 min |
| Impact | Users, data, business, duration | 10 min |
| Timeline | Events, decisions, changes, and evidence | 15 min |
| Causal analysis | Mechanisms, contributing factors, control gaps | 20 min |
| Response/recovery | Detection, coordination, mitigation, handoff | 10 min |
| Improvements | Control/action options, risk, and priority | 15 min |
| Closing | Owners, deadlines, unknowns, and next review | 5 min |

Durations are suggestions; complex incidents may require multiple sessions. Do not drag out a meeting just to force a conclusion.

### 13.3. Opening the Review

The facilitator might say:

> Today's goal is to understand how the system and operations team responded under real conditions, identify what helped reduce impact, and determine what needs improvement. We will examine evidence, separate facts from hypotheses, and avoid using hindsight to judge responders' decisions. Where we don't know, we will record it as unknown and assign verification.

### 13.4. Keeping the Meeting on Scope

If discussion drifts toward:
- Personal disputes.
- Architectural optimizations unrelated to the failure mode.
- HR/personnel matters.
- Security details not permitted for sharing.
- Solutions unsupported by evidence.

The facilitator records them as separate follow-ups or steers back to the core questions. Do not let one topic consume the entire review.

## 14. Reconstructing a Reliable Timeline

A timeline is the foundation for everyone to understand the same sequence of events. It must distinguish **when the system generated the event, when telemetry recorded it, and when humans became aware of it**.

### 14.1. Milestones to Include

- Last known good.
- First observed symptom.
- Estimated impact start.
- Alert fired.
- Alert acknowledged.
- Human recognition.
- Incident declared / severity assigned.
- Incident Commander assigned.
- Hypothesis / decision points.
- Mitigation requested / applied / effective.
- Impact reduced.
- Service restored in each scope.
- Data reconciliation / cleanup.
- Customer / internal communication.
- Incident downgraded / closed.
- Post-incident review decision.

### 14.2. Sample Timeline

| Time UTC | Event | Source | Confidence |
|---|---|---|---|
| 08:57 | Config revision 47 applied | Deployment audit | High |
| 09:02 | Provider latency began rising | Metrics | Medium |
| 09:04 | Checkout success dropped in region A | Business SLI | High |
| 09:06 | Alert sent | Alert history | High |
| 09:09 | On-call acknowledged | Paging system | High |
| 09:13 | SEV2 incident declared | Incident record | High |
| 09:18 | Retry policy reverted | Change ledger | High |
| 09:22 | Runtime picked up old revision in 90% of Pods | Runtime inventory | Medium |
| 09:31 | SLI began recovering | Dashboard | High |
| 09:44 | New transactions stable, 74 still pending | Domain reconciliation | High |

Numbers are illustrative only.

### 14.3. Recording Uncertainty

Do not record an exact 09:02 if you only know impact started between 09:00 and 09:05. You can record:
- Exact timestamps from audits.
- Estimated intervals from telemetry.
- Time of human recognition.
- Source and limitations of each milestone.

Do not edit the timeline to create a tidier story by omitting conflicting events.

### 14.4. Decision Log vs. Timeline

A timeline records what happened. A decision log records:
- What decision was made?
- Who/which role decided?
- What evidence was available then?
- What options were considered?
- What risks/side effects were anticipated?
- What was the actual outcome?
- Is follow-up needed?

The two records link together but do not replace each other.

## 15. Analyzing Causal Factors Without Forcing One Root Cause

Use the timeline to identify mechanisms and contributing conditions. An incident may have multiple layers:
- Triggers.
- Latent conditions.
- Amplifiers.
- Detection gaps.
- Recovery/coordination gaps.

### 15.1. Causal Chain Model

~~~mermaid
flowchart TD
    A["Background condition: high default retries"] --> B["New change slows provider"]
    B --> C["Retries amplify requests"]
    C --> D["Provider saturation"]
    D --> E["Checkout success drops"]
    E --> F["HTTP 5xx-only alert detects late"]
    F --> G["Initial mitigation skipped checking effective config"]
    G --> H["Increasing timeout holds connections longer"]
    H --> I["Impact prolonged"]
    J["Missing canary business SLI"] -. "Did not block promotion" .-> C
    K["Runbook lacked provider saturation signal"] -. "Delayed mitigation choice" .-> G
~~~

The diagram illustrates hypotheses. When writing a real postmortem, only draw causal links backed by evidence or clearly mark them as hypotheses needing verification.

### 15.2. Questions by Layer

**Trigger**
- Which change or condition caused symptoms to start?
- Is there timestamp and runtime state evidence?

**Latent conditions**
- Which config, defaults, tests, or architecture made the system sensitive?
- Why did those conditions exist and go undetected earlier?

**Amplifiers**
- Which retries, traffic, queues, concurrency, or dependencies enlarged the impact?
- Were there side effects or change stacking?

**Detection**
- Did alerts/SLIs reflect user outcomes?
- Did missing/stale telemetry or labels obscure the issue?

**Response**
- Did Incident Command, ownership, communication, and decision processes support responders?
- Which mitigations helped, failed, or made things worse?

**Recovery**
- What difficulties arose with rollback, failover, data reconciliation, and handoff?
- What residual risks remain?

### 15.3. Using "5 Whys" with Boundaries

5 Whys can help explore a question chain, but:
- Do not force exactly five questions.
- Do not stop at "human carelessness."
- Do not assume a single cause.
- Do not treat the first answer as fact.
- Verify each link with evidence.
- Branch out when the system has multiple contributing conditions.

### 15.4. Distinguishing Correlation from Causation

Two events occurring close together do not prove the first caused the second. Check:
- Was the change effective in the right scope?
- Did the metric match the right cohort/version?
- Were external factors occurring simultaneously?
- Did expected signals appear?
- Is there evidence from traces, logs, audits, or data?
- Does another hypothesis explain it better?

If undetermined, record the confidence level and verification questions.

## 16. Evaluating Detection and Response

A postmortem must analyze not only why the incident occurred, but how the organization recognized and responded to it.

### 16.1. Detection Review

- Did the alert detect the right symptom?
- Did the alert have the right severity, owner, and routing?
- Did user reports arrive before telemetry?
- Did the SLI have proper denominators, freshness, and segmentation?
- Did synthetic checks traverse real user journeys?
- Were there noise, duplicate alerts, or silences without expiry?
- Was missing data mistaken for zero?
- Was there a gap between impact start and human recognition?

### 16.2. Response Review

- Who declared the incident and by what criteria?
- When was the Incident Commander assigned?
- Were workstreams and owners clear?
- Did decisions have decision records?
- Was the change ledger complete?
- Were there parallel or conflicting actions?
- Were mitigations read back and verified for effective state?
- Did communications state facts, unknowns, and next updates?
- Were escalation and vendor coordination effective?

### 16.3. Recovery Review

- Was service restoration confirmed by user journey or only process health?
- Were pending/unknown data reconciled?
- Was rollback or fix-forward safe?
- Did queues, workers, and replication stabilize?
- Were temporary access, alert silences, and config overrides cleaned up?
- Did residual work have owners and checkpoints?

### 16.4. Do Not Use Response Times as Personal Leaderboards

MTTA/MTTR can help identify trends, but require consistent start/end definitions and context. Never use them to penalize on-call responders when alerts were wrong, permissions were insufficient, or runbooks were missing. Analyze system conditions before drawing conclusions.

## 17. From Finding to Action Item

A finding explains a gap; an action item describes how to close the gap. Do not mix the two.

### 17.1. Action Item Structure

Each action should include:
- **Finding:** what does the evidence show?
- **Risk:** if left undone, what could recur?
- **Action:** what specific change will be made?
- **Owner:** accountable role/person.
- **Priority:** based on impact, recurrence, and residual risk.
- **Due date/checkpoint:** when progress is checked.
- **Acceptance criteria:** completion conditions.
- **Effectiveness evidence:** test/drill/metric proving effectiveness.
- **Dependencies:** teams or changes requiring coordination.

### 17.2. Action Item Examples

| Finding | Action | Acceptance/Effectiveness Evidence |
|---|---|---|
| Canary lacked business success metric | Add SLI by version/cohort and promotion gate | Fault injection pauses pipeline; valid releases still pass |
| Emergency config overwritten by GitOps | Add reconcile preflight and emergency override inventory | Drill prevents controller from applying stale desired state |
| UNKNOWN transactions retried blindly | Build reconciliation workflow and idempotency check | Replay test creates no duplicate side effects |
| Alert had no owner | Sync service ownership into routing | Synthetic alert reaches the right on-call |
| Rollback untested after schema change | Add old-reader/new-data contract test and rehearsal | Rollback drill passes on fixture with new data |

### 17.3. Avoid Unverifiable Action Items

Weak:
- Raise awareness.
- Improve monitoring.
- Rewrite processes.
- Strengthen coordination.
- Be more careful when deploying.

Training/documentation activities can be kept, but must specify:
- Who needs to know what?
- When will they use it?
- What tool/process changes?
- How will you test that they can perform it?
- What technical/operational controls supplement it?

### 17.4. Prioritizing Action Items

Prioritize by:
- Severity if it recurs.
- Likelihood of recurrence and exposure frequency.
- Number of affected services, users, or data records.
- Ability to detect before major impact.
- Recovery time.
- Security/compliance risk.
- Cost and side effects of the control.

Do not prioritize just because an action item is easy or belongs to a team present in the meeting.

## 18. Postmortem Report Structure

The report should provide enough information for someone who did not participate in the incident to understand the impact, events, analysis, and actions. It does not need to be a transcript of every chat message or command.

### 18.1. Suggested Sections

1. **Metadata:** incident ID, service, severity, date, facilitator, owner.
2. **Executive summary:** what happened, key impact, status.
3. **Customer/business impact:** scope, duration, data, and consequences.
4. **Detection:** how it was detected, delay, alerts/user reports.
5. **Timeline:** events, decisions, changes, and recovery.
6. **Causal analysis:** trigger, mechanisms, contributing conditions, control gaps.
7. **Response assessment:** what helped, what hindered, coordination.
8. **Recovery/residuals:** service restored scope, data cleanup, and remaining items.
9. **What went well / what was difficult / where we were lucky:** supporting factors, challenges, and luck.
10. **Action items:** owner, priority, due date, acceptance/effectiveness evidence.
11. **Unknowns/appendix:** unverified hypotheses, evidence links, glossary.

### 18.2. Executive Summary Should Be Short and Accurate

A good summary states:
- Affected journey/service.
- Time or time window.
- Magnitude and scope.
- Mitigation/recovery approach.
- Residual consequences.
- Key lessons or actions.

Do not put unverified causal claims into the summary as fact.

### 18.3. What Went Well / Difficult / Lucky

These sections are useful when not used to rank people:
- **Went well:** telemetry, runbooks, teamwork, preauthorization, or fallbacks that reduced impact.
- **Difficult:** missing evidence, tool latency, ownership, dependencies, unclear policy.
- **Lucky:** low traffic, a customer reporting early, provider self-recovering, a backup happening to still be usable.

"Lucky" factors should be turned into questions: if luck hadn't held, what would the consequences have been, and what control needs to be added?

## 19. Postmortem Report Template

~~~markdown
# Postmortem — [Incident title]

## 1. Metadata
- Incident ID:
- Service / environment:
- Severity:
- Impact window:
- Facilitator:
- Incident Commander:
- Report owner:
- Review date:

## 2. Executive summary
[What happened, impact, mitigation, current state.]

## 3. Customer and business impact
- Affected journeys:
- Affected regions/tenants/cohorts:
- Eligible events and failed/good events:
- Data/security implications:
- Residual customer or operational work:

## 4. Detection
- First signal:
- Alert/user report:
- Time to human recognition:
- Detection gaps:

## 5. Timeline
| Time + timezone | Event/decision/change | Source | Confidence |
|---|---|---|---|

## 6. Causal analysis
- Trigger:
- Direct mechanisms:
- Contributing conditions:
- Detection/control gaps:
- Recovery/coordination gaps:
- Hypotheses still unverified:

## 7. Response and recovery
- What reduced impact:
- What was ineffective or increased risk:
- Service restored scope:
- Data reconciliation/residual work:

## 8. Learning
- What went well:
- What was difficult:
- Where we were lucky:

## 9. Action items
| ID | Finding/risk | Action | Owner | Priority | Due | Acceptance/effectiveness evidence |
|---|---|---|---|---|---|---|

## 10. Unknowns and references
- Open questions:
- Evidence links:
- Related incidents/changes:
~~~

This is a reference structure. Use your organization's template if one already exists; do not create parallel reports that fragment the source of truth.

## 20. Example A: Incident from Release and Detection Gap

**Hypothetical scenario:** A release changed fee calculation, causing 0.4% of transactions to be double-charged. HTTP success remained high, so availability dashboards did not alert. Support received complaints before batch reconciliation alerts detected it.

### 20.1. Why Is a Full Postmortem Needed?

- Financial and data integrity impact.
- Business metrics were not used in the canary.
- Detection relied on support and batch reconciliation.
- Refunds/compensation and transaction verification were required.
- The failure mode could affect multiple services sharing the billing library.

### 20.2. Analysis Questions

- In which cohorts was the candidate release effective?
- Where were idempotency keys generated, and did they change?
- Did retries trigger a second side effect?
- Did the canary measure charge count per order?
- Why did HTTP success remain high?
- On what schedule does batch reconciliation run?
- Is rollback safe after transactions have been recorded?
- Who owns customer remediation?

### 20.3. Verifiable Action Items

- Contract/idempotency tests with retries and timeouts.
- Business invariant for charge count per order.
- Canary guardrail by version/cohort.
- Alert when charges/order exceed limits.
- Reconciliation workflow with an owner and customer support guidance.
- Rollback/fix-forward rehearsal on data that already has side effects.

### 20.4. Review Level

A full postmortem is appropriate due to data/business impact and control gaps. Simply recording "bad release, rolled back" misses transaction consequences and recurrence risk.

## 21. Example B: Near Miss from Incompatible Rollback

**Hypothetical scenario:** During a canary, a service wrote events in a new version. An alert detected that old consumers could not parse the payload. The team paused the rollout and deployed a fix-forward adapter before most traffic was affected. No significant customer impact occurred.

### 21.1. Is a Postmortem Needed?

A lightweight or full review can be chosen depending on blast radius and policy. The near miss is notable because:
- Some events were already written in the new version.
- Rolling back to the old binary might fail to read the new data.
- Guardrails caught it before broad rollout.
- Compatibility tests missed the mixed-version case.

If events could have caused data loss or the incident affected multiple services, escalate to a full review.

### 21.2. Lessons

The near miss shows both a control that worked (canary alert) and a control that was missing (mixed-version contract test). The review must capture both, not focus solely on the bug.

## 22. Example C: False-Positive Alert Not Needing a Full Postmortem

**Hypothetical scenario:** A synthetic check failed for 30 seconds due to an expired test credential. There was no customer impact; the credential was rotated per procedure, alert routing worked properly, and there was no service outage.

### 22.1. Appropriate Review Level

A routine record may suffice if:
- Zero impact is confirmed.
- The alert accurately caught the synthetic failure.
- The credential was handled per runbook.
- There is no control gap or significant recurring pattern.
- No policy mandates a full review.

If credential expiry recurs, rotation controls fail, or synthetic checks are repeatedly mistaken for service outages, hold a lightweight or trend review.

### 22.2. Lessons

Not holding a full postmortem for every alert preserves team time for incidents with high learning value. The key is recording the rationale and tracking patterns.

## 23. Security, Privacy, and Report Distribution

Postmortems can contain sensitive data. Share enough to learn, but with the right people, purpose, and permissions.

### 23.1. Do Not Include in General-Audience Reports

- Passwords, secrets, API keys, tokens, session cookies.
- PII or detailed payment information.
- Raw customer payloads if unnecessary.
- Restricted exploit details or security indicators.
- Contractual or legal information not cleared for disclosure.
- Unrelated private chat messages.

Use masked IDs, aggregates, secure links, and access-controlled evidence stores.

### 23.2. Distinguish Internal Learning from External Communication

- Internal postmortems may include technical details needed for reliability.
- Customer-facing incident summaries focus on impact, timeline, remediation, and prevention at an appropriate level.
- Security investigations may have separate restricted reports.
- Regulatory/legal submissions follow separate formats and approvals.
- Do not send raw internal reports to customers without reviewing data and obligations.

### 23.3. Access and Retention

- Assign a document owner.
- Use role-based access groups.
- Record edit history.
- Retain evidence per retention policy.
- Do not use public links for dashboards/logs.
- Delete or redact sensitive data per process.
- Maintain traceability back to conclusion sources.

## 24. Tracking Action Items After the Postmortem

The meeting does not end improvement responsibility. Action items must be managed as prioritized reliability work with evidence.

### 24.1. Action Item Statuses

| Status | Meaning |
|---|---|
| **Proposed** | Suggested from a finding, no final owner/approval yet |
| **Accepted** | Owner and priority confirmed |
| **In progress** | Being executed |
| **Blocked** | Has a dependency or risk to resolve |
| **Implemented** | Code/config/policy/runbook changed |
| **Verified** | Test/drill/metric proves acceptance criteria |
| **Closed** | Owner/assurance confirmed and evidence saved |
| **Deferred/rejected** | Not done, with rationale and risk acceptance |

Do not move from Implemented to Closed without evidence when the action requires effectiveness verification.

### 24.2. Reviewing Action Items

- Track overdue and blocked items.
- Escalate critical unowned actions.
- Group common actions to avoid duplicate tickets.
- Check dependencies and sequencing.
- Evaluate false positives or operational costs of controls.
- Reopen actions if the incident recurs or tests fail.
- Aggregate periodically by failure mode/service.

### 24.3. Do Not Close Actions by Rewording

For example, changing "improve alerts" to "add dashboard" without a threshold, owner, or action leaves the finding unresolved. Observable, testable acceptance criteria are required.

### 24.4. System-Level Learning

If multiple postmortems consistently reveal:
- missing ownership;
- config drift;
- alerts lacking business context;
- untested rollbacks;
- unowned UNKNOWN data;

then a shared improvement program is needed, not just small actions in individual services.

## 25. Measuring Postmortem Quality

Do not measure quality by page count or number of action items. A useful postmortem helps others understand the incident and produces effective improvements.

### 25.1. Quality Signals

- Impact is quantified with clear sources.
- Timeline includes timestamps/time zones and confidence.
- Facts, hypotheses, and unknowns are separated.
- Causal model explains multiple contributing conditions.
- Analyzes response/recovery, not just code defects.
- Includes what went well / difficult / lucky.
- Action items have owners, priorities, due dates, and acceptance criteria.
- Evidence and privacy are handled properly.
- Action items are reviewed afterward.
- Incidents with the same failure mode decrease, or impact/detection/recovery improves.

### 25.2. Program-Level Metrics

| Metric | Meaning | Caution |
|---|---|---|
| % of eligible incidents reviewed | Process coverage | Requires clear policy criteria |
| Time from incident to review | Timeliness | Do not trade off evidence quality |
| % of action items with owners | Accountability | Owners need authority/resources |
| % of overdue action items | Execution capability | Distinguish blocked from deprioritized |
| % of verified action items | Evidence-based closure | Check test quality |
| Recurrence by failure mode | Learning impact | Do not infer from a short window |
| Detection/mitigation/recovery trends | Operational effectiveness | Standardize definitions and context |
| Reported near misses | Early-learning capability | Increased reporting may signal a healthy culture |

Do not set targets to drive reported incidents or near misses to zero; that can encourage hiding problems.

## 26. Runbook: Deciding and Conducting a Postmortem

~~~text
RUNBOOK — Decide and conduct a post-incident review

PURPOSE
  Learn from incidents, near misses and control failures; improve service
  reliability, detection, response, recovery and operational controls.

TRIGGER
  Incident resolved/mitigated, near miss identified, recurring failure
  pattern found, or policy/security obligation requires a review.

1. DECIDE REVIEW LEVEL
   - Check severity and local mandatory-review policy.
   - Check customer/business impact, data integrity and security/privacy.
   - Check recurrence, near miss, control failure and recovery complexity.
   - Select full postmortem, lightweight review or routine record.
   - Record decision, authority, criteria and unknowns.

2. ASSIGN OWNERS
   - Name facilitator, report owner and scribe.
   - Identify IC, service owner, responders and domain participants.
   - Assign action-item owner only after actions are agreed.
   - Restrict sensitive/security evidence to approved participants.

3. PRESERVE EVIDENCE
   - Capture incident record, severity changes and impact window.
   - Preserve timeline, decisions, changes and audit links.
   - Gather metrics, logs, traces, SLI, traffic and dependency state.
   - Gather customer/data/transaction impact and residual work.
   - Record source, timezone, freshness and confidence.
   - Protect secrets, tokens, PII and restricted security details.

4. PREPARE THE REVIEW
   - Send purpose, scope, agenda and blameless principles.
   - Draft timeline and mark facts/hypotheses/unknowns.
   - Identify key questions and missing evidence.
   - Invite people with relevant context, not entire organization.
   - Confirm review will not interrupt active mitigation.

5. FACILITATE
   - Start with impact and shared timeline.
   - Reconstruct decisions using information available at the time.
   - Analyze triggers, mechanisms, contributing conditions and control gaps.
   - Review detection, command, communication, mitigation and recovery.
   - Capture what went well, what was difficult and where luck mattered.
   - Do not force a single root cause or unsupported consensus.

6. DEFINE IMPROVEMENTS
   - Convert findings into specific actions/controls.
   - Set owner, priority, due date and acceptance criteria.
   - Define effectiveness evidence/test/drill.
   - Record residual risk, dependencies and deferred actions.

7. WRITE AND REVIEW REPORT
   - Summarize impact, timeline, causal model and response.
   - Separate facts, hypotheses and unknowns.
   - Review technical accuracy, privacy and audience.
   - Publish to the approved repository and notify relevant owners.

8. TRACK ACTIONS
   - Assign Accepted/In progress/Blocked/Implemented/Verified/Closed.
   - Escalate overdue critical actions and unowned risk.
   - Close only with evidence where required.
   - Reopen actions when tests fail or the failure mode recurs.

9. LEARN AT SYSTEM LEVEL
   - Aggregate recurring findings across incidents/services.
   - Update runbooks, controls, training and architecture.
   - Review effectiveness and retire redundant controls safely.
~~~

This runbook is a guiding framework; actual mandatory criteria, deadlines, and access permissions must follow organizational policy.

## 27. Postmortem Level Decision Template

~~~yaml
postmortem_decision:
  incident_id: INC-EXAMPLE-2026
  service: checkout
  severity: SEV2
  impact:
    customer_journey: "payment confirmation"
    regions: ["region-a"]
    affected_transactions: "estimate: 420"
    data_integrity: "74 transactions unknown at incident close"
    security_privacy: "no evidence identified; pending security confirmation"
  review:
    level: full_postmortem
    decision_owner: incident_process_owner
    mandatory_policy_trigger: false
    reasons:
      - "business impact"
      - "unknown transaction outcomes"
      - "multiple mitigations and dependencies"
      - "detection gap"
    unknowns:
      - "final provider reconciliation"
    facilitator: sre_facilitator
    report_owner: checkout_service_owner
    target_review_date: "2026-12-03"
  residual_work:
    - owner: payment_operations
      item: "reconcile unknown transactions"
      checkpoint: "2026-12-02T12:00:00+07:00"
~~~

This is an educational schema example, not a mandatory format for any incident tool. Do not put real customer data or sensitive information into general-purpose YAML.

## 28. Participant Preparation Questions Template

Send before the meeting so participants can prepare context:

~~~text
POSTMORTEM PARTICIPANT PREP

1. What did you observe, and at what time/timezone?
2. What information was available to you at each key decision?
3. Which actions did you take or observe? What was the exact scope?
4. What did you expect to happen after each action?
5. What actually happened, and what evidence supports it?
6. Which signals were missing, delayed, noisy or misleading?
7. What helped reduce impact or restore service?
8. What made the response or recovery difficult?
9. What risks or side effects remain?
10. What system/process/control change would make recurrence less likely?
11. What remains unknown and who could verify it?
~~~

Participants do not need to rewrite the whole incident. Short answers tied to timestamps and evidence are more useful than long recollections without clear sources.

## 29. Exercises: Choosing the Right Review Level and Staying Blameless

### 29.1. Eight-Turn Tabletop

**Turn 1 — High SEV:** A payment outage affects multiple tenants. Learners identify a full postmortem and policy triggers.

**Turn 2 — UNKNOWN Data:** Timed-out transactions have unknown outcomes; duplicates are unknown. Learners decide on a full data integrity review and assign an investigation owner.

**Turn 3 — Near miss:** Canary guardrail halts rollout before customer cohorts receive traffic. Learners weigh lightweight vs. full review based on blast radius and policy.

**Turn 4 — False-positive alert:** Synthetic credential expired, no service impact, runbook handled it properly. Learners choose a routine record and document the rationale.

**Turn 5 — Recurrence:** Seven minor incidents with the same provider timeout in a month. Learners propose a thematic review instead of just closing individual tickets.

**Turn 6 — Causal model disagreement:** Responder attributes it to provider outage; service owner notes retry config contributed. Learners separate facts, hypotheses, and needed evidence.

**Turn 7 — Heated review:** Someone is asked "who deployed the bad code?" The facilitator redirects the question to information, controls, and conditions at decision time.

**Turn 8 — Action items:** The team proposes "improve monitoring" and "train on-call." Learners rewrite them into actions with owners, acceptance criteria, and effectiveness tests.

### 29.2. Technical/Evidence Drill

- Build a timeline from alert history, deploy audit, and user SLIs.
- Include an event where event time differs from ingestion time.
- Provide a stale dashboard alongside an accurate query.
- Simulate an UNKNOWN transaction.
- Include a mitigation with a partial apply.
- Require learners to distinguish facts from hypotheses.
- Require writing a causal chain with two contributing factors.
- Include a near miss with zero customer impact.
- Evaluate whether a full review is required by policy.
- Create an action item and require testing acceptance criteria.

Do not use real customer data, secrets, or destructive production operations in drills.

### 29.3. Passing Criteria

| Competency | Evidence |
|---|---|
| **Review selection** | Chooses full/lightweight/routine accurately and states rationale |
| **Policy awareness** | Identifies mandatory triggers |
| **Impact analysis** | Includes user/business/data/security scope and denominators |
| **Evidence** | Source, time zone, freshness, and confidence are clear |
| **Causal reasoning** | Distinguishes trigger, mechanism, contributing condition, and gap |
| **Blameless facilitation** | No blaming, no forcing a root cause |
| **Response analysis** | Evaluates detection, command, mitigation, and recovery |
| **Action quality** | Owner, priority, deadline, acceptance, and effectiveness |
| **Privacy** | Evidence shared with proper permissions |
| **Follow-through** | Mechanism to track and reopen actions on recurrence |

## 30. Applied Exercises with Solutions

### Exercise A — SEV1 Incident Already Recovered

An outage lasted 18 minutes, affecting login flows across multiple tenants. The team rolled back and traffic recovered.

**Question:** Is a postmortem needed?

**Guidance:** Usually a full postmortem is required by policy due to large impact. Service restoration does not eliminate the need to learn about triggers, detection, response, blast radius, and recovery.

### Exercise B — Isolated False-Positive Alert

A synthetic check failed for 20 seconds due to an expired test credential. No customer impact occurred and the rotation runbook worked.

**Question:** Which review level is appropriate?

**Guidance:** Routine record if there are no policy triggers, control gaps, or recurring patterns. Record the rationale and evidence sources.

### Exercise C — Near Miss with Large Blast Radius

An accidental namespace deletion command was blocked by policy before execution. Zero downtime occurred.

**Question:** Is a review needed?

**Guidance:** At least a lightweight review; possibly full if permissions were overly broad, policy was nearly bypassed, or large data loss risk existed. Analyze why the command could be proposed and how the control stopped it.

### Exercise D — Duplicate Payments with HTTP 200

A canary generated duplicate payments while HTTP success did not drop.

**Question:** Why is availability-based severity insufficient?

**Guidance:** Data/business impact can be severe even when service availability is green. The review must examine ledgers, idempotency, cohorts, alerts, and customer remediation.

### Exercise E — 12 Minor Incidents with the Same Failure Mode

Each week brings several provider timeout alerts, each self-recovering within 2 minutes.

**Question:** Are 12 full postmortems needed?

**Guidance:** Not necessarily. Group into a thematic review to analyze retry/capacity/provider trends and system-level control gaps.

### Exercise F — Exact Impact Start Unknown

The dashboard only has 5-minute aggregated data; the alert fired at 09:10; support reported customer issues starting at 09:07.

**Question:** How should the timeline record this?

**Guidance:** Record the impact start interval if undetermined, along with the alert time, support report time, and sources. Do not assign 09:07 as exact for all users.

### Exercise G — Two Competing Causal Hypotheses

One group suspects a provider outage; another suspects the retry policy.

**Question:** What should the facilitator do?

**Guidance:** List evidence supporting/refuting each hypothesis, verify effective config, provider status, and attempts/transaction. Record unknown if evidence is insufficient; do not vote by job title.

### Exercise H — Responder Says "I Don't Remember"

During the review, a responder cannot recall the exact command they ran.

**Question:** Can this be treated as irresponsibility?

**Guidance:** No. Check audits, policy-compliant shell history, change logs, and timelines. Note memory limits; design systems to capture evidence automatically rather than relying on recall.

### Exercise I — No Customer Impact, Failed Rollback

A canary had no live traffic, but the rollback path failed due to schema incompatibility.

**Question:** Is a review needed?

**Guidance:** Lightweight or full depending on blast radius and policy. This is a recovery gap and near miss with high learning value.

### Exercise J — Security Incident with Restricted Report

A credential is suspected exposed; the Security team is investigating in a restricted repository.

**Question:** Should the reliability postmortem copy all logs?

**Guidance:** No. Coordinate through owners, use permitted facts/secure links, and separate the restricted security investigation. Never put secrets/PII into general-audience reports.

### Exercise K — Incident Without a Single Root Cause

Provider latency rose, retries increased, alerts were delayed, and config propagation was inconsistent.

**Question:** Did the report fail if there isn't one root cause?

**Guidance:** No. Document a multi-factor causal model, confidence levels, and unknowns. The goal is actions that reduce recurrence/impact.

### Exercise L — "Improve Monitoring" Action Item

**Question:** How should this be rewritten?

**Guidance:** Specify the user journey/SLI, labels, sampling/freshness, threshold, owner, notification, action upon failure, and fault-injection test.

### Exercise M — Facilitator Made the Mitigation Decision That Caused Issues

**Question:** Should the same person facilitate?

**Guidance:** For complex or sensitive incidents, use an appropriately independent facilitator to reduce conflicts of interest and ensure they are not defending their own decisions.

### Exercise N — 74 Transactions Still UNKNOWN at Meeting Time

**Question:** Should the postmortem be delayed until all transactions are reconciled?

**Guidance:** Not necessarily. Record the residual work, owner, and checkpoint; analyze what is already known and update the report when new evidence arrives.

### Exercise O — Action Item Merged

A new alert was implemented and the ticket moved to Done, but the paging route wasn't tested.

**Question:** Should the action be closed?

**Guidance:** Not yet. End-to-end testing is needed to confirm signal, routing, owner, and action.

### Exercise P — Postmortem Becomes an Individual Evaluation

A manager asks a responder why they didn't roll back sooner.

**Question:** How should the facilitator respond?

**Guidance:** Redirect to evidence and options available at that time: was rollback safe, what was the schema/data state, what did the on-call know, and what were the runbook and authority?

### Exercise Q — Non-Critical but Recurring Incident

A service experiences frequent small queue backlogs, never exceeding SEV2.

**Question:** Is a joint review needed?

**Guidance:** A thematic/lightweight review is appropriate. Recurrence and toil trends justify learning even if individual incidents are small.

### Exercise R — Report Contains a Token

The scribe pasted a raw log containing a bearer token into the postmortem draft.

**Question:** How to handle?

**Guidance:** Stop sharing, follow security procedures to handle exposure/rotation if needed, redact per policy, maintain appropriate audit trails, and share only secure references. Do not continue distributing the draft containing secrets.

## 31. Common Mistakes When Conducting Postmortems

| Mistake | Why It Is Unhelpful | Appropriate Practice |
|---|---|---|
| Only holding one when a root cause is found | May miss detection/response/control gaps | Review even when the causal model still has many unknowns |
| Selecting review level by SEV alone | Misses data/security/near-miss/recurrence issues | Use multiple criteria and mandatory overrides |
| Waiting for all residual work to close | Context fades and reviews happen too late | Review with a residual register and owners |
| Asking "who caused the error?" | Creates defensiveness and hides system conditions | Ask about information, tools, options, and controls |
| Memory-only timelines | Wrong timestamps and missed decisions | Audits, telemetry, time zones, and confidence |
| Conflating correlation with causation | Wrong conclusions and misaligned controls | Verify causal links |
| Focusing only on code defects | Ignores data, dependencies, alerts, and coordination | Analyze the full lifecycle |
| Inviting too many people | Unfocused meetings | Invite by knowledge and responsibility |
| Vague action items | Impossible to measure effectiveness | Owner, acceptance, test, and due date |
| Closing tickets on code merge | Controls might not work | Test failure behavior |
| Reports containing secrets/PII | Creates new risk | Redact, use secure links, and enforce access control |
| Counting action items as a metric | Encourages low-value tickets | Measure recurrence, detection, impact, and effectiveness |
| Not reviewing overdue actions | Lessons never become changes | Governance, escalation, and reviews |
| Ignoring near misses | Misses chances to prevent major incidents | Establish near-miss review criteria |
| Treating blameless as zero accountability | Neglects ownership and obligations | Separate learning from HR/security processes |

## 32. Checklist: Should You Hold a Postmortem?

- [ ] **Policy:** Are there mandatory triggers from severity, security, legal, customer, or regulatory obligations?
- [ ] **Impact:** Was there significant user/business impact or disruption to critical journeys?
- [ ] **Data:** Was there loss, corruption, duplication, exposure, or UNKNOWN transactions?
- [ ] **Security/privacy:** Were credentials, access, data exposure, or control bypasses involved?
- [ ] **Duration:** Did impact, detection, or recovery duration exceed targets?
- [ ] **Recurrence:** Has this failure mode happened before or is it trending up?
- [ ] **Near miss:** Was major risk prevented by luck or a guardrail?
- [ ] **Complexity:** Were multiple services, dependencies, teams, or changes involved?
- [ ] **Detection:** Was alerting/monitoring missing, inaccurate, or late?
- [ ] **Recovery:** Were there gaps in rollback, failover, restore, or reconciliation?
- [ ] **Learning value:** Are there controls, architecture, or processes that can be improved?
- [ ] **Review level:** Was full, lightweight, or routine record chosen with clear rationale?
- [ ] **Facilitator:** Is there an appropriate facilitator upholding blameless principles?
- [ ] **Evidence:** Are timeline, impact, change log, telemetry, and residuals preserved?
- [ ] **Participants:** Were the right people with context and domain knowledge invited?
- [ ] **Privacy:** Is evidence shared with proper permissions, without exposing secrets/PII?
- [ ] **Report:** Are facts, hypotheses, unknowns, causal factors, and response separated?
- [ ] **Actions:** Does every action have an owner, priority, due date, acceptance, and effectiveness criteria?
- [ ] **Follow-up:** Is there a schedule to review actions, recurrence, and control effectiveness?
- [ ] **Learning:** Have lessons been integrated into runbooks, tests, controls, or training?

Five quick questions before deciding:

> **Was there enough impact or risk that the organization needs to learn from this event?**  
> **Is there a mandatory trigger involving data, security, severity, or external obligations?**  
> **Is there a near miss, recurrence, detection gap, or recovery gap worth analyzing?**  
> **Is a full review, lightweight review, or routine record best suited to the evidence and learning value?**  
> **Who will facilitate, what evidence needs preservation, and who owns post-review improvements?**

## 33. Practical Conclusion

A postmortem helps an organization understand an incident in real context and improve detection, coordination, mitigation, recovery, and data protection. It is not a blame session or a report filed away to gather dust. Value lies in sufficiently reliable causal understanding, lessons converted into actions, and tracking until improvements prove effective.

Not every alert needs a full postmortem. Use severity, customer/business impact, data/security risk, recurrence, near misses, response/recovery complexity, and mandatory requirements to choose the review level. Document the rationale, preserve evidence, and never let review timing disrupt ongoing response.

A good postmortem separates facts, hypotheses, and unknowns; reconstructs timelines from reliable sources; analyzes multiple contributing conditions; examines both what went well and what was difficult; protects participants from hindsight judgment; and clearly defines owners and accountability for executing improvements.

**The ultimate outcome is not a root cause that sounds definitive. The outcome is an organization that better understands how incidents form and unfold, knows what must change, knows who will do it, and has evidence that next time the system will detect earlier, contain impact better, or recover more safely.**
