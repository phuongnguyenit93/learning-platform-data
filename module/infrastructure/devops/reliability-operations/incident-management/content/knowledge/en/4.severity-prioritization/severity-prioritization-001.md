# Distinguishing Impact Severity from Handling Priority

In service incident management, the on-call team often has to answer two questions within minutes: **how much harm is the incident causing?** and **how urgently do we need to act?** These two questions are related, yet not identical. Confusing them can cause a team to mobilize too few people for an escalating threat, or commit all resources to something already contained while a new incident is unfolding.

This lesson belongs to the **Severity and Prioritization** chapter, focusing on how to distinguish **severity** (impact severity) from **priority** (handling priority), how to apply both labels in Incident Command, how to update decisions as the situation evolves, and how to document consistently for communication, recovery verification, blameless postmortems, and runbook improvement.

> **Core Principle:** Severity describes the degree of impact of an incident; priority describes the order and urgency of the actions to be taken. Severity helps the entire organization understand *what has happened or is happening*; priority helps the response team decide *what to do first, right now*.

The `SEV1–SEV4` and `P0–P3` codes below are **illustrative conventions**, not universal standards for every enterprise. An organization may use `SEV0`, `S1`, `P1`, or reverse numbering. In real operations, always use the definitions, thresholds, and approval authorities documented in your organization's incident policy.

## 1. Two Dimensions, Two Decisions

| Perspective | Impact Severity — Severity | Handling Priority — Priority |
|---|---|---|
| Primary question | How and to what extent are users, data, or business operations being affected? | Which action must be taken first, with what urgency and resources? |
| Subject of assessment | **State/impact of the incident** at a point in time or the highest impact level recorded | **Response work** currently needed in the present context |
| Key data | User scope, critical journeys, error rate, duration, data integrity, availability of workarounds | Severity, rate of spread, handling deadlines, risk of data loss, cost of delay, effectiveness of containment measures |
| Usage | Activating command level, coordinating notifications, impact reporting, and post-incident review | Deciding whether to act immediately or queue, pausing other work, mobilizing personnel, and choosing mitigation actions |
| When does it change? | When evidence shows current impact or impact assessment changes; the highest level ever recorded is preserved | When urgency, risk, deadlines, mitigation measures, or available resources change |
| Accountable owner | Incident Commander (IC) or role designated by policy, based on technical and business assessment | IC/response coordinator, coordinating with on-call, system owners, and business representatives |
| Common mistake | Assigning severity by gut feeling, by the reporter's title, or by how hard the code is to fix | Labeling something "urgent" solely because of a high SEV number, ignoring actual progression and cost of delay |

**Short example:** A canary deployment has just caused errors on 0.3% of requests over 2 minutes. Current impact is still limited, so provisional severity might be `SEV3`. However, the automated system is about to ramp traffic from 1% to 100% within a few minutes; the action **stop rollout immediately** could be assigned `P0`. The severity label describes what has been observed; the priority label reflects what cannot be delayed.

Conversely, an incident that once caused widespread payment outages has a **peak severity of `SEV1`**. Once rolled back, with transactions verified as recovered and no immediate risk of recurrence, the work of writing the postmortem might carry **priority `P2`** per internal deadlines. The historical `SEV1` record is not downgraded to `SEV3` simply because the team resolved it.

It is also necessary to distinguish **alert priority** in paging tools, **incident response priority**, and **long-term bug-fix ticket priority**. Three systems may use the same `P1` symbol with different meanings. The runbook must clearly explain which label is which and how they map to one another.

## 2. Assessing Severity Based on Impact

Severity should be based on **observable evidence and the nature of the harm**, not on the volume of messages in a chat channel or the stress level of participants.

### 2.1. Impact Dimensions to Collect

1. **Blast radius:** How many users, tenants, regions, dependent services, or transactions are affected? What is the denominator? "500 errors" means something very different if total traffic is 600 versus 5 million transactions.
2. **Criticality of the journey:** Failures in login, ordering, payment, or core data access are typically more severe than glitches in a secondary feature, even at the same error request rate.
3. **Type of harm:** Unavailability, performance degradation, incorrect/lost/inconsistent data, information exposure, or safety impact. Irreversible harm must be evaluated by its nature, not merely by user count.
4. **Duration and trajectory:** How long has the incident lasted, when did it start, and is it continuing to grow or subsiding? Distinguish *elapsed duration* from *projected duration*.
5. **Workaround / mitigation availability:** Do users have another safe way to complete the business task, or can traffic be rolled back / failed over quickly? A manual workaround can make the impact level different from total loss of functionality.
6. **Contractual, legal, financial, and reputational impact:** For example, breaches of data processing obligations, reconciliation errors, or payment losses; these factors require input from business or security owners where appropriate.

