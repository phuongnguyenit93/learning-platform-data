# Building Scenario-Specific Alert Handling Guides

An alert is only useful when the recipient knows what to verify and how the next action depends on the result. A generic runbook like "open dashboard, check logs, contact the owning team" is of little help when an on-call responder has to handle distinct scenarios such as rising error ratios, high latency, queue backlogs, dependency timeouts, or missing telemetry. Each scenario has different signals, data to cross-reference, likely causes, and mitigation approaches.

A handling guide should be tied to the meaning of the alert and how it is generated. When an alert fires, the responder needs a short path to confirm the signal, narrow down the scope, test hypotheses, choose a safe action, and confirm recovery. The guide must state clearly what is known from the metric, what remains a hypothesis, when to escalate, and what criteria allow closing.

## Learning Objectives

After this lesson, learners can:

- Translate an alert rule into a specific handling guide by symptom and scope.
- Design a triage structure with verification steps, decision branches, evidence, and corresponding actions.
- Distinguish observed signals from assumed causes.
- Build dedicated guides for error ratio, latency, queue, dependency, saturation, and telemetry issues.
- Define owners, execution permissions, stop conditions, and escalation criteria.
- Test the guide against normal, abnormal, missing-data, and recovery scenarios.

## 1. Start from the Alert Contract

Before writing a guide, read the alert as a contract between the monitoring system and the on-call responder. You need to know exactly what the rule measures, which scope it covers, what condition makes it fire, and what condition makes it resolve.

For each alert, collect at minimum:

| Field | Question to Answer |
|---|---|
| `alertname` | What scenario is being detected? |
| `service` / `team` | Which service and owning team is responsible? |
| `environment` / `region` / `cluster` | Where is the alerted scope located? |
| `severity` | What are the response channel and expected response time? |
| Expression and metric | Which signal is measured, in what unit, and over what window? |
| Threshold and `for` | What condition triggers the alert and how long must it persist? |
| Traffic or denominator | Are there enough samples to interpret a ratio? |
| Runbook / dashboard | Where does the responder open the right documentation and data? |
| Resolve condition | What signal indicates the alert is no longer firing? |

Do not write a guide from the alert name alone. For example, `CheckoutHighErrorRatio` does not tell you whether the rule counts HTTP 5xx or business errors, whether the window is five minutes or one hour, whether a minimum traffic guard exists, or whether multiple regions are aggregated together. Those details determine the verification steps and how the signal is interpreted.

### 1.1. Distinguish Symptoms from Causes

Alerts usually detect symptoms; they do not directly prove causes. `ApiLatencyP95High` indicates that the latency percentile crossed a threshold; it does not prove the database is slow. `QueueBacklogHigh` indicates a large backlog; it does not prove workers are failing. A guide must start from the available evidence before proposing hypotheses to check.

| What the Alert Detects | What Can Be Concluded | What Cannot Be Concluded Without Evidence |
|---|---|---|
| Rising HTTP 5xx ratio | A portion of requests is returning 5xx errors | Database failure, broken deploy, or provider outage |
| Rising p95 latency | Requests in the tail of the distribution are slower | All requests are slow or a specific dependency is the cause |
| Rising queue age | Work is waiting longer | Workers have completely stopped |
| Connection pool near full | Connection headroom is low | Database is unavailable |
| Stale heartbeat | Business data is not being updated on time | The main application has stopped if an independent heartbeat source is still active |

A good guide uses phrasing like "check whether errors are concentrated after a release" rather than "rollback the broken release" before the relationship is confirmed.

## 2. Standard Structure for a Scenario-Specific Guide

Each alert should link to a short guide that is easy to navigate while on call. Complex scenarios may share a common foundational investigation section, but still need symptom-specific branches.

A practical structure includes:

