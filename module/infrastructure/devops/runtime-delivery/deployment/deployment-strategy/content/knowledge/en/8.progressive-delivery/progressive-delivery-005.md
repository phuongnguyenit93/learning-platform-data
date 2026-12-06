# Defining Conditions for Hold, Continue, Pause, and Abort

In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, progressive delivery brings a new version to production through controlled stages. After each stage, the team must decide whether to hold the current exposure, continue expanding, pause the workflow, or abort the release. Decisions must be grounded in observed data, health criteria, and pre-agreed risk levels.

These four actions serve distinct purposes. **Hold** maintains the current traffic percentage to collect more evidence. **Continue** confirms criteria are met and advances to the next stage. **Pause** freezes automated or manual progression for investigation, while decisions about current traffic are handled separately. **Abort** terminates the release and restores the service to a stable state per the runbook. Failing to distinguish them clearly can lead to ramping traffic without enough evidence or keeping a harmful canary running too long.

## 1. Four decisions at each checkpoint

A Canary rollout might step through 1%, 5%, 10%, 25%, 50%, and 100%. After each step, the system collects metrics and evaluates guardrails. The accountable owner selects one of four paths:

| Decision | Meaning | New version traffic | Rollout state |
|---|---|---|---|
| **Hold** | Current level shows no severe issues, but more time or sample size is needed | Keep current running percentage | Remains at current checkpoint, observing |
| **Continue / Promote** | All required conditions pass, evidence is sufficiently reliable | Ramp to next percentage or stage | Rollout advances |
| **Pause** | Unclear state, abnormal signals, or operational dependencies require investigation | Decided separately: hold if safe, or reduce/return to stable if needed | Progression or weight changes frozen |
| **Abort** | Evidence shows the release is unsafe or violates critical guardrails | Shift traffic off the new version back to stable per runbook | Release terminated, appropriate rollback/cleanup executed |

### 1.1. Hold — waiting for more evidence

Choose Hold when current metrics remain within acceptable bounds but lack sufficient basis to increase exposure. For example: error rate has not breached thresholds but request count is low; latency fluctuates without a clear trend; a user segment has not yet completed a full business cycle; or key metrics only have a few minutes of data.

In this state, the canary continues receiving its current traffic share. The team neither raises the percentage nor changes versions. Observers keep collecting data until minimum sample sizes or durations are reached. Hold is an intentional choice to reduce uncertainty, not a sign that the rollout failed.

Example: canary receives 5% of requests. Error rate is 0.12% versus stable's 0.10%, within the defined threshold; however, there are only 300 canary requests in the measurement window. The team holds at 5% to gather more samples before deciding whether to ramp to 10%.

### 1.2. Continue — expanding exposure

Choose Continue/Promote when all mandatory guardrails pass, data is sufficiently representative, and no unresolved alerts exist. The team increases traffic share or advances to the next step, such as from 5% to 10%.

Before continuing, confirm:

- Error rate, latency, and key indicators are within thresholds.
- Request or user counts are large enough to evaluate with the desired confidence.
- No critical errors, data discrepancies, or business metric regressions exist.
- Canary has enough CPU, memory, connection pools, and capacity for the next traffic tier.
- Stable and canary remain compatible across databases, APIs, messages, and shared services.
- Dashboards, alerts, and on-call observers remain ready.

Continuing does not mean stopping observation. After ramping traffic, the team starts a new measurement window and re-evaluates at the next checkpoint.

### 1.3. Pause — freezing progression to investigate

Choose Pause when the team cannot make a safe decision due to missing data, observability failures, unstable external dependencies, or anomalies requiring expert verification. Examples: dashboards stop receiving canary metrics; the database suffers an independent incident; the rollout controller fails to update weights accurately; or the approver/responder cannot continue monitoring.

Pause freezes the release workflow: no weight increases, no additional batches deployed, and no automatic advancement to the next checkpoint. Whether to hold current traffic or revert to stable is a separate safety decision. If the canary remains within thresholds and the issue is purely observability, traffic may be held to collect evidence once telemetry recovers. If user impact is possible, reduce traffic or shift back to stable even while the rollout is paused.

Pause differs from Hold in that Hold is a normal checkpoint decision to wait for more data while the canary proceeds as planned. Pause is a workflow freeze triggered by an issue needing resolution; record the cause, owner, and criteria to resume or abort.

### 1.4. Abort — terminating the release

Choose Abort when evidence shows the new version is unsafe or breaches unacceptable guardrails. Examples: payment or transaction failures spike, data is written incorrectly, security vulnerabilities appear, error rate exceeds critical thresholds, latency violates SLOs, or the canary overloads a shared dependency.