Supporting metrics may include `error rate`, `latency p95/p99`, payment success rate, number of failed login sessions, number of affected tenants, backlog volume, SLO breach duration, and error budget burn rate. **An alert crossing an SLO threshold is a signal to investigate**—it does not automatically prove a SEV level before actual impact is known.

If data is incomplete, explicitly record **the estimate, data source, and confidence level**: "18–25% payment errors in Region A, estimated from the last 5 minutes on the dashboard; mobile channel not yet verified." Do not default to `SEV4` merely because telemetry is incomplete. For signs of potentially major harm, apply provisional classification conservatively and re-evaluate promptly per policy.

### 2.2. Reference Severity Scale

| Illustrative Level | Typical Impact | Evidence to Verify |
|---|---|---|
| **SEV1 — Critical / Crisis** | Critical business functionality unavailable on a broad scale; data or safety harm of an exceptionally severe nature | Volume of disrupted core transactions, extent of impact, degree of data corruption/loss, confirmation from service owner |
| **SEV2 — Major** | A critical user journey is significantly disrupted, or a customer segment/region is severely affected | Region/tenant scope, failure rate, outage duration, and temporary mitigation feasibility |
| **SEV3 — Moderate** | Limited impact, service remains largely operational; workaround exists or error scope is narrow | Sample of affected customers, degree of degradation, and workaround effectiveness |
| **SEV4 — Minor** | Minor glitch with no material impact on production users; routine non-production/test environment issues | Scope confirmation, evidence of no spill into production, and service stability |

This table **only describes classification principles** and intentionally avoids assigning fixed thresholds such as "over 20% of users = SEV1". Each service has different SLOs, traffic, audiences, and obligations; official thresholds must be defined, tested via simulated incidents, and approved within the organization.

In particular, **security or data integrity incidents** can be very severe even when only a few users are initially involved. Whenever there is potential exposure of personal data, destructive data operations, or fraud, trigger the security/legal workflow per the dedicated runbook; do not rely solely on the percentage of affected users to lower the level.

### 2.3. Current Severity and Peak Severity

During a prolonged incident, it is best to separate two fields:

- **`severity_current`:** The impact level assessed at the time of the update. When a rollback takes effect, the current level may decrease; any change requires evidence and an accountable owner.
- **`severity_peak`:** The highest severity level that occurred during the incident. This field supports statistics, post-incident communication, and learning from incidents, so it is never erased when the service recovers.

Some organizations keep an incident's severity label unchanged from declaration until closure and record recovery status in a separate field. Either approach is acceptable if the runbook defines it clearly. What matters is **never erasing impact history** because a label was lowered during handling.

## 3. Assessing Priority Based on Action Urgency

Priority answers: **if the next action is delayed by 5, 15, or 60 minutes, what could happen?** The coordinator needs to evaluate both current impact and the losses that could arise from delay.

A useful reasoning checklist:

- **Degree of ongoing harm:** High severity usually drives priority up, especially when the service is still failing broadly.
- **Rate of deterioration:** Rollout is expanding, queues are growing exponentially, data is being written incorrectly, or errors are cascading to dependent services.
- **Hard deadlines:** Financial close, trading session cutoff, committed recovery time window, or time remaining before the next release makes rollback harder.
- **Irreversibility of loss:** An action to prevent data loss is usually more urgent than performance optimization, even if few users currently notice errors.
- **Availability of fast mitigation:** Halting a rollout or shifting traffic may be prioritized immediately because it prevents major damage at low cost; root cause investigation can wait until stability is restored.
- **Dependencies and response capacity:** An action that unblocks multiple teams or requires a single specialist may need to happen early. The IC must balance this against competing incidents.

### 3.1. Reference Priority Scale

| Illustrative Level | Operational Meaning | Example Actions |
|---|---|---|
| **P0 — Immediate** | Cannot wait for the next handling cycle; requires prioritizing available resources and considering pausing other work | Cut traffic to faulty version, disable data-corrupting writes, activate emergency response procedure |
| **P1 — Very Urgent** | Needs handling within the active response session; has a near-term deadline or significant risk | Restore integration channel before reconciliation cutoff, create workaround for critical customer group |
| **P2 — Planned Priority** | Important, but can be scheduled once the situation is under control; assign clear owner and due date | Fix root cause after safe rollback, strengthen missing monitoring |
| **P3 — Normal** | Can be placed in the maintenance backlog, provided relevant commitments are still met | Clean up low-value alerts, improve minor error messages |