1. **Purpose and scope:** which alert uses this guide, and which services and environments apply.
2. **Signal meaning:** metric, unit, window, threshold, and measurement limitations.
3. **Response level:** severity, response time, owner, and incident declaration criteria.
4. **Quick verification:** the first step to confirm the alert is still valid and the data is fresh.
5. **Scoping:** breakdown by region, endpoint, tenant, release, dependency, or worker.
6. **Diagnostic branches:** hypotheses, evidence to look for, and how to rule them out.
7. **Safe actions:** permitted operations, prerequisites, and risks.
8. **Escalation:** when to page another team, incident commander, or vendor/provider.
9. **Recovery verification:** metrics, SLIs, backlogs, and business checks that must be met.
10. **Closure and follow-up:** information to record, remaining work, and owners.

There is no need to repeat all general service information in every guide. Reference the service catalog, dependency map, or foundational runbook, but keep the scenario's decision steps directly inside the document opened by the alert.

## 3. Write Each Step Using the "Purpose — Action — Evidence — Next Branch" Pattern

A sentence like "check the logs" is not specific enough. The responder needs to know which logs, which filter, which time range, and where the result leads next.

| Component | Content to Include |
|---|---|
| Purpose | The question this step needs to answer |
| Action | Dashboard, query, or read-only command to use |
| Scope | Service, region, endpoint, release, and time range |
| Normal evidence | Which result lowers suspicion |
| Abnormal evidence | Which result confirms or increases confidence in the hypothesis |
| Next branch | If A, where to go; if B, where to go; if data is missing, how to handle it |

Example:

**Purpose:** Determine whether the elevated 5xx ratio is still occurring right now.

**Action:** Open the API dashboard filtered by the exact `service`, `environment`, and `region` from the alert; inspect the error ratio, total requests, and 5xx count over 5-minute and 30-minute windows.

**Normal evidence:** The error ratio has dropped below threshold, traffic has sufficient samples, and recent windows are stable.

**Abnormal evidence:** The error ratio remains above threshold and the absolute error count is substantial; one or more endpoints show a clear spike in errors.

**Next branch:** If errors persist, break down by endpoint and release. If recovered, check the recovery timestamp, backlog, and failed transactions before closing the incident. If data is missing, switch to the telemetry guide instead of treating an empty result as 0 errors.

## 4. General Triage Workflow in the First Few Minutes

Before entering a specialized branch, the on-call responder should perform a few common steps:

1. **Read the alert:** confirm `alertname`, severity, service, environment, region/cluster, start time, and attached runbook.
2. **Check data quality:** confirm metrics are fresh, queries have sufficient samples, and targets/datasources are healthy.
3. **Confirm the symptom:** compare the current value against the threshold, baseline, and a longer window; check whether the alert is actively firing or already resolved.
4. **Assess impact:** check SLI/SLO, affected requests or transactions, user scope, and related regions.
5. **Narrow the scope:** find whether the issue is concentrated in an endpoint, release, dependency, node, queue, or area.
6. **Check recent changes:** deployments, configs, feature flags, infrastructure changes, or provider events.
7. **Pick a branch and request help:** run read-only data checks; escalate when scope exceeds permissions or handling time.
8. **Record findings:** update the incident/ticket with timestamps, evidence, hypotheses, and decisions.

If an alert has high severity or broad impact, declare an incident and notify the coordinator per process as soon as the required criteria are confirmed. Do not delay mobilizing supporting teams just to finish every diagnostic step.

## 5. Scenario Guide: Rising Error Ratio

**Example alert:** `CheckoutHighErrorRatio` — HTTP 5xx ratio exceeds 2% over 5 minutes.

### Initial Verification

- Check total requests and 5xx count; ensure the ratio is not skewed by a few samples during low traffic.
- Inspect both 5-minute and 30-minute windows to tell whether errors just started or have been ongoing.
- Confirm errors are occurring in production and in the exact region/endpoint from the labels.
- Cross-check the checkout success rate or related SLI to assess user impact.

### Scoping and Diagnostic Branches

