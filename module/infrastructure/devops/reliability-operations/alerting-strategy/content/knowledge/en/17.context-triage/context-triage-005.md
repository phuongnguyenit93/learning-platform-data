# Distinguishing Mitigation Actions from Root Cause Investigation

During an operational incident, two questions often arise at the same time: **What can we do to reduce user impact right now?** and **What caused the system to enter this state?** The first question leads to *mitigation*; the second leads to *investigation*. Both are necessary, but they have different goals, methods, and success criteria.

Within **DEVOPS_ALERTING_STRATEGY**, triage uses actionable operational alerts designed from service health signals, SLIs/SLOs, and user impact. Alert thresholds should track SLO targets; grouping and inhibition reduce noise; routing delivers alerts to the right on-call team; and runbooks plus tests confirm the entire alerting pipeline is usable when an incident strikes.

In an operational alerting strategy, separating these two goals prevents responders from spending time chasing a perfect explanation while errors continue hitting users. A good alert must communicate what symptom is happening, how wide the impact is, which SLO is threatened, which team must respond, and which runbook supports the next decision.

After this lesson, learners can:

- Distinguish symptoms, mitigation actions, immediate causes, and root causes.
- Decide when to prioritize service restoration and when to allocate time to investigation.
- Choose mitigation measures with clear scope, verifiability, and a rollback path.
- Collect evidence to test hypotheses without destroying incident traces.
- Design alerts, routing, and runbooks that help responders carry out both types of work effectively.

## 1. Two Different Goals

### Mitigation Actions

A mitigation action changes operational state to reduce the number of affected users, lower error severity, or stop an incident from spreading. It may fully restore the service, or simply bring the system to a safe enough state while the team continues working.

Examples:

- Rolling back a recently deployed release when errors started right after that release.
- Disabling a failing feature via a feature flag.
- Shifting traffic to a healthy region or cluster.
- Rate-limiting requests, pausing non-essential background jobs, or shedding input load.
- Scaling up workers when queues are backed up and downstream dependencies still have capacity.
- Tripping a circuit breaker to keep one failing service from dragging down others.

Mitigation success is measured by outcomes for the service and users: transaction success rate recovers, latency drops, queues drain, error counts fall, impact scope narrows, and error budget burn rate returns to an acceptable level. A technically completed command does not prove impact has dropped.

### Root Cause Investigation

Investigation seeks an evidence-backed explanation for why the incident occurred. Investigators reconstruct the timeline, identify related changes, inspect logs, metrics, and traces, compare failing requests against healthy ones, and test hypotheses.

Examples:

- Identifying that a release introduced a database query causing table locks.
- Discovering an external dependency responded slowly, holding requests open and exhausting the connection pool.
- Finding that unbounded retries multiplied request volume when a dependency errored.
- Identifying a configuration change that caused workers to run too many concurrent tasks.

Investigation success is an evidence-supported causal chain: which condition appeared first, which component was affected, what mechanism propagated errors to users, and what prevented the system from self-healing. Conclusions may cover immediate causes, contributing factors, and design or operational weaknesses. Never call a spiking chart, a log line, or an overloaded component the "root cause" until causation is proven.

### Why Not Mix the Two Goals?

A mitigation can make symptoms disappear without explaining the cause. Conversely, finding the cause does not automatically restore the service. For instance, knowing a new query overloaded the database does not automatically return failing transactions to normal.

During an active incident, the priority order is usually mitigation first, parallel investigation if enough people are available, and deep investigation after the system stabilizes. This ordering reflects risk and urgency, not a rigid procedure forcing every incident through identical sequential steps.

## 2. Making Decisions Based on User Impact

Do not decide based purely on alert color, CPU, or open alert count. Combine technical signals with user experience, impact scope, and SLOs.

| Observed Situation | Priority | How to Respond |
|---|---|---|
| Users experiencing errors or rising latency, blast radius expanding | Mitigate immediately | Confirm scope, pick a safe measure, and measure outcomes continuously; assign someone else to investigate if possible |
| Severe impact, known and reversible measure available | Mitigate | Execute per runbook, record timestamps and operator, verify metrics after change |
| No user impact seen yet, abnormal signal looks valid | Controlled investigation | Check trends, dependencies, and recent changes; set thresholds to switch to emergency handling if impact appears |
| Impact exists, but planned measure risks data loss or wider outage | Contain risk and seek help | Pick a lower-risk measure, narrow scope, or escalate to an authorized approver |
| Alert looks false or duplicated | Verify signal | Cross-check source metrics and real impact; tune or suppress alerts only after understanding trigger conditions |