**Do not reverse-engineer SLA durations from the names `P0` or `P1`.** Saying "P1 must be resolved in 30 minutes" is only true if the organization explicitly defines it so. Priority establishes **order and urgency**, whereas acknowledgement deadlines, status update cadences, and recovery targets must be defined in separate procedures.

A single incident can have multiple concurrent actions with different priorities: `P0` for blocking corrupt writes, `P1` for restoring reads, `P2` for root cause analysis, and `P3` for tooling cleanup. When recording "incident priority", clarify whether it refers to **overall response priority** or **the priority of a specific work item**.

### 3.2. Relationship Between the Two Scales

| Current Severity | Typical Response Priority While Incident Is Active | Exceptions to Consider |
|---|---|---|
| SEV1 | P0 | Once recovery is confirmed, the priority of **post-incident tasks** may be P1/P2; peak impact remains SEV1 |
| SEV2 | P0 or P1 | P0 if errors are rising rapidly, data is impacted, or action cannot wait for the next gate |
| SEV3 | P1 or P2 | P0/P1 if an immediate action can prevent spread, or an irreversible deadline is approaching |
| SEV4 | P2 or P3 | P1 if a minor issue blocks a critical recovery measure needed for production |

This table is a **starting point for discussion**, not a fixed `priority = f(severity)` formula. Two incidents both rated `SEV2` may compete for resources yet carry different priorities because their rate of spread, deadlines, data risk, and mitigation feasibility differ. High priority is not an automatic reason to "upgrade" severity when current impact has not changed.

## 4. Analyzing Commonly Confused Scenarios

### Scenario A — High Impact, Immediate Response Needed

Over 12 minutes, 42% of production payment transactions fail following a new deployment; no fallback payment channel exists. Both the error dashboard and incomplete orders are rising.

- **Proposed severity:** `SEV1` because the critical payment journey is impacted on a broad scale.
- **Response priority:** `P0` because every minute of delay continues to lose transactions.
- **Actions:** IC declares the incident, orders rollout halt/rollback per runbook, assigns someone to verify transaction success rate recovery, and assigns a communications lead to notify stakeholders.
- **Update criteria:** Compare error rates, orders, and payment flows pre- and post-rollback; do not close the incident just because a single pod turned green.

**Key takeaway:** Both labels are high, yet for different reasons: `SEV1` because of *harm currently occurring*; `P0` because *we cannot wait to stop ongoing loss*.

### Scenario B — Small Current Impact, Very High Risk of Rapid Growth

A new canary receives only 0.3% of traffic and causes errors in a small subset. The traffic distribution system will automatically ramp the percentage to 100% in 4 minutes unless stopped.

- **Provisional severity:** `SEV3` based on measured error scope with no broader spread observed yet.
- **Priority of the action "halt rollout ramp":** `P0` due to the 4-minute deadline and very high likelihood of the incident expanding dramatically.
- **Actions:** Freeze the rollout first, confirm actual traffic has stopped increasing, then collect logs and evaluate the entire user cohort.
- **Update criteria:** If errors already appear outside the canary, re-evaluate severity; do not keep the initial label simply to avoid escalation reporting.

**Key takeaway:** Priority can far exceed current severity when an early decision prevents a major incident.

### Scenario C — Narrow Scope, Close to Business Deadline

About 4% of reconciliation reports for a partner group have failed to export. The core service remains healthy and the batch can be rerun, but only 20 minutes remain before the partner's report ingestion cutoff.

- **Provisional severity:** `SEV3` if impact is confirmed narrow with no data corruption or loss.
- **Response priority:** `P1` because further delay could miss a committed deadline; verify penalty/impact with the business owner.
- **Actions:** Prioritize safe retry, verify idempotency to avoid duplicate issuance, confirm full receipt by the partner, and prepare a communication plan.
- **Update criteria:** If missing the deadline causes substantial harm, or reconciliation errors are widespread, reclassify severity based on actual impact.

**Key takeaway:** Urgency is not necessarily proportional to the percentage of errors at a single moment.

### Scenario D — Incident Recovered, Follow-Up Work Less Urgent

A login incident left 65% of users unable to access the system for 38 minutes. After rollback, login success rate returned to baseline, queues drained, and the on-call team verified stability across the observation window specified by the runbook.

- **Historical peak severity:** `SEV1`.
- **State:** `resolved` once recovery criteria, business confirmation, and communications are complete.
- **Priority of follow-up actions:** `P2` for the postmortem and root cause fix, **provided** no urgent recurrence risk remains and internal timelines allow.
- **Actions:** Record impact metrics, hold a blameless postmortem, prioritize recurrence-prevention work by risk, and track owners.