Abort means halting the rollout, removing traffic from the new version, and restoring a stable application state per the runbook. Depending on the tooling, teams may set canary weight to 0, switch routes to stable, roll back the Deployment/ReplicaSet, or restore the Blue environment. Once traffic leaves the canary, the new version can be scaled to 0 or retained for investigation depending on evidence collection needs.

Application abort does not automatically undo database migrations, emitted messages, written files, or external side effects. Inspect data and execute separate recovery plans before declaring the service recovered.

## 2. Defining guardrails before release

Guardrails are quantitative or qualitative criteria used to decide whether to continue, hold, pause, or abort. Do not wait until the canary fails to invent thresholds. Agree on guardrails beforehand, tying each guardrail to its metric source, measurement window, owner, and corresponding action.

### 2.1. Metric groups to monitor

| Group | Example metrics | What to detect |
|---|---|---|
| Reliability | 5xx rate, timeouts, exceptions, retries | New version generates extra errors or fails to complete requests |
| Performance | p50, p95, p99 latency, throughput | Requests are slower or capacity dropped |
| Resources | CPU, memory, throttling, restarts, concurrency | Canary is overloaded or pressuring nodes |
| Dependencies | Database latency, connection pools, queue lag, cache hit rate | New version transfers load or errors to dependent systems |
| Business | Payment success, order creation, login, job completion | Technical layer looks healthy while business outcomes fail |
| Data and security | Schema violations, corrupted data, anomalous access, audit events | Unacceptable risk even at low error rates |

Separate canary and stable metrics. Concurrent comparison reduces noise from baseline load shifts, marketing campaigns, or shared outages. For business metrics, check by cohort and transaction type to avoid hiding failures in a small but critical flow.

### 2.2. Absolute and relative thresholds

Absolute thresholds set direct limits, such as error rate not exceeding 0.5%. Relative thresholds compare canary against stable, such as canary p95 latency no more than 20% higher than stable.

Error difference can be expressed as:

\[
\Delta Error = ErrorRate_{canary}-ErrorRate_{stable}
\]

And latency ratio as:

\[
LatencyRatio=\frac{p95_{canary}}{p95_{stable}}
\]

For example, stable has a 0.10% error rate and canary has 0.14%; the difference is 0.04 percentage points. If stable p95 is 200 ms and canary is 220 ms, the latency ratio is 1.10, meaning canary is 10% higher. Teams must evaluate these values against the service's SLO and risk policy rather than applying a single global number to every system.

Combine both threshold types. If both stable and canary suffer elevated errors due to a shared database, relative comparison may fail to detect the absolute degradation. Conversely, if stable is steady while canary errors climb slightly, relative comparison can catch differences before an absolute cap is reached.

### 2.3. Hard guardrails and soft signals

- **Hard guardrail (hard stop):** corrupted data, critical security flaws, incorrect transactions, severe SLO breaches, or error limits deemed unacceptable. When triggered, halt weight increases and typically shed traffic or Abort per runbook.
- **Soft signal:** slight latency fluctuations, insufficient samples, unstable metrics, or an alert with an unconfirmed cause. Depending on severity, Hold or Pause to investigate.

Do not allow averages to mask critical faults. A data leak or misrecorded transaction must trigger emergency action even if the overall error rate remains low.

## 3. Sample size and observation windows

Error rates are only meaningful with enough requests or transactions. If a canary gets 1% traffic on a service receiving 100 requests per minute, the sample size is tiny. Seeing zero errors across a few requests does not prove the new version is safe.

Before release, specify:

- **Minimum window:** shortest duration that must be observed at each checkpoint.
- **Minimum sample size:** number of requests, sessions, or transactions required before concluding.
- **Business cycle:** time needed for critical flows to occur, such as payments, batch processing, or data syncs.
- **Metric latency:** time from when a request happens until dashboards or analysis systems ingest the data.
- **Exit criteria:** meeting both time and sample size, or hitting a hard stop requiring early action.

For example, a team might require at least 10 minutes and 5,000 canary requests at a step. These are illustrative values; low-traffic systems, hourly business workflows, or high-risk changes may need longer windows and different sample sizes. Never ramp traffic simply because time ran out if sample counts are unmet.

For low-frequency signals like chargebacks or nightly sync errors, observe over an appropriate cycle. A 15-minute Canary cannot prove safety for a job that runs once daily.

## 4. Checkpoint decision matrix

The matrix below is a template for teams to align on before release. Real thresholds must be populated from SLOs, baselines, and service risk profiles.