Questions that guide the decision:

1. Which users or business flows are affected? Can it be quantified by failed transaction ratio, user count, region, tenant, or outage duration?
2. Is impact growing, shrinking, or steady? Are there signs of spreading to other services?
3. Which SLO is breached or at risk of breaching? How fast is error budget burning?
4. Is there a proven mitigation? What are its scope, risks, and rollback path?
5. Who will investigate while someone else mitigates? If only one person is on call, which task reduces the biggest risk first?

Even if the exact cause is still uncertain, you can act on confirmed symptoms. For example, when checkout failures spike and a payment dependency is timing out, capping retries or switching to a tested fallback can cut impact before knowing exactly why the dependency is timing out.

## 3. Using Service Health Signals and SLOs to Prioritize

### Separate Infrastructure Signals from User Experience

High CPU, rising memory, or pod restarts are useful investigative signals, but alone they do not prove users are impacted. Conversely, a transaction flow can fail even while CPU stays low—for instance, when an external API times out or a certificate expires.

During triage, prioritize layering signals:

- **User outcomes:** success rate of key journeys, failed transaction counts, login or payment success rates.
- **Service quality:** availability, error ratio, latency at relevant percentiles such as p95 or p99.
- **Processing capacity:** saturation, connection pools, queue depth and age, available workers.
- **Dependencies:** errors and latency of databases, message brokers, external providers, or internal services.
- **Recent changes:** releases, configurations, feature flags, traffic shifts, or infrastructure changes.

Signals must be placed in context of time and baseline. Elevated latency during peak hours may be normal; a smaller yet sustained rise on the payment flow can threaten the SLO far more seriously.

### Reading SLOs and Error Budgets

An SLO describes the reliability target users expect over a time window. The error budget is the allowable error portion within that window. When error ratios climb, the error budget *burn rate* shows how quickly the system is consuming that budget.

A high burn rate over a short window can signal a critical incident requiring paging the on-call team. A moderate yet sustained burn rate can also demand attention because total budget will steadily run out. Use multiple time windows to avoid reacting to brief noise spikes while still catching lingering incidents. Specific thresholds must reflect the SLO, evaluation window, and criticality of the user journey.

For example, a service with a 99.9% availability SLO has a 0.1% error budget over the evaluation window. If the observed error ratio jumps several times above the allowed budget, the alert should surface the burn rate, measurement window, and affected journey. Responders can then decide mitigation based on budget consumption and impact evidence rather than absolute error counts alone.

### Alerts Must Provide Context for Action

An actionable alert should help responders quickly answer:

- Which service, environment, region, and business flow has an issue?
- What is the symptom, when did it start, and how is it progressing?
- What is the impact on users and SLOs?
- Where are the relevant dashboards, log/trace queries, and runbook?
- Which team owns the service and who should the alert route to?

Example alert rule metadata (URLs and rule names must be replaced with actual system resources):

```yaml
labels:
  service: checkout
  severity: page
  team: payments-oncall
annotations:
  summary: "Checkout failure rate exceeds SLO threshold"
  impact: "Payment transactions may fail to complete"
  runbook_url: "https://runbooks.example/checkout-errors"
  dashboard_url: "https://monitoring.example/d/checkout"
```

Metadata assists routing and opening the right docs, yet the runbook must still explain how to verify impact and pick an action. An alert saying only "High CPU" or "Pod restart" without indicating why the responder needs to react creates unnecessary investigative churn.

## 4. Triage Workflow: Stabilize First, Explain with Evidence

### Step 1: Confirm the Alert and Establish Impact Scope

Acknowledge the alert so the team knows someone has taken ownership. Acking only confirms handling ownership; it does not mean the incident is fixed.

Inspect source metrics, dashboards, and a sample of logs or traces. Determine start time, affected regions, user cohorts, business flows, and related dependencies. Compare against same-time-of-day baselines where available. Clearly record what is known, what is unknown, and initial hypotheses; avoid presenting hypotheses as facts in incident updates.

### Step 2: Pick a Narrow-Scope Mitigation Action

Prefer measures already validated by runbooks or drills. Choose the smallest change likely to cut impact, pre-define which metrics will evaluate it, and set stop or rollback conditions.