**Key takeaway:** Ending the active response phase changes the *priority of remaining work*; it does not alter impact history.

### Scenario E — Few Users Affected, High Risk of Data Loss

One tenant discovers records being overwritten incorrectly each time a scheduled job runs. Although the affected surface is small, the data may be unrecoverable and the next job run is imminent.

- **Severity:** Must be evaluated by **data integrity and recoverability**, rather than mechanically applying "few users = SEV3"; this may be SEV1/SEV2 per policy.
- **Priority of locking the job / securing writes:** `P0` if there is risk of continued data destruction.
- **Actions:** Stop the faulty write source, preserve evidence, identify backups/snapshots, and coordinate with data or security owners.
- **Update criteria:** Verify affected record scope, recoverability, post-recovery integrity, and notification obligations.

**Key takeaway:** User volume is one indicator, not the sole measure of severity.

## 5. Triage Workflow: Assigning Both Labels Without Slowing Response

Upon receiving an alert or user report, on-call responders can follow this cycle:

```mermaid
flowchart TD
    A["Receive signal and verify incident"] --> B["Measure current impact, record unknowns"]
    B --> C["Assign provisional severity and confidence"]
    C --> D["Assess spread rate, deadlines, harm if delayed"]
    D --> E["Assign priority to response actions"]
    E --> F["IC delegates, mitigates, and communicates"]
    F --> G{"Did impact or risk change?"}
    G -->|"Yes"| B
    G -->|"Not yet"| H["Monitor, verify recovery, send periodic updates"]
    H --> G
```

**Step 1 — Verify impact:** Ask "Who is affected? Which task is failing? Since when? Where is the evidence?" Use telemetry and real reports; avoid concluding from a single log line. If scope is not yet known, record `unknown` alongside a specific investigation action.

**Step 2 — Assign provisional severity:** Use the organization's scale, recording rationale and confidence level. For example: "Provisional `SEV2` — login failing in one region, estimated 22% of requests; checking other regions." Record who made the decision; do not wait for complete data when response is needed.

**Step 3 — Assign priority to the most critical action:** Ask "What opportunity is lost if we delay further? Which measure reduces impact fastest and safest?" Set priority for rollback, failover, feature disablement, write throttling, or support coordination based on reality; document the reason if priority is higher or lower than severity would suggest.

**Step 4 — Establish Incident Command:** Once declaration thresholds are met, the IC confirms labels and roles; coordinates technical responders, timeline scribe, and communications lead per organizational process. Business owners supply customer impact, contract, and deadline context; technical staff are responsible for evidence and mitigation.

**Step 5 — Mitigate and update:** Favor actions that are **safe, reversible, and reduce loss** where feasible. Verify outcomes via business and technical metrics, then re-evaluate both severity and priority at key milestones: new rollout, regional spread, successful mitigation, recurrence, or approaching critical deadlines.

**Step 6 — Verify recovery:** Define `resolved` criteria during response—for example, payment success rate back to baseline, backlog safely drained, and no further corrupt writes. Then shift priority toward root cause investigation, postmortem, runbook upgrades, and drills.

Do not let a debate over "is this SEV2 or SEV3?" delay an urgent harm-prevention action. You can record **provisional SEV, P0 for rollback**, along with a re-evaluation checkpoint; the IC makes the call and documents the basis.

## 6. Documenting and Communicating to Avoid Misunderstandings

A good update separates **impact** and **what is being done** into two distinct parts. Hypothetical example:

> **14:08 ICT — Incident Under Investigation**
>
> - **Current SEV:** SEV3 (estimated 0.3% canary traffic failing; no impact observed outside canary).
> - **Response Priority:** P0 — halt automated traffic ramp before 14:12 ICT.
> - **Action / Owner:** On-call pausing rollout; IC confirming via traffic dashboard.
> - **Uncertainties:** Error status on mobile and small tenant cohorts.
> - **Next Update:** Once rollout halt is confirmed, following the runbook communication cadence.

For customer communications, express verified impact and mitigation measures in plain language; never expect customers to decode `P0`. Inside the response room, priority helps executors understand **which action goes first**. For leadership and business owners, severity alongside confidence level helps gauge impact and decide whether to trigger additional notifications/reporting.

An incident record can store fields separately as follows; values are **illustrative examples**, not a mandatory schema:

```yaml
incident_id: INC-EXAMPLE
state: investigating
severity_current: SEV3
severity_peak: SEV3
severity_evidence: "0.3% canary traffic failing, last 5 minutes data"
severity_confidence: medium
response_priority: P0
priority_reason: "Automated traffic ramp in 4 minutes; must halt rollout before then"
next_action: "Pause rollout and verify actual traffic percentage"
incident_commander: "on-call IC"
next_update: "After confirming rollout has stopped"
```