| Observed situation | Preferred decision | Next action |
|---|---|---|
| Guardrails pass, sufficient samples and window, business metrics stable | Continue | Ramp traffic one step, open a new observation window |
| Metrics within thresholds, but insufficient samples or incomplete business cycle | Hold | Maintain current percentage and collect more data |
| Missing metrics, broken dashboards, conflicting sources | Pause | Freeze rollout, restore telemetry, and verify denominators |
| Shared dependency incident, impact on canary unconfirmed | Pause | Stop ramping traffic; hold or reduce share based on risk |
| Canary errors rise slightly below hard threshold, cause unclear | Hold or Pause | Do not ramp traffic; investigate within defined timebox |
| Hard guardrail violated, corrupted data, or security incident | Abort | Shift traffic to stable, roll back, and trigger incident response |
| Both stable and canary violate SLO due to shared infrastructure outage | Pause rollout | Mitigate shared outage; do not draw conclusions about the new version alone |
| Canary stable, but lacks capacity for next traffic step | Hold or Pause | Add capacity, load test, then re-evaluate |

When a hard stop condition occurs, it takes precedence over soft signals. When multiple conditions appear simultaneously, choose the action that protects users and data first before optimizing release velocity.

## 5. Decision workflow and authority

Before release, establish who monitors, who proposes decisions, and who holds approval authority. On small services, one person may wear multiple hats; on critical services, separate independent observers and incident coordinators.

| Role | Checkpoint responsibility |
|---|---|
| Release Owner | Aggregates status, verifies predefined criteria, and logs decisions |
| Implementer / Operator | Adjusts weights, pauses/resumes controllers, or executes rollbacks within granted authority |
| Approver / Service Owner | Approves exposure increases or decisions beyond pre-approved bounds |
| Observer / SRE | Monitors dashboards, inspects metrics, and flags anomalies |
| Incident Commander | Coordinates during incidents, directs halts or aborts per runbook, and assigns remediation |

A checkpoint workflow can follow:

1. Observer confirms metrics are fresh and measurement window/sample sizes are met.
2. Release Owner compares canary to stable, checking hard guardrails, soft signals, and business metrics.
3. Implementer verifies rollout status, actual traffic percentage, and remaining capacity.
4. Release Owner proposes Hold, Continue, Pause, or Abort; Approver confirms when policy requires.
5. Implementer executes the action, announces results, and verifies post-change traffic configuration.
6. Observer starts the next measurement window or monitors recovery; Release Owner logs the decision and timestamp.

Do not require waiting for approval to execute a hard stop already authorized in the runbook. When corrupted data, data leaks, or severe user impacts are detected, on-call responders must be empowered to stop traffic ramps and initiate emergency actions per procedure.

## 6. Controlling rollouts on Kubernetes and cloud

### 6.1. Separate traffic control from rollout status

In progressive delivery, there are at least two control layers:

- **Rollout controller:** manages creating the new version, replicas, checkpoints, and deployment progression.
- **Traffic router:** decides which requests go to stable and which go to canary.

These two layers may be integrated in one tool or operated independently. Pausing a rollout does not necessarily route traffic back to stable. Similarly, setting canary weight to 0 does not necessarily delete canary Pods or stop the controller. Runbooks must specify commands or procedures for each layer.

Standard Kubernetes Deployments support pausing and resuming rollouts, but do not natively provide per-request weighted traffic. To implement Canary with traffic control, use an ingress controller, Gateway API implementation, service mesh, or progressive delivery controller such as Argo Rollouts/Flagger. Verify the capabilities of the controller and version in use.

### 6.2. Corresponding actions

| Decision | Rollout controller | Traffic router | Monitoring |
|---|---|---|---|
| Hold | Do not promote to next step | Keep current weight | Continue measuring at current checkpoint |
| Continue | Promote or allow next step | Increase weight per plan | Open new measurement window |
| Pause | Pause/freeze controller | Hold or reduce weight based on risk | Investigate, verify resume conditions |
| Abort | Abort/stop rollout, roll back revision, or scale new version per runbook | Set canary weight to 0 or route 100% to stable | Confirm stable is healthy and data is safe |

Example native Kubernetes commands to pause a Deployment rollout:

```bash
kubectl rollout pause deployment/checkout
kubectl rollout status deployment/checkout
kubectl rollout resume deployment/checkout
```

These commands control Deployment rollout mechanics; they do not set Canary traffic percentages. When using Argo Rollouts or other tools, run pause, promote, and abort via that tool's CLI/API. When aborting, you may need to shift routes first before rolling back or scaling workloads per runbook so new requests do not hit the faulty version.

### 6.3. Progressive delivery on cloud

With cloud load balancers or release platforms offering traffic shifting, the four decisions carry the same meaning:

- Hold: maintain current target group or backend weights.
- Continue: increase weight for the new version's target group.
- Pause: stop automation or pipelines, preserve a safe configuration, and investigate.
- Abort: shift weights back to the stable target group, halt the release, and restore the previous version.