For example, rolling back a release with a clear time correlation and a safe rollback procedure is usually easier to evaluate than simultaneously tweaking database configs, scaling workers, and editing retries. Changing many things at once makes it hard to tell what actually helped and harder to return to a stable state.

Before executing, review specific risks:

- Is rollback compatible with migrated schemas or data?
- Does failover have fresh data and enough capacity?
- Will scaling workers overload the database or dependencies further?
- Are retries bounded, backed off, and safe from traffic amplification?
- Will disabling a feature break another business flow?

If a measure could cause data loss, broad outage, or exceed the responder's authority, escalate and apply lower-risk containment while awaiting a decision.

### Step 3: Measure Outcomes Immediately After Action

Compare before and after the change on the same metrics: success rate, error rate, latency, queue age, affected user count, and burn rate. Check dependency signals too so you ensure the issue did not simply shift from one component to another.

Do not conclude recovery just because the alert stopped firing. Confirm the business flow actually works, key metrics return to acceptable levels, and no side effects appeared. Observe long enough to catch recurring errors. If conditions worsen, stop further changes, revert per plan, or escalate.

### Step 4: Investigate in Parallel or After Stabilization

When enough people are available, assign clear roles:

| Role | Primary Responsibility |
|---|---|
| Incident commander or coordinator | Maintain big picture, set priorities, delegate, and update status |
| Mitigation lead | Execute one controlled change and measure impact |
| Investigator | Build timeline, inspect metrics/logs/traces, verify hypotheses |
| Communications lead | Update stakeholders and users per incident comms process |

In small teams, one person may wear multiple hats, but must make clear when they are making changes versus investigating. Avoid multiple people modifying production simultaneously without knowing about each other's changes.

Investigation should begin with the timeline: when signals first shifted, nearest releases or config edits, when user impact appeared, mitigation steps, and results after each step. Then test hypotheses ordered by likelihood of explaining the symptom and testability with data.

### Step 5: Verify Recovery, Close the Incident, and Track Remaining Work

Once metrics and user journeys stabilize, record recovery time, applied measures, lingering impact, and unverified hypotheses. Incident status can close per organizational process, but investigation or preventive actions must not be forgotten. If the cause remains unknown, create a tracked follow-up item with an owner and due date.

## 5. Investigating Root Cause Without Losing Evidence

A good investigation does not start by guessing a faulty component's name. It starts with a testable question, such as: "Why did checkout timeout rate rise after 10:05 in region A while region B remained normal?"

Commonly useful evidence sources:

- **Metrics:** show trends, timing, and scope of change.
- **Logs:** provide details on specific errors, response codes, request IDs, and execution context.
- **Traces:** show which services a request traversed and where time was spent.
- **Deployment/configuration history:** helps pinpoint changes near the incident start.
- **Dependency telemetry:** helps distinguish failures in the alerted service from failures propagated from upstream or downstream.
- **Business telemetry:** confirms whether technical errors actually broke user journeys.

For each hypothesis, document three parts: supporting evidence, refuting evidence, and next check. Example:

| Hypothesis | Evidence to Look For | What Could Refute the Hypothesis |
|---|---|---|
| New release caused failures | Errors began post-release; error traces/logs concentrated on new version | Old and new versions have identical error ratios under the same conditions |
| Database overloaded | Connection waits, locks, query latency, or saturation rose concurrently | Database remains healthy and error time sits in another dependency |
| External provider timing out | Traces show wait time concentrated in external calls; errors correlate by region or endpoint | External calls respond normally in failing requests |
| Retries amplifying load | Calls per request climbed; retry traffic jumped after initial errors | Retry rate is steady and does not add to total load |

Do not keep users suffering just to gather more evidence. If immediate mitigation is needed, capture observed state safely before changing anything and save the timeline. If an action discards transient data or alters system state, record that fact so investigators understand post-change evidence limits.

Distinguish three levels of conclusion:

1. **Symptom:** what the system is exhibiting, such as rising HTTP 5xx ratio.
2. **Immediate cause:** the closest mechanism producing the symptom, such as connection pool exhaustion because requests waited too long on a dependency.
3. **Root cause or underlying condition:** why that mechanism occurred and went unprevented, such as improper timeouts, unbounded retries, and missing saturation alerts.

An incident report can have multiple contributing factors. Avoid blaming an individual; focus on technical conditions, processes, and safeguards that allowed the incident to happen or persist.

