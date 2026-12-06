# Defining Closure Criteria and Post-Recovery Monitoring

In operations, a service whose alert just cleared is not necessarily fully recovered. Error ratios may drop after a rollback while queues remain backed up; latency may normalize during low traffic and spike again at peak hours; a dependency may keep flapping even while top-level checks look green. Incident closure therefore must rest on evidence of user experience, service metrics, and stability over an appropriate time interval.

This lesson belongs to the **Context and Triage** chapter of the **DEVOPS_ALERTING_STRATEGY** module. The module focuses on designing actionable operational alerts from service health signals, SLOs, and user impact; setting thresholds; cutting noise via grouping and inhibition; routing to on-call teams; writing runbooks; and testing the alerting pipeline. Within that scope, closure criteria and post-recovery monitoring bridge technical handling, alerting systems, and operational accountability.

## 1. Distinguishing Recovery, Monitoring, and Incident Closure

Teams should share common definitions for incident states so everyone understands the same thing:

| State | Meaning | Primary Action |
|---|---|---|
| Active impact | Users or business flows remain affected | Mitigate impact, restore service, share updates |
| Mitigated / initial recovery | Handling measures improved primary metrics | Verify across multiple signals, check related flows |
| Post-recovery monitoring | Initial recovery criteria passed, watching longer to confirm stability | Monitor SLIs, load, queues, dependencies, and recurrence alerts |
| Resolved / ended | All agreed closure criteria met and confirmed by owner | Announce resolution, log evidence, transition remainder to routine monitoring |
| Closed / post-incident complete | Updates, docs, and post-incident tasks recorded | Finalize report, remediation actions, and review |

"Initial recovery" does not mean "ended." Also distinguish resolving the incident from closing the record: the service may be stable and on-call released while root-cause analysis or long-term improvements continue under separate tickets.

Before applying an emergency change, the incident commander and service owner should agree on who has authority to confirm closure. Unless another convention applies, the incident commander coordinates the decision with the service owner and active on-call team.

## 2. Building Verifiable Closure Criteria

Good criteria are measurable, name a data source, specify an evaluation window, and assign someone accountable for confirming. Avoid vague descriptions like "system looks fine" or "dashboard is green."

### 2.1. User Impact Has Ceased

Start from affected business flows, not merely hosts or containers:

- Critical user journeys complete cleanly, such as login, search, checkout, or submission.
- Failed transaction rate and affected user count have returned to acceptable levels.
- No specific user segment, region, app version, or request class suffers ongoing errors.
- Synthetic checks and real-user perspective checks show consistent healthy results.

An API returning HTTP 200 does not prove business success. For example, an order-creation API might return success while payment capture or inventory event publishing fails behind the scenes. Verify the entire journey and the final outcome users expect.

### 2.2. Key SLIs Have Returned to Target

Pick SLIs matching the service type and critical journeys. Common signal groups include:

| Signal Group | Question to Answer | Measurement Examples |
|---|---|---|
| Availability / success rate | Are valid requests succeeding? | Successful request ratio, completed transaction ratio |
| Latency | Are users waiting too long? | p50, p95, p99 by endpoint or journey |
| Traffic | Is the system receiving representative load? | Requests per second, active sessions |
| Errors | Where do errors still appear and at what level? | 5xx ratio, business errors, timeouts |
| Saturation | Are resources still near limits? | CPU, memory, connection pool, thread pool, disk capacity |
| Queues and background work | Is backlogged work draining completely? | Queue lag, oldest message age, consumption rate |
| Dependencies | Are dependent systems stable? | Error rate and latency of database, cache, payment gateway |

Prioritize SLIs tied directly to published SLOs. If the SLO is a 99.9% minimum success rate over 30 days, recovery criteria should verify current success rate meets target over an appropriate short window while checking error budget burn rate is no longer at alerting levels. Short windows confirm current state; they do not replace the long-term SLO window.

Do not conclude from a single overall average. p50 latency may look fine while p99 remains terrible; overall system error rate may be low while one crucial endpoint keeps failing. Segment by endpoint, deployment region, version, tenant, or user slice whenever data shows divergence.

### 2.3. The System Has Stayed Stable Long Enough

A single reading meeting threshold is only a point-in-time snapshot. Require a continuous stability interval called the recovery observation window.

Choose this window based on:

- Failure recurrence frequency and pattern. Peak-load incidents require observing across a comparable load period.
- Background processing cycles. If jobs run hourly, observe at least one relevant cycle; if a backlog takes hours to drain, do not close as soon as queue depth starts dipping.
- Change propagation time. Caches, DNS, replicas, autoscaling, or rollouts can take time to converge.
- Criticality and blast radius. Payment, authentication, or critical data flows generally demand stricter evidence.
- Sample volume. When traffic is too low, a clean error ratio may mean little; rely on synthetic checks or active probes.

No single 15- or 30-minute window fits every service. You may use 30 minutes as a starting example for continuously loaded APIs, adjusted for system behavior and recurrence risk. Record start time, expected end time, thresholds that must hold steady, and conditions that restart the observation window.