Verify health checks, connection draining, route convergence time, and target-group modification permissions. Never assume a rollback succeeded simply because a pipeline failed; inspect which backend actually receives production traffic.

## 7. Practical example: Canary for a checkout service

Suppose the checkout service is running version `v1`. The team deploys `v2` with a traffic-ramp plan of 5%, 10%, 25%, 50%, and 100%. Prior to release, the team agrees on illustrative guardrails:

| Metric | Continue criteria | Hard stop criteria |
|---|---|---|
| Error rate | Canary vs. stable difference at most 0.10 percentage points | Canary error rate exceeds 1% over 5 minutes or severe transaction errors occur |
| p95 latency | No more than 15% higher than stable | More than 50% higher than stable continuously for 5 minutes |
| Payment success | No significant drop vs. stable | Corrupted transactions detected or success rate drops past business threshold |
| Data | No schema errors or mismatches | Evidence of data corruption or loss |
| Sample size | At least 5,000 canary requests and 10 minutes observed | Hard stops do not wait for full sample size |

These thresholds are illustrative lab examples. Real services must set thresholds based on SLOs, baselines, transaction types, and acceptable loss.

**Checkpoint 1 — 5% traffic:** canary error rate is 0.12%, stable is 0.10% (0.02 percentage points higher); p95 is 8% higher than stable. However, canary received only 1,200 requests after 10 minutes, short of 5,000 requests. Decision: **Hold** at 5%, continue collecting samples.

**Checkpoint 2 — still 5%:** canary has now received 5,800 requests over 18 minutes; error rate and latency remain within thresholds, payment success matches stable, and no data errors exist. Decision: **Continue** and ramp to 10%.

**Checkpoint 3 — 10%:** metrics dashboards stop updating due to a collector failure, while no application errors are apparent. Guardrails cannot be verified. Decision: **Pause** the controller; keep 10% traffic only if on-call confirms alternate indicators and acceptable risk. If safe observation is impossible, return traffic to stable while restoring telemetry.

**Checkpoint 4 — after telemetry recovers:** if metrics confirm canary stays within thresholds and samples are sufficient, the team can resume and decide to continue. However, if `v2` is found writing incorrect payment statuses, the decision must be **Abort**: route traffic back to `v1`, halt the rollout, identify impacted transactions, and execute the data recovery procedure.

```mermaid
flowchart TD
    A[Checkpoint 5%] --> B{Samples sufficient and guardrails pass?}
    B -- Insufficient samples, no errors --> C[Hold at 5%]
    C --> A
    B -- Pass --> D[Continue to 10%]
    B -- Telemetry or dependency unclear --> E[Pause rollout]
    E --> F{Can observe safely?}
    F -- Yes --> G[Keep current traffic, investigate]
    G --> A
    F -- No --> H[Return traffic to stable]
    B -- Hard stop --> I[Abort and roll back]
```

## 8. Logging decisions and resume conditions

Every Hold, Continue, Pause, or Abort must be recorded. A brief record should contain:

- Timestamp, environment, service, versions, and current traffic percentage.
- Measurement window, sample size, and metric sources used.
- Observed canary and stable values, and guardrails passed or breached.
- Decision, rationale, proposer, approver, and implementer.
- Actions executed in both the rollout controller and traffic router.
- Conditions required to continue, resume, or close the release.

After a Pause, do not auto-resume merely because time has elapsed. Confirm the root cause is resolved, telemetry is reliable again, current traffic is safe, an accountable owner is present, and guardrails can be re-evaluated. If safe conditions cannot be restored within the allotted timeframe, consider Abort rather than leaving a rollout hanging indefinitely.

After an Abort, confirm traffic has left the new version, stable handles normal load, metrics recover, and data has been checked. Preserve necessary logs, traces, and artifacts for root-cause analysis before tearing down the canary environment.

## 9. Decision checklist at each checkpoint

- [ ] Actual traffic share and versions receiving requests verified.
- [ ] Observation window and sample size meet plan requirements.
- [ ] Error rate, latency, resources, and dependencies within guardrails.
- [ ] Business metrics and data integrity show no anomalies.
- [ ] Canary compared against stable over the same period and metric definitions.
- [ ] No active hard stops or unresolved critical alerts.
- [ ] Sufficient capacity exists to increase to the next traffic step.
- [ ] Decision-makers and operators are available.
- [ ] Actions for rollout controller and traffic router specified separately.
- [ ] For Pause or Abort, runbooks and post-action stability verification criteria exist.

Progressive delivery is safe when every checkpoint has clear criteria and accountable owners. Hold enables collecting additional evidence, continue expands when guardrails pass, pause freezes to investigate uncertainties, and abort halts unacceptable risks. Decisions must rely on observed data and verified actions across both the rollout controller and the traffic router.