| Sign | What to Check | Next Handling Step |
|---|---|---|
| Errors concentrated on one endpoint | Request path, handler changes, dependencies called by that endpoint | Hand off to the endpoint owner or corresponding dependency owner |
| Errors started right after a release | Release version, changelog, canary, and configuration differences | Gather evidence and coordinate with the release owner; rollback only per approved procedure |
| Errors concentrated on one provider | Timeouts, status codes, latency, and provider status page | Contact the integration/provider team; verify whether a tested fallback exists |
| Errors across multiple endpoints and regions | Shared dependencies, auth, database, network, or platform changes | Broaden the incident and coordinate across relevant teams |
| Low traffic or missing metrics | Sample count, scrapes, instrumentation, and synthetic checks | Switch to the telemetry verification branch; do not conclude the ratio is 0 |

### Recovery Verification

- Error ratio and absolute error count return to normal range over the verification window.
- Checkout success rate recovers to target.
- No remaining backlog or failed transactions requiring reprocessing.
- Breakdown by region and endpoint confirms the affected scope has recovered.

## 6. Scenario Guide: High Latency

**Example alert:** `SearchLatencyP95High` — p95 latency exceeds 800 ms over 10 minutes.

### Initial Verification

- Check p50, p95, and p99 to see whether only a subset of requests is slow or all traffic is affected.
- Check request rate and sample count; percentiles from small sample sizes can fluctuate sharply.
- Break down by endpoint, region, response class, and release version.
- Cross-check error ratio, timeouts, and resource saturation.

### Scoping and Diagnostic Branches

| Sign | Hypothesis to Test | Evidence |
|---|---|---|
| Only p99 increased | A specific subset of slow requests, large payloads, or retries | Slow sample traces, request size, endpoint |
| Both p50 and p95 increased | Overall capacity or a slow dependency | CPU, memory, queue, connection wait, and dependency latency |
| One region is slow | Regional network, node, cache, or dependency | Compare the same endpoint in other regions |
| Latency rises alongside timeouts | Requests waiting on a dependency or pool | Timeout breakdown, pool wait, upstream latency |
| Only after a release | Query, code path, cache, or config change | Compare releases and before/after traces |

### Recovery Verification

Check latency percentiles across the same scope and window, and confirm error ratios and timeouts are not elevated. If p95 has recovered while p99 or a critical endpoint remains degraded, record the remaining impact and do not close the incident based on a single metric series.

## 7. Scenario Guide: Queue Backlog or Delayed Tasks

**Example alert:** `OrderQueueBacklogHigh` — queue depth or queue age exceeds limit.

### Initial Verification

- Check queue depth, age of the oldest item, enqueue rate, and dequeue rate.
- Check active consumers/workers, worker count, processing errors, and retry rate.
- Identify which queue or partition has the backlog; do not look only at the system-wide total.
- Cross-check business deadlines and on-time task completion rate.

### Scoping and Diagnostic Branches

| Sign | What to Check | Next Handling Step |
|---|---|---|
| Sudden enqueue spike | Campaign, batch job, producer retries, or abnormal traffic | Confirm whether load is legitimate; assess absorption capacity |
| Dequeue drop | Worker crashes, concurrency, CPU/memory, or initialization errors | Check worker health and processing logs |
| High retry rate | A message type repeatedly failing or an unstable dependency | Identify poison messages; apply approved DLQ/retry policy |
| Only one partition is stuck | Key skew, hot partition, or consumer assignment | Isolate the partition and queue platform owner |
| Queue depth drops while queue age remains high | Some old messages stuck or ordering behavior | Inspect age distribution and longest-running tasks |

### Action and Recovery Verification

Increase worker capacity only after checking downstream limits and concurrency capacity. Adding consumers can overload the database or provider further. Do not purge the queue or drop messages just to make metrics look clean. Confirm throughput stays above the input rate long enough, backlog shrinks, queue age returns to target, and critical tasks complete on time.

## 8. Scenario Guide: Dependency Timeout or Unavailable

**Example alert:** `PaymentProviderTimeoutRateHigh` or `DatabaseConnectionFailuresHigh`.

### Initial Verification

- Identify the specific dependency, calling service, endpoint, and affected area.
- Cross-check timeout rate, latency, connection errors, and request volume to the dependency.
- Check dependency health from the application's perspective and from an independent source if available.
- Inspect circuit breaker, retry, connection pool, and fallback states.

### Scoping and Diagnostic Branches

