# Phases from Detection to Confirmed Recovery and Incident Closure

A service can fail even while the system is still running: users cannot complete checkout, the order processing queue grows continuously, or newly written data does not appear where it needs to be read. Incident management is the coordinated process to **restore an acceptable user experience and service level in the shortest possible time, while controlling risk and recording evidence**.

Within the scope of **DEVOPS_INCIDENT_MANAGEMENT**, this lesson walks through the full lifecycle from detecting anomalous signals, assessing impact, declaring an incident, establishing Incident Command, investigating and mitigating, to confirming recovery and closing the incident. Emergency communication, blameless postmortems, runbook improvements, and drills are activities tied to those milestones.

**Objectives after this lesson:** identify the current state of an incident, the accountable owner, and the state transition conditions; distinguish "mitigation applied" from "recovery confirmed"; know what evidence must be present before closing an incident.

## 1. Starting with a Common Language

| Concept | Operational Meaning | Example |
|---|---|---|
| **Event** | A recorded change or observation; may not require action. | A pod restarts once. |
| **Alert** | A signal exceeding a monitoring condition that requires human or automated inspection. | HTTP 5xx request rate increases abnormally. |
| **Incident** | A service disruption or degradation requiring coordinated response; may be detected from an alert, customers, or internal teams. | Many users cannot complete checkout. |
| **Impact** | Who is affected, which functionality, where, for how long, and to what extent. | 25% of checkout transactions in region A failed over 10 minutes. |
| **Mitigation** | An action that reduces immediate impact, possibly without resolving the root cause. | Disabling a new feature via a feature flag. |
| **Recovery** | User experience, business flows, and service metrics return to acceptable levels. | Checkout succeeds steadily and the queue has drained. |
| **Resolution/closure** | Recording that recovery has been confirmed, ending emergency coordination, and handing off follow-up work. | Incident Commander approves closure after the observation window. |
| **Postmortem** | Post-incident analysis to learn and prevent recurrence, without blaming individuals. | Analyzing the conditions that allowed a faulty deployment to pass testing. |

**An incident is not synonymous with an alert.** An alert can be noise; conversely, customer reports can establish an incident even when the monitoring system has not fired an alarm. **Fixing the root cause** is also not always a prerequisite for recovery: you can recover quickly via rollback and fix the underlying design flaw afterward.

In practice, phases **can repeat or run in parallel**. Engineering teams mitigate and investigate at the same time; when a new measure fails, the incident can return to the response phase. The diagram below illustrates key checkpoints, not a rigid linear process.

```mermaid
flowchart TD
    A[Signal detected] --> B[Assess impact and triage severity]
    B --> C{Declare an incident?}
    C -->|Not yet, keep monitoring| A
    C -->|Yes| D[Declare and establish Incident Command]
    D --> E[Investigate in parallel with mitigation]
    E --> F[Observe after action]
    F --> G{Impact gone and stable?}
    G -->|No| E
    G -->|Yes| H[Verify recovery across multiple signals]
    H --> I{Meets closure criteria?}
    I -->|No| E
    I -->|Yes| J[Notify, close, and hand off]
    J --> K[Postmortem, preventive actions, drills]
```

## 2. Detection: Recognizing Impact as Early as Possible

Detection sources typically include automated monitoring, synthetic checks, user feedback, customer support, and dependent service teams. The best signal answers the question **"Are users currently being affected?"** rather than merely indicating that a component has a technical anomaly.

For a checkout system, priority signals include:

- **User-facing SLIs:** checkout success rate, API error rate, p95/p99 latency, timeout rate.
- **Business flow indicators:** failed transaction count, stuck orders, unprocessed events, queued message age.
- **Infrastructure and dependency indicators:** CPU saturation, database connections, payment gateway call errors, recent configuration changes and deployments.
- **Real-world reports:** support tickets, customer feedback, alerts from third-party providers.

Infrastructure metrics assist investigation but do not always reflect severity. High CPU while a batch job runs as designed is not necessarily an incident; normal CPU while all checkouts fail is a critical incident.

### What to Do When Receiving a Signal

1. **Record the detection time** and signal source; distinguish detection time from when the impact actually started if it can be estimated.
2. **Validate quickly with an independent source**, such as an error-rate chart combined with an end-to-end test transaction or customer tickets. Do not wait to know the root cause before acting.
3. **Scope the initial impact:** service, deployment region, user group, version, transaction type; explicitly note unknowns as well.
4. **Identify the responsible responder** according to the on-call schedule and escalation rules. Unacknowledged alerts must escalate automatically if they exceed the response limit.