## 6. Practical Example: Checkout Fails After a Release

Suppose after a release, an alert reports checkout transaction failure rate jumped from a low baseline to 8% within minutes. p99 latency climbs, payment SLO burn rate crosses page threshold, and traces show many requests waiting on a call to the payment adapter.

**Mitigation decision:** the responder confirms errors are concentrated on the new version and the runbook confirms rollback is compatible with the current schema. The mitigation lead rolls back that version, logs the start time, and monitors transaction success rate, latency, adapter errors, and burn rate. If rollback cuts errors without fully restoring metrics, the team continues containment per runbook and escalates to the payment adapter owner.

**Parallel investigation:** the investigator compares traces from old and new versions, checking changes in the adapter, timeouts, and retries. They find the new version added a call to an auth endpoint with high latency; overly long timeouts caused requests to hold connections, while retries multiplied calls. This conclusion must be confirmed with config, traces, and controlled tests—not temporal correlation alone.

**Recovery verification:** after rollback, transaction success rate and p99 return near baseline; burn rate drops. The team continues monitoring for an agreed window and checks for lingering backlogs or transactions in unknown states. The incident is marked recovered when user and SLO criteria are met; investigation continues to fix timeouts, cap retries, add tests, and improve alerting.

In this example, rollback is mitigation; discovering the new call and timeout/retry settings is investigation. Both can run concurrently, but their outcomes are evaluated by different criteria.

## 7. Practical Example: Queue Grows Without Transaction Errors Yet

An alert reports the age of the oldest message in a queue is rising steadily. The ingest API still succeeds and there is no evidence yet of lost user transactions, though certain background tasks have completion deadlines.

First, the responder identifies task types in the queue, processing SLAs, enqueue/dequeue rates, and database capacity. If workers are short yet the database has spare capacity, stepping up worker count may shrink the backlog. If the database is already saturated, adding workers can make things worse; throttling producers or pausing non-essential jobs may be a safer mitigation.

Meanwhile, the investigator checks when the backlog began rising, traffic shifts, processing time per message type, dependency errors, and retry rates. After each change, monitor oldest message age, throughput, processing errors, and database load. Mitigation's goal is keeping tasks within SLA and protecting dependencies; investigation's goal is explaining why processing capacity stopped keeping up with traffic.

## 8. How Grouping, Inhibition, and Routing Support Triage

When a dependency fails, dozens of child alerts can fire together. Grouping bundles related alerts into one contextual notification, saving responders from treating every symptom as an independent incident. Group by labels reflecting the same incident, such as service, cluster, or alert group; avoid grouping too broadly and hiding independent impacts.

Inhibition can temporarily suppress lower-level alerts when a higher-level alert already explains the same incident. For example, once primary database connectivity loss is confirmed, alerts from multiple downstream APIs failing to connect can be inhibited to prevent duplicate pages. However, never suppress direct user-impact signals if they are still needed to assess scope and severity. Document inhibition relationships, trigger conditions, and how responders can view suppressed alerts.

Routing must deliver alerts to the team owning the affected component or journey, with an escalation path when unacknowledged. Alerts with severe, ongoing user impact typically require paging; anomalies without user impact can create tickets or notifications per organizational policy. Classification must be based on impact severity and SLOs, not just metric names.

## 9. Runbooks Must Separate Mitigation and Investigation Sections

Runbooks should be written for responders acting under time pressure. Each action needs applicability conditions, steps, expected outcome, risks, stop conditions, and rollback method. The investigation section must specify dashboards, queries, logs/traces to check, and common hypotheses.

A practical runbook structure:

1. **Symptoms and scope:** which alert fires, which service/business flow is involved, and which SLO or impact levels to check.
2. **Confirmation:** dashboards, queries, and user checks to verify the alert.
3. **Safe mitigation:** validated options, applicability conditions, priority order, required approvers, and rollback steps.
4. **Post-action checks:** which metrics must improve, how long to monitor, and what counts as recovery.
5. **Investigation:** logs, traces, recent changes, dependencies, and hypotheses to test.
6. **Escalation and communication:** owning team, coordinator, update channel, and escalation criteria.
7. **Closure:** details to log in the timeline, post-incident tasks, and owners.

Example condensed runbook excerpt:

```text
Alert: CheckoutHighErrorRate

Verify:
- Check checkout success rate by region and version.
- Compare p95/p99, HTTP 5xx, and burn rate against baseline.
- Inspect traces to identify which service accumulates error time.

Mitigate:
- If errors appear only in the new release and rollback is verified safe,
  execute rollback per release procedure.
- If errors concentrate on a dependency, use tested circuit breaker or fallback;
  do not increase retries unilaterally.
- After each change, check transaction success, latency, and burn rate.
- Stop and escalate if errors rise, data consistency is at risk,
  or dependency metrics degrade.

Investigate:
- Record timeline and recent releases/configurations.
- Compare traces of successful and failed requests.
- Inspect timeouts, retries, connection pools, and dependency telemetry.
- Log hypotheses, supporting/refuting evidence, and follow-up owners.
```

Runbooks must be tested periodically. An unreachable link, an outdated command, or an unrehearsed rollback step degrades alert actionability. Test the entire pipeline: detection rules, grouping/inhibition, routing, notification channels, access permissions, runbooks, and outcome verification.

## 10. Common Mistakes

- **Investigating too long while impact grows:** the team chases root cause before trying a known safe mitigation. Timebox initial verification and prioritize mitigation when users are severely affected.
- **Mistaking technical actions for outcomes:** finishing a pod restart or rollback does not mean the service recovered. Re-measure user metrics and SLOs.
- **Equating symptoms with causes:** high CPU, queue lag, or HTTP 5xx are signs to explain, not automatic root causes.
- **Changing too many things at once:** multiple simultaneous edits obscure impact and raise risk. Execute one controlled change at a time unless a runbook defines a coordinated sequence.
- **Unbounded retries or blind load increases:** can amplify dependency outages. Verify backoff, retry caps, and capacity before raising concurrency.
- **Treating ack or silence as resolved:** ack only confirms ownership; silence only adjusts notifications. Neither proves impact dropped.
- **Hiding user alerts with overly broad inhibition:** noise reduction must not drop signals needed to recognize blast radius.
- **Dropping investigation after recovery:** mitigation can temporarily mask symptoms. Create owned follow-up items to fix the cause and improve detection.

## 11. Checklist for On-Call Responders

### Before Acting

- [ ] I have confirmed the alert from source metrics or appropriate checks.
- [ ] I know the affected service, business flow, user group, and region.
- [ ] I have reviewed trend, SLO/error budget, and rate of impact change.
- [ ] I know the planned measure, risks, stop conditions, and rollback path.
- [ ] Mitigation operator and investigator roles are split if staffing allows.

### After Acting

- [ ] User metrics and SLOs improved per defined criteria.
- [ ] No dependency or other business flow degraded.
- [ ] Monitored long enough and checked for recurrence.
- [ ] Timeline records changes, timestamps, operators, and outcomes.
- [ ] Unverified hypotheses have owners and next steps.

### At Incident Closure

- [ ] Recovery state is verified with metrics and user journeys.
- [ ] Conclusions distinguish symptoms, immediate cause, and underlying factors.
- [ ] Needed improvements to alerts, grouping, inhibition, routing, or runbooks are logged as concrete tasks.
- [ ] Preventive actions have owners and due dates.

## 12. Decision-Making Self-Check

**Scenario A:** payment error ratio is spiking fast, burn rate crosses page threshold, a release just deployed, and rollback is confirmed safe. What is the priority action?

Expected answer: confirm scope and impact, then execute rollback per runbook while someone else inspects traces and related changes if staffing permits. Do not delay mitigation just to finish root cause analysis.

**Scenario B:** queue age is rising while user transactions still succeed; database is near saturation. Should you immediately scale up workers sharply?

Expected answer: not yet. Identify task types, SLAs, and dependency capacity. Scaling workers could overload the database further. Consider throttling producers or pausing non-essential jobs while investigating processing time, retries, and backlog causes.

**Scenario C:** the alert stops firing after restarting a service, yet transaction success rate has not recovered. Can the incident be closed?

Expected answer: no. The alert stopping only says the rule condition currently evaluates false. Verify user journeys, SLOs, and related metrics; if impact persists, keep triaging or escalate.

## Conclusion

Mitigation answers "how to cut impact right now"; investigation answers "why the incident happened and what needs to change to prevent recurrence." Strong responders know when to prioritize restoration, pick scoped actions with clear rollback paths, measure outcomes via user signals and SLOs, and follow through with evidence-based investigation. High-quality alerts, routing, and runbooks must enable teams to carry out both goals cleanly.