### 2.4. Backlogs and Cascading Effects Are Handled

After the primary service resumes, check lingering after-effects:

- Queues have returned to normal levels or have a clear drain plan with rate and deadline.
- No stuck jobs, transactions in intermediate states, or data needing reconciliation remain.
- Retries are not amplifying load or producing duplicate transactions.
- Database replication lag, connection pools, cache hit rates, and resource limits have stabilized.
- Dependent services and consumers are handling normal traffic.
- Manual interventions, temporary feature flags, rate limits, or emergency edits have been reviewed and assigned owners.

If a backlog cannot drain completely before releasing on-call, document remaining volume, residual impact, assigned owner, and thresholds that will re-trigger the incident. Do not hide lingering impact by watching only the health of the component just patched.

### 2.5. Remediation Has Been Verified

Log the change that restored service: rollback, config edit, patch, region shift, capacity increase, or load shedding. Verify:

1. The change actually applied across the intended scope.
2. Before-and-after evidence exists across relevant SLIs.
3. It introduced no new errors and degraded no other flow.
4. A rollback plan exists if bad signs reappear.
5. Residual risks and long-term tasks have owners.

You do not need to wait for full root-cause analysis to finish before resolving an incident that meets recovery criteria. However, hypothesized cause, available evidence, and follow-up investigation items must be documented clearly.

## 3. Designing the Post-Recovery Monitoring Period

The monitoring period must be long enough to catch likely recurrence patterns. It can be divided into three tiers:

- **Enhanced monitoring:** right after recovery; handlers keep relevant dashboards and logs open, inspect SLIs frequently, and confirm business flows.
- **Conditional monitoring:** signals have stabilized yet risks remain such as backlogs, peak traffic, flaky dependencies, or unfinished rollouts; specify who watches and when handoff occurs.
- **Routine monitoring:** after closure criteria pass; standard alerts continue protecting the service and post-incident actions are tracked via separate tickets.

Each tier needs an owner, deadline, and transition condition. Never leave enhanced monitoring running indefinitely. If a temporarily more sensitive alert is kept active, set an expiration time and an owner to review it.

An observation window ends only when all pre-defined conditions hold simultaneously—not simply when the timer runs out. If a recurrence signal appears, restart the observation window after handling and verifying the cause of that signal.

## 4. Monitoring with Contextual Signals and Alerts

Post-recovery dashboards and alerts should help on-call teams quickly answer three questions: are users still affected, is the trend worsening, and which component needs action?

### 4.1. Bringing Signals into One View

A recovery dashboard should show:

- Key journey SLIs/SLOs with target threshold lines.
- Error rate, latency percentiles, and traffic to catch low-denominator artifacts.
- Error budget burn rate across short and long windows if burn-rate alerts are used.
- Saturation and resource limits.
- Queue depth, queue lag, oldest message age, and processing rate.
- Dependency health and synthetic check results.
- Timeline markers for rollbacks, deploys, config changes, and emergency operations.

Align charts on the same time axis to compare progression before and after remediation. Links from alerts to dashboards, logs, traces, and runbooks save recipients from hunting for context.

### 4.2. Keeping Alerts Actionable

A post-recovery alert needs a clear condition, severity, accountable recipient, and next step. Examples:

- Page on-call if a critical SLI breaches threshold long enough or burn rate indicates rapid error budget consumption.
- Send a lower-severity alert when backlog drains slowly without user impact yet; attach drain rate and estimated time to clear.
- Create a dedicated alert for a dependency if its failure could re-trigger impact, naming the dependency and linked business flow.

Use grouping to batch alerts sharing a cause or service into one contextual group. Use inhibition to block secondary alerts while a root alert is active—such as per-instance alerts when a whole region lost connectivity. Verify this configuration so it never hides an independent error or fresh post-recovery impact.

If temporary silences or mutes were applied during mitigation, set explicit expirations, log reasons, and assign owners. Before closing, confirm silences expired or were removed properly; never let noise-suppression hide a recurrence alert. Grouping, inhibition, and silences do not replace verifying service health.

### 4.3. Routing and Handoff

Alerts must reach the team capable of acting. Verify routes by service ownership, environment, severity, and on-call schedule. For alerts remaining active during monitoring:

- Explicitly note receiving team, on-call responder, and escalation channel.
- Attach links to the relevant runbook and dashboard.
- Verify delivery via an appropriate test or by confirming events were sent and received.
- Hand off status, re-trigger thresholds, and required actions to the incoming shift.

Do not close an incident simply because a notification fired. Know whether the alert reached the recipient and whether they can execute the next step.

## 5. Closure Decision Workflow

Follow this sequential process to avoid missing evidence:

1. **Confirm impact scope:** list affected services, endpoints, regions, user cohorts, and business journeys.
2. **Lock criteria before evaluating:** select SLIs, thresholds, measurement windows, observation duration, backlog conditions, and approvers.
3. **Gather recovery evidence:** compare dashboards, queries, synthetic checks, logs/traces, and business-team feedback if needed.
4. **Inspect linked systems:** confirm dependencies, queues, data, retries, resources, and emergency edits.
5. **Run the observation window:** record start time; watch continuously; on recurrence, handle it and restart per defined criteria.
6. **Assess residual risk:** log caveats, unhandled impacts, temporary alerts, and follow-up tickets.
7. **Confirm and announce:** incident commander and service owner (or delegate) confirm criteria passed; announce closure time and where remaining work is tracked.
8. **Hand off and record:** return alerting to standard config, verify routes/silences, update timeline, runbook, and post-incident actions.