Example of a proper initial log: "09:00: detected `POST /checkout` error rate rising from 0.2% baseline to 18%; impact appears to have started around 08:57; not yet known whether it is related to the 08:55 deployment." Saying "the database is broken" at this point is only a hypothesis, not a conclusion.

### Measuring Time Consistently

| Timestamp | Interpretation |
|---|---|
| **Impact start** | When the impact began; may be refined later. |
| **Detected** | First time the system or a human recognized the incident signal. |
| **Acknowledged** | On-call responder accepts ownership of handling the signal. |
| **Mitigated** | Impact drops significantly following a response action. |
| **Recovered/Resolved** | Sufficient evidence to confirm the service has recovered. |
| **Closed** | Incident coordination ends and follow-up work has assigned owners. |

MTTD (mean time to detect) and MTTA (mean time to acknowledge) can be calculated from these milestones; **recovery time** should use one consistent definition across the organization, such as from *impact start* to *recovered*. Do not add or subtract timestamps that share the same name but have different definitions across reports. If the exact start time is unknown, mark it as an estimate.

## 3. Impact Assessment, Severity Classification, and Incident Declaration

**Triage** is assessing quickly enough to decide urgency, mobilization scope, and initial actions. In the first minutes, incomplete data is normal; severity can be upgraded or downgraded as new evidence emerges. Prioritize protecting users over debating severity labels for too long.

Minimum information to gather:

| Question | Useful Evidence |
|---|---|
| Who is affected? | Number/percentage of users, key customers, affected regions, or tenants. |
| What capability did users lose? | Unable to log in, unable to pay, data displayed slowly or inaccurately. |
| Degradation level and trend? | Success rate, failed transaction count, whether errors are rising or falling, blast radius. |
| Is there a workaround? | Backup payment channel, region failover, rollback, disabling the faulty feature. |
| Risks beyond downtime? | Data loss or corruption, security, contractual and legal impact. |
| Information confidence? | Verified, speculative, or no data yet. |

The *reference matrix* below must be calibrated by the operations team according to their SLOs, product, service hours, and commitments:

| Level | Typical Indicators | Response Approach |
|---|---|---|
| **SEV1 – critical** | Core business flow down broadly; significant risk of data loss/corruption; no effective workaround. | Declare immediately, assign Incident Commander, mobilize relevant teams, and communicate continuously. |
| **SEV2 – high** | A substantial portion of users or critical functionality degraded; mitigation options may exist. | Declare, establish coordinator and update cadence, prioritize recovery. |
| **SEV3 – moderate** | Limited scope, contained impact, and viable temporary workaround. | Assign clear owner, monitor/escalate if scope expands. |

Some organizations use P1/P2/P3 or other names; **do not assume SEV1 equals P1** if internal policy defines them differently. When in doubt about whether an incident will spread, you can **temporarily classify higher and reassess** to avoid understaffing during the critical phase.

### Conditions for Declaring an Incident

Declare when impact has crossed or is likely to cross the organization's response threshold, or requires multi-team coordination and controlled communication. Do not wait to identify which layer holds the bug. The initial declaration notice must include **incident ID**, provisional severity, impact description, timestamp, coordination channel, Incident Commander, and next update time.

Example:

> `INC-2026-041` — SEV2 (provisional). Since around 08:57, many checkout requests in region A have been failing; current error rate is around 18%. Cause not yet identified. IC: on-call operations. Verifying scope and mitigation options; next update at 09:15.

## 4. Establishing Incident Command and Coordination Cadence

When multiple parties are involved in a response, appointing **one unified coordinator** usually saves more time than having everyone troubleshoot independently. Roles can be combined by one person in a small team, provided responsibilities and handoff times are clear.

| Role | Primary Responsibilities | What to Avoid |
|---|---|---|
| **Incident Commander (IC)** | Maintain the big picture, set priorities, delegate, manage risk, decide phase transitions, and declare recovery/closure. | Getting pulled into detailed debugging and neglecting coordination. |
| **Operations/Technical Lead** | Lead technical investigation, organize execution teams, propose and verify mitigations. | Making multiple conflicting production changes unilaterally. |
| **Communications Lead** | Maintain accurate notifications for the right audience, timing, channels, and certainty level. | Stating a cause without evidence. |
| **Scribe/Timeline keeper** | Record timestamps, decisions, actors, outcomes, and evidence links. | Letting events exist only on voice calls. |
| **Subject-Matter Experts (SME)** | Provide expertise on database, network, application, vendors, security, etc. | Being pulled into too many channels without a coordinator. |