- If multiple services fail on the same dependency, check the dependency system and provider status channels.
- If only one service fails, check that service's client configuration, DNS, credentials, network policies, and connection pool.
- If failures occur in only one region, compare DNS/network routes and regional provider endpoints.
- If retries increase alongside timeouts, check for retry storm risk; do not arbitrarily raise retries or timeouts.
- If a circuit breaker is open, verify the closing conditions and recovery behavior per design before intervening.

### Action and Recovery Verification

Use fallback, failover, or provider switching only when the procedure has been tested and the operator has authority. Confirm dependency responses stabilize, retries drop, circuit breakers return to expected state, and business transactions succeed. For payments, check idempotency and reconciliation to avoid duplicate or lost transactions.

## 9. Scenario Guide: Resource Exhaustion or Saturation

**Example alert:** `FilesystemSpaceLow`, `MemoryAvailableLow`, or `ConnectionPoolSaturationHigh`.

### Initial Verification

- Identify the resource, instance/volume/pool, and actual limit.
- Inspect absolute value, percentage used, and rate of change.
- Estimate time-to-impact from the trend, noting the window and assumptions.
- Cross-check SLIs, restarts, OOMs, GC pauses, request waits, or write failures.

### Scoping and Diagnostic Branches

| Signal | Verification Branch | Actions to Consider |
|---|---|---|
| Disk dropping rapidly | Logs, temporary data, batches, retention, and growth trend | Clean up data per approved retention or expand volume |
| Memory trending down | Working set, heap, GC, cache, and leak indicators | Coordinate with application owner; avoid broad restarts without understanding impact |
| Connection pool near full | Active/idle, waiters, DB latency, and leaks | Inspect connection lifecycle and downstream limits |
| Sustained high CPU | Throughput, queue, throttling, and latency | Determine whether load is legitimate or abnormal; evaluate capacity |

Do not delete logs or business data to free space without confirming retention and storage policies. Do not increase pool limits if the database lacks corresponding capacity. Confirm headroom is restored and SLIs do not degrade after the action.

## 10. Scenario Guide: Missing Data or Evaluation Errors

**Example alert:** `TargetScrapeFailed`, `ServiceHeartbeatStale`, `ApplicationMetricMissing`, or rule evaluation error.

### Initial Verification

- Distinguish a value of 0 from an empty vector, stale data, and query errors.
- Check `up`, target discovery, scrape timestamp, exporter, and datasource.
- Determine whether the metric is expected to always exist or only appear when events occur.
- Cross-check independent sources such as synthetic probes, logs, or test transactions.

### Scoping and Diagnostic Branches

- If `up=0`, check endpoint, network, exporter, and scrape configuration.
- If `up` disappears, check service discovery or expected inventory.
- If scrapes succeed but the business heartbeat is stale, check the processing pipeline and watermarks.
- If query error, check syntax, datasource, timeouts, cardinality, and access permissions.
- If there is no legitimate traffic, cross-check operational schedules and synthetic checks before treating No Data as normal.

Do not substitute missing data with 0 without evidence. When an SLI cannot be measured, record the unobservable gap and apply the agreed missing-data policy.

## 11. Use Decision Tables So Responders Do Not Have to Guess

A scenario-specific guide should open the diagnostics section with a short decision table. Example for an error-ratio alert:

| Verification Result | Interim Conclusion | Next Step |
|---|---|---|
| Error ratio still high, sufficient traffic samples | Symptom persists | Open incident per severity and scope by endpoint/release |
| Error ratio high but traffic is very low | Insufficient samples to judge scale | Check absolute error count and synthetic probes |
| Metric disappeared or stale | Insufficient data to assess health | Switch to the telemetry/data quality branch |
| Only one region failing | Scope may be isolated regionally | Check regional dependencies and failover policy |
| Multiple services failing on same dependency | Likely a shared incident | Page the dependency owner and coordinate the incident |
| Metric normal but backlog remains | Primary alert may have resolved, impact continues | Continue monitoring backlog and business outcomes before closing |