If any criterion remains unmet, keep the incident in monitoring or active impact depending on severity. State clearly which criterion is missing, what evidence is required, who owns it, and when it will be re-evaluated.

## 6. Example: Payment API Recovery

Suppose the payment API has a 99.9% transaction success SLO and a p95 target under 400 ms. A deployment spikes timeouts, creating a backlog for the consumer recording payment outcomes. On-call rolls back the new version and error rate drops quickly.

Do not close as soon as the 5xx ratio falls. Handlers define concrete criteria for this incident:

| Criterion | Required Evidence |
|---|---|
| New transactions succeed | Success rate meets agreed recovery target over representative traffic |
| Latency back to normal | p95 under 400 ms and p99 shows no persistent tail slowdown |
| User impact ended | Synthetic checkout passes; no segment or deployment region still failing |
| Consumer caught up | Queue lag under 60 seconds and oldest message age down to normal threshold |
| Dependencies stable | Database and payment gateway show no abnormal errors or latency spikes |
| No recurrence | Above criteria hold steady continuously for 30 minutes under representative traffic |

The 30-minute window in this example is a context-specific decision, not a universal rule. If failures typically surface under heavy load at the top of each hour, monitoring must cover that load period or run representative active tests.

During the observation window, on-call watches transaction dashboards, p95/p99, error budget burn rate, queue lag, and dependencies. Payment alerts route to payments on-call; shared-cause consumer alerts are grouped; per-instance alerts are inhibited while the regional alert fully explains the outage. Temporary silences used during rollback are inspected and cleared before closing.

Once all conditions hold across the full observation window, the incident commander logs evidence, confirms with the service owner, and announces closure. If queue lag climbs again or synthetic checkout fails, on-call continues handling and restarts the observation window after recovery.

## 7. Checklist and Closure Record Template

Use the following template in incident records or runbooks. Fill in real thresholds for each service; never copy example numbers verbatim into production.

~~~text
INCIDENT
- Incident ID:
- Affected service / journey:
- Incident commander:
- Service owner:
- Responsible on-call team:

RECOVERY CRITERIA
- SLIs and target thresholds:
- Dashboard / query sources:
- Segments to verify:
- Dependency status:
- Queue / backlog / data status:
- Remediation change and evidence:

POST-RECOVERY MONITORING
- Start time:
- Expected end time:
- Rationale for observation window:
- Minimum traffic or sample conditions:
- Observer:
- Active alerts and routes:
- Silences / mutes to clear or expire:
- Conditions that reopen the incident:

DECISION
- Criteria met / unmet:
- Residual impact or risk:
- Post-incident tickets and owners:
- Confirmed by:
- Closure timestamp:
- Notification channel and message:
~~~ 

Quick closure checklist:

- [ ] Critical user journeys work with no undisclosed lingering impact.
- [ ] SLIs meet thresholds across representative traffic throughout the observation window.
- [ ] Queues, background jobs, data, and dependencies are stable or cleanly handed off.
- [ ] Remediation is verified and residual risks have owners.
- [ ] Recurrence alerts remain enabled, route to the right team, and runbooks are accessible.
- [ ] Grouping/inhibition do not mask independent alerts; temporary silences reviewed.
- [ ] Incident commander or delegate confirmed and announced closure.

## 8. Common Mistakes

**Closing as soon as charts turn green.** A chart may reflect only one endpoint, one region, or a brief window. Cross-check user journey SLIs and inspect traffic samples.

**Using a fixed observation window for every incident.** Choose duration from load cycles, background jobs, change propagation, and service recurrence risks.

**Ignoring backlogs and delayed effects.** The API may work while consumers still haven't processed transactions. Watch backlog age, drain rate, and data correctness.

**Disabling alerts to avoid noise.** Prolonged silences can hide a recurrence. Every silence needs a reason, owner, and expiration; core alerts must keep protecting the service.

**Relying on one aggregate SLI.** A healthy global ratio can hide failures on a small yet vital endpoint or user cohort. Slice by business-meaningful dimensions.

**Failing to hand off remaining work.** If root-cause investigation, reconciliation, or backlog cleanup continues after incident closure, create owned tasks with due dates.

## 9. Principles to Remember

Close an incident only with evidence that user impact ended, key SLIs met targets, linked systems stabilized, and that state held long enough under representative conditions. The monitoring window must fit the service's failure mode and cycles. Alerts, routing, grouping, inhibition, and runbooks must stay active to catch recurrences and help responders act. Every remaining risk or task must have an owner before handoff.

A solid closure decision answers: what recovered, based on what evidence, how long it was observed, who confirmed it, and if the problem returns, how the alert will reach the right person.