The timeline must record **who decided, when, and from what evidence**, especially for SEV upgrades/downgrades and priority changes. Never delete prior decisions: these changes show how the response team's awareness improved. In a blameless postmortem, analyze why the data available at the time led to that decision, rather than blaming individuals based on hindsight.

## 7. Coordinating Multiple Incidents and the Handling Lifecycle

### 7.1. When Multiple Incidents Compete for Resources

Suppose Incident A is slowing search for 20% of users but has a fallback cache; Incident B currently affects a narrow storage group, yet a process is about to overwrite unrecoverable data. The IC should not simply look at user counts and send the whole team to A. They must verify the severity of **data harm** in B, assign immediate priority to block the writes, and assign someone to monitor A to ensure it does not worsen.

When priorities are tied, use published tie-breaking criteria: cost of delay, safe rollback feasibility, cross-system dependencies, time to deadline, and available capacity. If an incident must be temporarily deferred, retain an owner, an update channel, progression alerts, and a review timestamp. Never assume low priority means **no monitoring needed**.

### 7.2. As an Incident Transitions Across Phases

| Phase | Severity to Reflect | Priority to Reflect |
|---|---|---|
| Detection and investigation | **Provisional** current impact level, with unknowns noted | Verification or spread-prevention actions needed first |
| Mitigating | Update per actual impact, preserving historical peak | Rollback, failover, write throttling, business restoration |
| Impact reduced, monitoring | Assess remaining impact; list unmet recovery conditions | Verification monitoring and handling remaining backlog/risk |
| Resolved | Preserve peak severity and final impact report | Priority of postmortem, root cause fix, recurrence prevention |
| Postmortem and drills | Use historical severity to analyze trends and control gaps | Rank improvements by recurrence risk, cost, and mitigation effectiveness |

If an issue recurs during monitoring, reopen the incident or declare a new one per policy, then recalculate **current severity and response priority**. Never use the lowered priority of a postmortem ticket to dictate response speed for a recurrence.

## 8. Common Classification Mistakes and Fixes

| Mistake | Why It Causes Harm | Runbook Fix |
|---|---|---|
| "An executive reported it so it must be SEV1" | Mixes business escalation authority with objective impact | Record impact per data; state separate deadline/priority if needed |
| "SEV3 cannot be P0" | Misses the window to stop spread or data loss | Allow justified exceptions: risk, deadline, harm-prevention action |
| "Rolled back, so erase SEV1" | Loses history and skews post-incident reporting | Keep `severity_peak`; use recovery state and follow-up task priority |
| "No metrics yet, pick SEV4" | Underestimates risk when telemetry is missing | Assign provisional label, record confidence, assign verifier and review time |
| "Everything is P0" | Loses ability to sequence work, burns out on-call | Define evidence-based P0 criteria; review decisions post-incident |
| "Service returns HTTP 200 so it's resolved" | Corrupt data, backlog, or failed transactions may remain | Verify both business and technical recovery criteria before closing |
| "Severity = recovery SLA" | Conflates impact description with time commitment | Record severity, priority, response deadline, and recovery target separately |
| "Lowering priority without announcement" | Participants lose alignment; urgent tasks may be forgotten | IC logs reason, timestamp, owner, and updates the incident channel |

## 9. Quick Check Before Finalizing a Decision

At every triage or major update, the on-call / IC should self-check:

- **Impact:** Who is affected, what evidence confirms it, what are the scope and duration? Are there data, security, or contractual obligations needing special assessment?
- **Severity:** What are the current level and the highest level ever reached? Is the label provisional or confirmed? When will it be re-evaluated?
- **Priority:** Which specific action must happen first? What is lost if delayed? Can spread be halted or safely mitigated right now?
- **Coordination:** Who is the IC, who executes the action, who verifies effectiveness, who communicates, and when is the next update?
- **Recovery:** What criteria prove users and data are truly stable? How is root cause work prioritized after the incident ends?

In response drills, intentionally introduce one scenario with **small impact about to spread rapidly** and one with **large impact already isolated**. Ask participants to explain their severity and priority choices separately, communicate changes to the IC, and check whether the runbook gives clear enough guidance. Drill results help refine declaration thresholds, communication cadences, and escalation workflows.

**Key takeaway:** Assess severity by *evidenced impact*; assess priority by *the consequences of delaying action*. Both labels can be high together, low together, or different. Always document the rationale, monitor progression, and update decisions across the incident lifecycle.