There should never be a branch like "if unclear, try restarting." If data is insufficient or the step exceeds permissions, the guide must specify how to escalate and what handoff information to provide.

## 12. Distinguish Verification, Mitigation, and Long-Term Remediation

Under pressure, responders can easily confuse verifying a cause with fixing it immediately. The guide should clearly mark three action types:

- **Verification:** reading dashboards, logs, traces, dependency status, or deploy history. The goal is to confirm scope and hypotheses.
- **Mitigation:** approved temporary actions to limit impact, such as shifting traffic, enabling fallback, or controlled load shedding.
- **Long-term remediation:** fixing code, configuration, capacity, instrumentation, or architecture to eliminate the root cause.

A triage runbook should not turn every hypothesis into a production change command. For risky actions, state prerequisites, approvers, impact scope, rollback method, and stop criteria. If no tested procedure exists, escalating to an authorized owner is the right step.

## 13. Handoff Information When Escalating

When handing an alert off to another team, send a structured information package to avoid restarting the investigation from scratch:

- Alertname, severity, service, environment, region/cluster, and incident ID.
- Start time, duration, and current status.
- Metric, threshold, window, traffic/denominator, and relevant dashboard.
- Confirmed scope: endpoint, tenant, release, dependency, or node.
- Steps already taken and specific results.
- Open hypotheses and supporting/refuting evidence.
- Actions already taken, approver, and observed impact.
- What the receiving team needs to do next, deadline, and response channel.

Do not simply write "checked, still failing." Include the query or dashboard, time range, values, and results so the receiving team can pick up from the exact point.

## 14. Recovery Criteria and Concluding the Guide

Each guide needs clear conditions for stopping triage. A resolved alert is not always enough to end an incident.

Example recovery criteria by scenario:

| Scenario | Required Recovery Evidence |
|---|---|
| Rising error ratio | Error ratio and absolute error count stable; success SLI recovered |
| High latency | p95/p99 and timeouts back within target across affected scope |
| Queue backlog | Queue depth dropping, queue age meeting target, and tasks finishing on time |
| Dependency timeout | Responses stable, retries down, circuit breakers and transactions functioning properly |
| Saturation | Sufficient headroom, degradation trend stopped, and no resource-induced errors |
| Missing telemetry | Fresh data returned, scrapes/heartbeats stable, and data-gap window recorded |

If any criterion is unmet, continue monitoring or convert remaining work into a ticket with an owner and due date. Clearly record who confirmed recovery and the closure timestamp.

## 15. Document Template Tied to an Alert

Use the following template when creating a new guide:

```markdown
# [Alertname] — [symptom and service]

## Scope
- Service:
- Owner/team:
- Environment/region:
- Severity and response time:

## Alert Meaning
- Metric/SLI:
- Unit and window:
- Threshold and duration:
- Signal limitations:

## Quick Verification
1. Action:
   - Evidence to inspect:
   - Normal if:
   - Abnormal if:
   - Next:

## Diagnostic Branches
- Sign:
- Hypothesis:
- Confirming/refuting evidence:
- Owner to coordinate with:

## Actions
- Read-only verification:
- Approved mitigation:
- Prerequisites and rollback:

## Escalation
- Who to contact, when:
- Handoff information:

## Recovery Verification
- Metric/SLI:
- Stabilization duration:
- Remaining backlog/work:
- Confirmed by:
```

This template is a starting point; adapt it to the alert type. Do not keep empty sections just for formality. If a field does not apply, state why or omit it according to the team's documentation conventions.

## 16. Testing the Guide Before Publishing

A guide is only reliable when someone else can follow it and reach similar results. Test with representative scenarios:

1. **Normal scenario:** the alert is triggered by test data with no service impact; can the responder verify and close properly?
2. **Real incident scenario:** signals and SLIs degrade together; do the handling branches lead to the right owner and escalation?
3. **Narrow-scope scenario:** only one region or endpoint is affected; does the guide isolate the scope?
4. **Missing-data scenario:** metric is empty, stale, or has a query error; does the guide avoid wrong conclusions?
5. **Dependency scenario:** multiple services are affected together; is the shared failure domain identified?
6. **Partial-recovery scenario:** primary alert resolves while queue or transactions remain backlogged; does the guide keep the incident open?
7. **Out-of-permissions scenario:** responder lacks permission to modify production; is the escalation path clear?