For a SEV1/SEV2, the IC typically opens a dedicated incident channel and bridge call; maintains a **single source of status truth** covering the current issue, impact, active actions, owners, and update schedule. The IC has the authority to freeze non-urgent changes if they increase risk or disrupt incident observability.

An effective update loop can follow the cadence: **current status → hypothesis/evidence → next action → owner → check deadline**. A 10–15 minute cadence for severe incidents is just an example; actual intervals must follow team policy and customer needs. Any major change in impact level, severity, or recovery plan must be communicated immediately without waiting for the scheduled update interval.

**IC handoff** must have explicit confirmation from the incoming IC, a status summary, active actions, open risks, and the next update time. A title on an on-call roster without someone actively steering is a process failure point.

## 5. Investigation and Mitigation: Prioritizing Verified Impact Reduction

During an active incident, engineering teams typically pursue two parallel tracks:

1. **Impact mitigation:** restore a working path using available mechanisms, prioritizing small, fast, reversible, and observable changes.
2. **Root-cause investigation:** correlate dashboards, logs, traces, recent changes, dependency health, and hypotheses to find a fitting explanation.

Do not delay safe mitigation just to find the root cause. At the same time, "there was a recent change near the error time" is only correlation, not sufficient proof of causation.

### Common Response Options

| Measure | Appropriate When | Risks to Check |
|---|---|---|
| **Rollback** version/config | Errors appeared after a change and the previous version ran stably. | Backward-incompatible schema/database, mutated data, caches, or jobs already executed. |
| **Disable via feature flag** | A new feature can be turned off independently without harming core paths. | Whether the flag covers all call paths; whether in-flight transactions exist. |
| **Reroute/failover** | A backup region or dependency has sufficient capacity to serve traffic. | Data synchronization, split-brain, standby capacity, cross-region latency. |
| **Rate limit/circuit breaker** | A degraded dependency is cascading errors to the rest of the system. | Which users get blocked; whether retries add extra load. |
| **Scale resources** | There is evidence of capacity saturation and scaling actually addresses the bottleneck. | Overloading downstream dependencies; cost and connection limits. |
| **Graceful degradation mode** | Minimal core functionality can be kept running while non-essential parts pause. | Business behavior discrepancies; accurate user messaging. |

Before any production change, the IC/Technical Lead should ask: **What is the expected impact? Who executes it? How will we know it worked? When do we stop or revert?** For actions carrying data-loss risk, appropriate approvals and runbooks must be followed even during emergencies.

### Auditable Action Loop

```text
Hypothesis: The new checkout routing path is increasing 5xx errors in region A.
Evidence: Errors rose after the 08:55 deploy; traces show timeouts on the new branch.
Action: Disable the new routing branch via the existing feature flag.
Owner: Application on-call; IC confirms scope and rollback plan.
Expectation: Error rate drops back to operational threshold within 5 minutes.
Observe: 5xx, p95 latency, payment success rate, stuck job count.
If failed: Revert the flag, broaden dependency investigation, or roll back.
```

Perform **one controlled change and then observe**, unless urgency forces simultaneous actions. If multiple teams modify the same service at once, it becomes very difficult to tell which action helped or harmed.

Observational commands that can be used in a Kubernetes environment (examples only; replace namespace and workload names as appropriate):

```bash
kubectl -n production get deploy checkout-api
kubectl -n production rollout history deployment/checkout-api
kubectl -n production rollout status deployment/checkout-api
kubectl -n production get pods -l app=checkout-api
```

These commands inspect rollout state and history; **they do not prove the service has recovered for users**. Decisions to roll back, change configuration, or toggle flags must follow each system's runbook and controls.

## 6. Successful Mitigation Does Not Equal Recovery

**Mitigated** means the action reduced the impact—for example, error rate dropped from 18% to 0.4%. However, errors might persist in a low-traffic region, stuck transactions might remain unprocessed, queue memory might keep growing, or users might still not receive confirmation emails. Therefore, separate three questions:

1. **Did the action have an effect?** Relevant metrics moved in the right direction after the action, with no severe side effects.
2. **Has the service returned to an acceptable state?** All SLIs and core business flows meet the agreed recovery criteria.
3. **Is the recovered state stable enough to end emergency mode?** Criteria are met over a reasonable observation window, with no unhandled backlog or immediate risk.

This distinction is especially critical for asynchronous systems. An API may return HTTP 200 while a message queue holds millions of pending tasks, preventing business outcomes from reaching users. For data systems, a "healthy service" that reads stale or out-of-sync data is likewise not recovered.

## 7. Confirming Recovery with Predefined Criteria and Multiple Signals

Ideally, the runbook or service standard defines **recovery verification criteria** before an incident occurs. If not, the IC and engineering team must explicitly state concrete criteria during the response rather than relying on a gut feeling that things "look okay."

### Illustrative Criteria Set for the Checkout Service

| Signal Group | Illustrative Verification Condition | Purpose |
|---|---|---|
| **Availability** | Checkout error rate below 1% continuously for at least 15 minutes across regions with representative traffic. | Avoid closing on just a few improved data points. |
| **Performance** | p95 latency returns to acceptable operational range, with no abnormal timeout spikes. | Catch cases where 5xx errors stop but responses are too slow. |
| **Business flow** | End-to-end transactions succeed; order counts and payment results reconcile accurately. | Confirm users can complete the primary flow. |
| **Background processing** | Queue depth and message age return within acceptable limits; failed transactions are retried or routed to dedicated handling. | Detect lingering consequences after the API recovers. |
| **Scope** | All affected regions, versions, tenants, and transaction types are checked. | Avoid missing the "long tail" of the incident. |
| **Stability** | No recurrence signals during the observation window; dashboards and alerts are trustworthy. | Prevent premature closure. |

Thresholds like **1% and 15 minutes are purely educational examples**, not universal standards. Low-traffic systems may require longer windows, active probing, or sample transaction checks rather than extrapolating from a few requests. You must also distinguish error rate over *all requests* from error rate on a specific small business step.

### Verification Process

1. **Establish before-and-after evidence:** dashboard snapshots or query links, time the action took effect, metrics from multiple sources.
2. **Test the user path:** synthetic transactions, end-to-end business flows, checking previously affected user cohorts; do not rely solely on `/health` checks.
3. **Check lingering consequences:** backlogs, retries, dead-letter queues, duplicate transactions, data reconciliation, and customer support reports.
4. **Observe across a stability window:** duration matched to traffic profile, processing cycles, and SLOs; pay attention to low-request regions or detection lag.
5. **Obtain confirmation from required owners:** Technical Lead validates metrics, Operations verifies infrastructure/dependencies, and business or support teams verify customer impact when needed. The IC makes the decision and records the rationale.

**If criteria are not met, continue responding or monitoring with a clear owner.** Never flip status to "resolved" simply because a rollback finished or one chart turned green.

## 8. Incident Closure: Ending Coordination While Retaining Accountability

Incident closure is an **evidence-backed operational decision**, not merely changing a ticket status. The decision maker is usually the IC per organizational policy, after teams confirm recovery and remaining work is assigned.

Pre-closure checklist:

- [ ] User and business impact has ended according to documented criteria.
- [ ] Service and critical dependencies remained stable across an appropriate observation window.
- [ ] Backlogs, unreconciled data, retryable errors, or special customer cases have been handled **or** have clear follow-up tickets, owners, and due dates; remaining impact is never hidden.
- [ ] Start, detection, declaration, mitigation, confirmed recovery, and closure timestamps are recorded; uncertain timestamps are annotated.
- [ ] Actions taken, outcomes, chart/log links, and key decisions are in the timeline.
- [ ] Stakeholders received a **recovery notice** with scope, timestamp, actual state, and required actions (if any).
- [ ] Owners are assigned for the postmortem, open issues, long-term fixes, and runbook/alert improvements.

One organization may use states like `Investigating → Identified → Monitoring → Resolved → Closed`; another may use `Declared → Mitigated → Recovered → Closed`. **State names depend on the tool; the transition conditions are what matter.** In particular, `Resolved` (service recovered) can precede `Closed` (documentation and handoff completed).