Ask someone who did not write the document to run a tabletop or drill. Note which step is confusing, which dashboard lacks access, which query fails to run, and which branch lacks an expected outcome. Fix the document based on actual observations.

## 17. Common Mistakes

- **One generic runbook for all alerts:** responders must deduce everything from symptoms on their own. Create branches or documents per alertname/scenario.
- **Merely repeating the notification text:** recipients still do not know the next step. Add actions, evidence, and decision branches.
- **Assuming the cause from the alert name:** easily leads to wrong actions. Start from the observed signal.
- **Omitting units and windows:** responders cannot tell what the value means. Record metric, unit, window, and denominator.
- **Ignoring low traffic or No Data:** ratios can mislead or lack data. Include sample-count and telemetry verification branches.
- **No branching by region/release/dependency:** investigation wanders. Slice scope along actionable dimensions.
- **Putting mutating commands in the first step:** can worsen the incident. Start with read-only verification and state approval requirements.
- **No recovery criteria:** alert resolution gets confused with incident closure. Check SLIs, backlogs, and business outcomes.
- **No owner assigned to next steps:** work gets dropped after escalation. Specify person/team and deadline.
- **Not drilling the documentation:** links, permissions, or commands may fail when needed. Test with actual on-call responders.

## 18. Checklist Before Attaching a Guide to an Alert

- [ ] The guide matches the alert's actual metric, expression, threshold, and window.
- [ ] Clearly states the measured symptom and what cannot yet be concluded.
- [ ] Has a first verification step with dashboard/query and expected results.
- [ ] Includes branches by endpoint, region, release, dependency, or failure domain where needed.
- [ ] Has dedicated handling for low traffic, stale data, No Data, and query errors.
- [ ] Distinguishes verification, mitigation, and long-term remediation actions.
- [ ] Risky actions specify prerequisites, permissions, approvals, and rollback.
- [ ] Specifies owner, response time, and escalation criteria.
- [ ] Includes a handoff package sufficient for the receiving team to continue investigating.
- [ ] Recovery criteria cover metrics and related business signals.
- [ ] Drilled with someone who did not write the doc and confusing points were updated.
- [ ] The alert rule points to the right guide version and the link is accessible.

### Practice Exercise

An alert `OrderQueueBacklogHigh` fires in production. Queue depth is 18,000, growing at 10 jobs/second over 15 minutes; max queue age is 12 minutes, while the business deadline is 20 minutes. Worker health is green, but the dequeue rate dropped 20%. Users can still create orders successfully. The on-call team has read access to dashboards and logs, but no permission to change worker capacity.

Build a short handling guide covering:

1. First verification step and evidence to collect.
2. At least three possible diagnostic branches.
3. Safe actions the responder can take.
4. Conditions to escalate to the worker-owning team.
5. Recovery verification criteria before closing the incident.

**Suggested answer:** Verify queue depth/age by partition, enqueue/dequeue rates, worker concurrency, retries, and timestamps of recent changes. If enqueue spiked abnormally, verify producers/batches; if dequeue dropped alongside rising retries, check processing errors or dependencies; if only one partition has high age, check key skew and consumer assignment; if worker health is green yet throughput is low, check pool waits, downstream latency, and throttling. The responder collects dashboard/log data, determines scope, and opens an incident if the safety margin to the deadline is insufficient. Escalate to the worker team with metrics, time range, partitions, retries, and recent changes; do not increase capacity without permission and downstream assessment. Close only when throughput stays stably above input rate, queue age is below target, backlog decreases, and tasks complete on time.

## Conclusion

A handling guide should be designed around the scenario the alert actually detects. Start from the metric contract and scope, write evidence-based verification steps, branch by sign, mark safe actions, and clearly define escalation and recovery criteria. Distinguish symptoms from causes so responders do not act on assumptions. Finally, drill with real data and responders to ensure the document is usable under high pressure.