If the issue recurs during the monitoring window, return to active response and update the existing record per policy. If it recurs after closure, whether to reopen the incident or file a newly linked incident depends on internal rules, but always preserve the link for trend analysis.

### Post-Incident Work Continues After Closure

Blameless postmortems focus on **system conditions and decisions made in the context of available information at the time**—for example, missing compatibility tests, alerts measuring only CPU instead of checkout success rate, or unclear steps in a rollback runbook. Outputs should include concrete actions with owners and deadlines: adding synthetic checks, adding canary guardrails, improving escalation times, or running region-failover drills. **You do not need to wait for every preventive action to finish before closing incident coordination**, but you must track them to completion.

## 9. Communication as a Lifecycle-Wide Workstream

Technical responders need uninterrupted time to restore the service; affected stakeholders also need to know the status and when the next update will arrive. Assigning a **Communications Lead** prevents individual engineers from giving conflicting replies or leaving stakeholders in prolonged silence.

| Timing | Content to Communicate | Typical Audience |
|---|---|---|
| **Declaration** | Affected functionality, certainty level, estimated start time, investigating, next update time. | Response team, customer support, stakeholders; customers if policy requires. |
| **Active response** | Current impact, knowns/unknowns, mitigation being tried, changes in impact level. | Internal channels and status page if appropriate. |
| **Mitigated / monitoring** | How the service improved, what remains unstable, further observation window. | Parties who received the initial notice. |
| **Recovered** | Restored functionality, confirmation time, residual impact, or actions users need to take. | Customers and relevant stakeholders. |
| **Post-incident** | Summary of verified cause, lessons learned, improvement actions, and publication progress per policy. | Internal teams, partners, or customers depending on commitments. |

Example update when **root cause is unknown**:

> 09:15 — We are continuing to investigate checkout errors affecting a subset of users in region A. Engineering has isolated the routing flow, is applying a mitigation, and is monitoring transaction success rates. Final root cause is not yet confirmed. Next update at 09:30.

Example update **while verifying recovery**:

> 09:20 — Error rates dropped significantly following a configuration change. We are verifying end-to-end transactions and clearing queued tasks; the incident remains in monitoring status. Next update at 09:35.

Example **recovery** notice:

> 09:43 — Checkout flows in region A were confirmed recovered at 09:38 following an observation window and transaction verification. Queued tasks have been processed per procedure; engineering is continuing root-cause analysis and improving deployment controls.

Do not announce a fix ETA without basis; if an ETA is required, label it clearly as **estimated and subject to change**. In all communications, describe known impact accurately and avoid absolute phrases like "all customers" when data only covers one region.

## 10. End-to-End Example: Post-Deployment Checkout Incident

Assume a system with a checkout API, external payment gateway, and order recording queue. Baseline 5xx error rate is roughly 0.2%; the on-call team receives an alert for a sudden error spike. The timestamps below illustrate the process only:

| Time | Phase | Action and Evidence | State After Milestone |
|---|---|---|---|
| **08:55** | Context | Deployed new payment routing version to region A. | Incident not yet known. |
| **08:57** | Impact start (estimated) | Checkout 5xx jumps to 18%, transactions fail; log analysis later confirms approximate timestamp. | Service degraded. |
| **09:00** | Detection | SLI alert fires; on-call checks success rate and traces. | Validating. |
| **09:04** | Triage/declaration | On-call confirms impact; opens `INC-2026-041`, provisional SEV2, assigns IC and coordination channel. | Incident declared. |
| **09:08** | Investigation | Discovers errors spiked after deploy and concentrate on the new routing path; treats this as an evidence-backed hypothesis. | Responding. |
| **09:12** | Mitigation | IC approves disabling new routing path via feature flag; Technical Lead monitors impact. | Mitigation deployed. |
| **09:17** | Mitigation assessment | 5xx drops to 0.4%, new transactions succeed; message queue backlog still remains. | Mitigated, not yet resolved. |
| **09:20** | Communication | Sends "monitoring" update; does not declare recovery yet. | Monitoring. |
| **09:34** | Verification | Error rate/latency stable for full window; regions checked, transactions reconciled, and backlog drained. | Sufficient preliminary technical evidence. |
| **09:38** | Confirmed recovery | Technical Lead and business side confirm; IC records recovered timestamp. | Resolved. |
| **09:43** | Closure | Sends recovery notice; compiles timeline, assigns postmortem and alert-improvement owners. | Closed. |

Under the definitions in this example: time from **impact start 08:57 to detection 09:00 is 3 minutes**; time from **detection to acknowledgment/declaration at 09:04 is 4 minutes**; time from **impact start to confirmed recovery at 09:38 is 41 minutes**. These are durations for **a single incident**, not statistical "mean" values across multiple incidents. If the organization measures MTTR from declaration or from detection, the numbers will differ; reports must state the convention explicitly.

The most critical decision point in this example is at **09:17**. Returning 5xx to 0.4% is not enough to close, because the queue still has a backlog and users may not have received results yet. The system is marked recovered only after verifying both synchronous behavior and asynchronous flows plus the stability window.

### Concise Incident Record Sample

```yaml
incident_id: INC-2026-041
severity: SEV2                # Provisional, update if scope changes
summary: Checkout errors in region A
impact_start: '08:57'         # Estimated after reconciling metrics
detected_at: '09:00'
declared_at: '09:04'
mitigated_at: '09:17'
recovered_at: '09:38'         # Metrics, business flows, and backlog verified
closed_at: '09:43'
incident_commander: 'On-call IC'
customer_impact: 'Subset of checkout transactions in region A failed'
mitigation: 'Disabled new routing path via feature flag'
evidence: 'SLI dashboard, traces, E2E transaction results, queue metrics'
follow_up_owner: 'Checkout team'
follow_up: 'Postmortem; canary guardrail; synthetic checkout'
```

In real systems, timestamps should be stored with **explicit date and timezone** (such as ISO 8601) and links to concrete evidence. The record above shortens times to hours/minutes solely for readability.

## 11. Common Process Mistakes and How to Prevent Them

| Mistake | Consequence | Improvement |
|---|---|---|
| Waiting to find root cause before declaring an incident. | Delayed escalation, missing coordination, customers left uninformed. | Declare based on impact and urgency; explicitly note unknowns. |
| Grading severity by CPU or alert count instead of user impact. | Misjudged severity and misallocated resources. | Use SLIs and business flows; evaluate blast radius and duration. |
| No IC or multiple people making simultaneous decisions. | Overlapping actions, missing timeline, poor traceability. | Appoint one IC and clear technical/communications owners. |
| Making multiple production changes without an observation plan. | Cannot tell which change worked; increases secondary risk. | Each action has a hypothesis, owner, success metric, and rollback path. |
| Closing immediately when alerts stop firing red. | Backlog, corrupted data, or a small region still failing. | Verify across multiple signals over a stability window and business reconciliation. |
| Communicating only after reaching a final conclusion. | Stakeholders must guess; creates inconsistent messaging. | Provide periodic updates on knowns, unknowns, and next steps. |
| Postmortem only seeks someone to blame. | Reduces honest reporting; systemic bugs recur. | Analyze conditions, missing safeguards, and measurable corrective actions. |

## 12. Quick Decision Panel for On-Call Responders

During an active incident, use the following chain of questions as an **operational framework**, alongside your organization's specific runbooks:

| If Currently In... | Ask Immediately | Required Output to Advance |
|---|---|---|
| **Detected** | Are users affected? Who has taken ownership? | Verified signal, owner, detection timestamp. |
| **Triaged** | What is the scope, urgency level, and who needs to be paged? | Provisional severity, declare/escalate decision, impact evidence. |
| **Declared** | Who coordinates, who fixes, who communicates, when is the next update? | Incident ID, IC, primary channel, role assignments, update cadence. |
| **Responding** | Which action reduces impact fastest and safest? | Hypothesis, mitigation plan, owner, evaluation/rollback criteria. |
| **Mitigated** | Are any users still failing, or are queues/data unprocessed? | Evidence of reduced impact and list of lingering consequences. |
| **Recovering** | Have all recovery criteria held across a reliable duration? | SLI results, business checks, dependencies, backlog, and owner sign-off. |
| **Resolved** | Have notifications been sent and remaining tasks handed off? | Recovery timestamp, notice, timeline, follow-up items with owners. |
| **Closed** | How do we detect earlier and handle better next time? | Blameless postmortem, runbook/alert updates, and drills. |

**Overarching principle:** triage by **impact**, coordinate by **roles**, mitigate via **verifiable hypotheses**, confirm recovery by **user experience and data**, and only then **close with evidence**. A complete lifecycle both shortens the current outage and builds the data and habits to respond better next time.
