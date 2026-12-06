# Combining Automated Analysis with Manual Approval Gates

> **Chapter:** Progressive Delivery  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** combining automated metric analysis with human approval gates in progressive delivery; deciding to ramp traffic, hold rollout, abort, or roll back based on technical health, SLOs, business metrics, and operational context on Kubernetes or cloud.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the distinct roles of automated analysis and manual approval.
2. Design automated PASS, FAIL, and INCONCLUSIVE conditions for each traffic-ramp step.
3. Identify when an accountable human must review context and approve promotion.
4. Combine technical metrics, business indicators, data quality, and dependency health.
5. Implement pause/approval points with Argo Rollouts or CI/CD pipelines on Kubernetes/cloud.
6. Ensure traffic-ramp, halt, and rollback decisions have evidence, accountable owners, and an audit trail.

## 2. Why combine automation with manual approval?

**Progressive delivery** delivers a new version to users in controlled steps. A Canary may start at 1% or 5% traffic, then step up to 10%, 25%, 50%, and 100% as safety conditions are met.

Automated analysis can continuously read metrics, compare Stable and Canary, and check error rates, latency, saturation, queue lag, and business indicators. However, automated data does not always reflect full context: a sales campaign may be underway, a downstream outage may be occurring, financial close may be in progress, a schema migration may be incomplete, or another concurrent release may be interacting.

Manual approval allows an accountable person to weigh those factors before expanding scope. Conversely, humans cannot inspect every request or detect every regression as rapidly and consistently as a well-configured metrics system.

The two mechanisms complement each other:

- **Automated analysis** answers: "Do measurable signals meet the defined thresholds?"
- **Manual approval** answers: "Given the current evidence and operational context, should we accept the next step's risk?"

Never treat manual approval as a way to bypass a failed technical gate. If security flaws, data loss, monetary calculation errors, or severe SLO breaches appear, stop and investigate. An approver cannot turn a FAIL result into a PASS through an administrative override.

## 3. Dividing responsibilities between machines and humans

### 3.1. What does automated analysis handle?

Automated analysis fits measurable, repeatable, and clearly defined conditions:

- Canary Pod Ready/Available states, restart counts, OOMs, and startup failures.
- HTTP 5xx, timeouts, and error rates by version.
- p95/p99 latency against SLOs and Stable baselines.
- CPU, memory, throttling, connection pools, and saturation.
- Database query latency, locks, connections, and replication lag.
- Queue backlogs, consumer lag, retries, and dead-letter queues.
- Business metrics such as successful payments, valid orders, or transaction completion rates.
- Data quality metrics and automatically verifiable invariants.

The system can evaluate every minute, enforce minimum sample counts, repeat measurements multiple times, and return PASS, FAIL, or INCONCLUSIVE. It can also abort the rollout when abort conditions are met.

### 3.2. What does manual approval handle?

Approvers evaluate factors difficult to encode fully in metrics:

- Does the change impact critical business flows or sensitive customer segments?
- Is there an active campaign, peak traffic event, financial close, or maintenance window?
- Are dependent services experiencing independent incidents?
- Are other releases or migrations running concurrently that might skew results?
- Is the next user scope aligned with the rollout plan?
- Does the on-call team have capacity to monitor and respond if the next step fails?
- Is rollback still feasible regarding capacity, data, and contracts?
- Are there business, security, or operational requirements needing confirmation before expansion?

Approvers should rely on dashboards, analysis results, change records, and runbooks. Do not approve merely because a pipeline is waiting or a release window was pre-scheduled.

### 3.3. Defining decision authority

| Decision | Well-suited for automation | Human role |
|---|---|---|
| Are Pods ready? | Readiness/availability checks | Investigate if probes or dependencies fail |
| Are error rate/latency within limits? | Query metrics, compare baseline and thresholds | Assess traffic mix and severity |
| Are there enough samples? | Check request count and observation window | Extend window or run supplemental synthetic tests |
| Is there a critical fault? | Alert/abort on explicit conditions | Trigger incident response |
| Should traffic increase? | Propose promotion when gates PASS | Approve/hold based on context |
| Should we roll back? | Auto-abort on hard gate violation | Coordinate data and dependency handling |

For emergency stops, prioritize immediate protective actions. Do not put a manual approval gate in front of actions meant to stop faults from spreading.

## 4. Architecture of a two-layer progressive delivery loop

```text
Build and test artifact
          |
          v
Deploy Canary, check health
          |
          v
Set traffic to small level
          |
          v
Automated analysis
  - technical metrics
  - SLO / business metrics
  - sample size / data quality
          |
          v
       Result?
      /    |      \
    FAIL  INCONCLUSIVE  PASS
     |        |          |
     v        v          v
   Abort    Hold /    Manual approval
   / stop  collect    + context review
           samples       |
                         v
                     Decision?
                    /          \
                  HOLD        APPROVE
                   |             |
                   v             v
              Investigate   Ramp traffic
                            / next step
                                 |
                                 v
                            Observe again
                                 |
                                 v
                            100% + verify
```

Manual approval can be placed after each traffic level, or at high-risk milestones like 5% → 25%, 25% → 50%, and 50% → 100%. For low-risk changes, some steps may auto-promote if gates pass. For changes affecting payments, data, or security, more review checkpoints are needed.

**Distinguishing the two control layers:**

1. **Automated gate:** measurable conditions that must pass; if FAIL, stop/abort per policy.
2. **Human gate:** an authorized person reviews context and either approves or holds the rollout.

If analysis is INCONCLUSIVE due to insufficient data, hold the rollout by default and collect more data. Never automatically treat INCONCLUSIVE as PASS to advance to approval.

## 5. Designing automated metrics and thresholds

### 5.1. Choose metrics directly tied to risk

Each metric needs a name, meaning, data source, label distinguishing Stable/Canary, measurement window, PASS/FAIL thresholds, minimum sample count, failure action, and accountable owner.

| Group | Metric | Gate example |
|---|---|---|
| Availability | Pod Ready, restarts, HTTP 5xx | No crash loops; error rate within threshold |
| Latency | p95/p99 | No SLO breach and no significant regression |
| Capacity | CPU, memory, throttling, DB connections | Headroom remains for next traffic step and rollback |
| Dependencies | Downstream timeouts, retries, circuit breakers | No increased errors in dependent services |
| Queues | Consumer lag, retries, DLQ | Backlog does not grow continuously |
| Business | Payment success, order completion, duplicates | No business invariant violations |
| Data | Schema errors, reconciliation mismatches | No lost, duplicated, or corrupted data |

### 5.2. Compare Canary against concurrent Stable

Comparing aggregate metrics before and after deploy can mislead if load, endpoint mix, or time of day differs. Compare both groups over the same window and for equivalent request types:

- Canary error rate vs. Stable error rate.
- Canary p95/p99 vs. Stable on the same endpoint or transaction type.
- CPU/memory per request or throughput, not just total utilization.
- Business outcomes by equivalent cohort, tenant, or transaction group.

If Canary receives more DB write requests while Stable handles mostly reads, a higher aggregate p95 on Canary is not necessarily caused by new code; stratify data for a fair comparison.

### 5.3. Distinguishing FAIL and INCONCLUSIVE

- **PASS:** sufficient samples, valid query, comparable new and Stable data, all conditions within thresholds.
- **FAIL:** query returns evidence of threshold violation or a predefined stop condition.
- **INCONCLUSIVE:** insufficient samples, query failure, missing metrics, delayed telemetry, or two groups cannot be reliably compared.

Zero Canary requests does not mean a 0 error rate—it means missing data. Empty query results must be handled explicitly so the system does not accidentally treat them as success.

### 5.4. Avoiding overly sensitive or overly loose thresholds

Thresholds must reflect baselines, SLOs, and severity. If baseline error rate is 0.1%, a 5% threshold may be too loose. Under low traffic, one error across a few requests can yield a high percentage without proving a regression. For severe faults like incorrect monetary amounts, a single confirmed case may warrant an immediate stop despite a very low overall average rate.

Establish **hard gates** for security, data, and transaction correctness, and **statistical gates** for error rate, latency, and saturation. Hard gates must never be obscured by averages or composite scores.

## 6. Building accountable manual approval gates

A useful manual gate must answer: who approves, what are they approving, based on what evidence, is there a deadline, and what happens if nobody responds.

### 6.1. Contents of an approval packet

Before ramping traffic, provide a packet containing:

1. Release ID, commit, image digest, and environment.
2. Stable/Canary versions and current traffic split.
3. Analysis results: PASS/FAIL/INCONCLUSIVE, sample count, and observation duration.
4. Dashboards for error rate, latency, saturation, dependencies, and business metrics.
5. Comparison against the concurrent Stable baseline.
6. Open alerts, related incidents, or other concurrent changes.
7. Schema migration status, API/event compatibility, and side effects.
8. Stable capacity for rolling back to 100%, and known-good image/config revision.
9. Proposed next traffic level and rationale.
10. Proposer, approver, expiration deadline, and change record.

The approval packet should link directly to accessible dashboards or logs rather than merely capturing static point-in-time screenshots.

### 6.2. Roles and responsibilities

- **Release owner:** prepares the plan, metrics, and evidence.
- **Service owner:** confirms technical health, contracts, and rollback readiness.
- **Business owner/product owner:** evaluates business impact and the next cohort.
- **On-call/SRE:** evaluates operability, alerts, capacity, and system health.
- **Approver:** accountable for the promotion decision per release policy.

In small teams one person may hold multiple roles, but the final decision-maker must be explicitly recorded. For high-risk changes, organizational policy may require two independent sign-offs.

### 6.3. Policy when no approver responds

Define whether manual pauses expire, whether expiration leads to hold/abort/escalation, who serves as backup approver, whether after-hours auto-promotion is ever allowed, and which conditions strictly require human sign-off.

The safe default for a manual gate is to **hold the rollout in a waiting state** when no approval is given. Never auto-promote simply because a timeout expired.

## 7. Automated analysis example with Argo Rollouts

Argo Rollouts supports defining Canary steps, metric analysis via AnalysisTemplate, and pausing rollouts to await manual decisions.

### 7.1. AnalysisTemplate querying Prometheus

Suppose Prometheus scrapes `http_requests_total` with `service`, `track`, and `code` labels, and Canary carries `track="canary"`. Queries and labels must be adapted to actual metrics.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: checkout-canary-health
spec:
  args:
    - name: service
  metrics:
    - name: canary-error-rate
      interval: 1m
      count: 5
      successCondition: len(result) > 0 && result[0] <= 0.01
      failureLimit: 2
      inconclusiveLimit: 2
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{
              service="{{args.service}}",
              track="canary",
              code=~"5.."
            }[5m]))
            /
            clamp_min(
              sum(rate(http_requests_total{
                service="{{args.service}}",
                track="canary"
              }[5m])),
              1
            )
```

Illustrative semantics:

- Takes one measurement per minute over a 5-minute metric window.
- Requires a non-empty query result and error rate at or below 1% to satisfy `successCondition`.
- Allows up to two failed measurements before marking the analysis failed.
- Insufficient-data results can transition to INCONCLUSIVE depending on configuration and provider output.

This is not a universal production threshold. Add minimum request counts, Stable comparisons, latency, business metrics, and hard gates. Queries must return the exact data type expected by the Analysis provider, and labels must actually exist in the metrics.

### 7.2. Rollout with analysis and manual pause

A condensed example assuming Stable/Canary Services and ingress-nginx traffic routing are already configured. Full selectors, Pod templates, and routing depend on the cluster:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout-api
spec:
  replicas: 10
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - containerPort: 8080
  strategy:
    canary:
      stableService: checkout-stable
      canaryService: checkout-canary
      trafficRouting:
        nginx:
          stableIngress: checkout-ingress
      steps:
        - setWeight: 5
        - analysis:
            templates:
              - templateName: checkout-canary-health
            args:
              - name: service
                value: checkout-api
        - pause: {}
        - setWeight: 20
        - analysis:
            templates:
              - templateName: checkout-canary-health
            args:
              - name: service
                value: checkout-api
        - pause: {}
        - setWeight: 50
        - analysis:
            templates:
              - templateName: checkout-canary-health
            args:
              - name: service
                value: checkout-api
        - pause: {}
```

Expected flow:

1. The Rollout sets 5% traffic to Canary.
2. AnalysisRun automatically queries metrics.
3. If analysis FAILS, the rollout transitions to aborted state per controller behavior.
4. If analysis PASSES, the rollout stops at `pause: {}` waiting for an authorized human.
5. The approver inspects dashboards, change records, and dependency health before allowing promotion.
6. The process repeats at 20% and 50%; the next step can shift traffic to 100% after the final gate passes.

`pause: {}` is an indefinite manual pause with no auto-expiring duration. A pause with `duration` is a time wait, not human approval. Production configurations must add selectors, ingress/Gateway routing, and appropriate AnalysisTemplates.

### 7.3. Monitoring and approving

Monitor the rollout and AnalysisRuns using:

```bash
kubectl argo rollouts get rollout checkout-api --watch
kubectl get analysisruns
kubectl describe rollout checkout-api
```

After review and approval, an authorized operator can advance the current pause step using the Argo Rollouts CLI:

```bash
kubectl argo rollouts promote checkout-api
```

Promotion must be executed by an identity with proper permissions. Verify CLI behavior for the installed version and record who promoted, when, from what weight, and to which step. Do not use flags that skip all pauses if policy requires milestone-by-milestone review.

To stop the rollout:

```bash
kubectl argo rollouts abort checkout-api
```

Abort stops Canary progression; afterward, verify stable traffic, workload state, and data. Abort does not automatically undo business side effects or schema migrations.

## 8. Integrating approvals with CI/CD and change management

Not every team uses Argo Rollouts. A CI/CD pipeline can create an approval checkpoint after automated analysis finishes:

```text
Deploy Canary
    |
    v
Run automated analysis
    |
    +-- FAIL ----------> Stop / abort
    |
    +-- INCONCLUSIVE --> Hold / collect more data
    |
    +-- PASS ----------> Publish approval packet
                              |
                              v
                         Manual approval
                          /          \
                      Reject       Approve
                        |             |
                        v             v
                   Hold/rollback   Promote next step
```

Pipelines can use CI/CD platform manual approval tasks, change tickets, or release management workflows. Approval must bind to the exact release ID and revision; if artifacts or configs change after approval, the previous approval is invalidated.

### Minimum audit contents

Record release ID, commit, image digest, environment, namespace, version, traffic percentage before/after promotion, AnalysisRun ID, metric window, query, dashboard, approver identity, timestamp, decision, rationale, and post-promotion/rollback check results.

Enforce least privilege: dashboard viewers do not automatically need promote permissions; pipeline service accounts receive only required scopes; production actions require audit logging. Never share tokens or use generic shared accounts for approvals.

## 9. Handling analysis and approval states

| Analysis state | Manual gate state | Action |
|---|---|---|
| PASS | Pending review | Hold pause, generate approval packet |
| PASS | Approved | Promote to next traffic level |
| PASS | Rejected | Hold or abort based on rationale and policy |
| INCONCLUSIVE | Any | Do not promote; gather more samples or fix telemetry |
| FAIL due to metric regression | Any | Stop/abort per hard gate, investigate |
| FAIL due to query/provider error | Any | Hold rollout, fix analysis |
| PASS but external incident ongoing | Pending review | Approver holds rollout, assesses noise and impact |
| PASS but Stable lacks rollback capacity | Pending review | Do not increase traffic until capacity is restored |

An observability system failure does not mean the application is broken, nor is it proof that the application is safe. If Prometheus is unavailable, a query is malformed, or metrics are not being scraped, hold the rollout and restore observability before promoting.

### 9.1. Do not let approvals become indefinite bottlenecks

Define response SLAs, backup approvers, escalation paths, and expiration actions. Upon timeout, hold or abort; never auto-promote by default. Limit how long a Canary remains at any weight to avoid running two versions indefinitely.

### 9.2. Do not let automation obscure accountability

Even if a dashboard displays "Analysis Successful," the approver still needs to know which queries ran, whether sample sizes were sufficient, whether labels matched, and whether hard gates were checked. A green pipeline status does not replace operational responsibility.

## 10. Handling rollbacks after passing multiple approval gates

Once a rollout has cleared one or more approval gates, faults can still emerge at any stage. Distinguish between:

1. **Halt promotion:** hold traffic at the current level for investigation.
2. **Traffic rollback:** set Canary weight to 0 or route back to Stable.
3. **Application rollback:** restore the previous image/revision.
4. **Feature rollback:** disable a feature flag if the bug belongs solely to flag-gated behavior.
5. **Data recovery:** fix, reconcile, or compensate corrupted data/side effects.

Before rolling back, verify that Stable has sufficient capacity, old images/configs still exist, schemas/events/caches/API contracts remain compatible, what data or messages Canary has emitted, and whether in-flight requests need draining.

With Argo Rollouts, aborting a Canary is not a database recovery command. If metrics show an application bug and Stable remains compatible, you can abort and route traffic back to Stable per controller configuration. If data corruption has entered shared systems, trigger incident response and separate data recovery.

After rollback, check routing backends, per-version metrics, smoke tests, and business invariants. Close the incident only once data and business behavior are verified.

## 11. Real-world scenarios

### Scenario A — Analysis PASSES, but peak traffic is approaching

Canary has good error rates and latency. However, operations knows the system enters a major peak in 10 minutes, Stable is near capacity limits, and no high-load test has run.

- Automated analysis: PASS at current load.
- Manual review: identifies capacity risk and lack of load representativeness.
- Decision: HOLD, keep current traffic or reduce Canary; add capacity/load testing before increasing.

### Scenario B — Analysis INCONCLUSIVE due to insufficient data

Canary receives 1% of requests, but service traffic is low. Prometheus returns few samples and p99 is noisy.

- Automated analysis: INCONCLUSIVE.
- Manual review: cannot infer safety.
- Decision: hold weight, extend observation time, or run safe synthetic tests; do not promote.

### Scenario C — Analysis PASSES, but a rare business fault is found

Technical dashboards look healthy, yet one confirmed transaction miscalculated money.

- Statistical gate: may still PASS due to a low average error rate.
- Hard business gate: immediate FAIL.
- Decision: halt promotion, isolate affected transactions, shift traffic off Canary if safe, and trigger data reconciliation.

### Scenario D — Analysis FAILS due to Prometheus disconnect

The provider returns no data, making error rate determination impossible.

- Automated analysis: provider error or INCONCLUSIVE depending on config.
- Manual review: no reliable health evidence.
- Decision: hold rollout, fix monitoring/provider; do not approve traffic expansion.

## 12. Hands-on lab: building progressive delivery with approvals

**Context:** `checkout-api` has Stable v1 and Canary v2. The team wants to ramp traffic 5% → 20% → 50% → 100%. The system uses Prometheus and Argo Rollouts; payments are business-critical.

### Tasks

1. List automated metrics for health, error rate, latency, DB, queues, and payment success.
2. Define hard gates requiring immediate abort, such as incorrect monetary amounts, duplicate records, or security bugs.
3. Configure observation windows, minimum sample counts, and handling when queries return no data.
4. Write an AnalysisTemplate for error rate and latency; add sample sufficiency and Stable comparisons.
5. Create Rollout steps: 5%, analysis, manual pause; 20%, analysis, manual pause; 50%, analysis, manual pause.
6. Identify approvers for each milestone and contents of the approval packet.
7. Rehearse three cases: PASS, INCONCLUSIVE, and FAIL.
8. Record approver identity, release ID, analysis result, and weight before/after one approval.
9. Simulate a rollback after the 20% milestone; verify Stable receives traffic and data has no errors.
10. Measure the time from analysis completion to decision, and rollback duration.

### Example decision matrix

| Attempt | Current weight | Analysis | Business gate | Manual review | Decision |
|---|---:|---|---|---|---|
| 1 | 5% | PASS | PASS | Pending | Await approval |
| 2 | 5% | PASS | PASS | Approved | Ramp to 20% |
| 3 | 20% | INCONCLUSIVE | Insufficient samples | No promotion review | Hold 20% |
| 4 | 20% | PASS | FAIL: incorrect amount | Any | Abort/incident |
| 5 | Post-fix | PASS | PASS | Approved | Proceed per new plan |

The severe business failure in attempt 4 must trigger an immediate halt without waiting for the window to end or human review.

### Self-check questions

1. **Does an Analysis PASS automatically mean promotion is approved?**  
   *No, if the workflow includes manual gates. PASS confirms measurable criteria; an authorized person must still review context and approve.*

2. **Can an approver accept an INCONCLUSIVE analysis to ramp traffic?**  
   *Not by default. Gather more data or repair observability before relying on evidence.*

3. **Why shouldn't approvers be allowed to override data or security hard gates?**  
   *Because these protect system integrity; approval does not eliminate real impact or incident response obligations.*

4. **How does `pause: {}` differ from a pause with a duration?**  
   *A durationless pause waits for a manual decision; a pause with a duration resumes automatically after waiting and is not proof of approval.*

5. **Does aborting a Canary undo transactions already written by v2?**  
   *No. Separate reconciliation, correction, or compensation of data/side effects is required.*

6. **What should be done if Prometheus disconnects during a rollout?**  
   *Hold the rollout in a safe state, restore observability, and proceed only when reliable data is available.*

## 13. Pre-enablement checklist for manual/automatic gates

**Automated analysis**

- [ ] Metrics distinguish Stable and Canary by accurate version/track labels.
- [ ] Queries return valid outputs and handle empty data explicitly.
- [ ] Minimum sample counts and observation windows are clearly defined.
- [ ] PASS/FAIL/INCONCLUSIVE thresholds are established.
- [ ] Hard gates exist for critical security, data, and business faults.
- [ ] Alerts fire when providers, queries, or telemetry fail.
- [ ] Capacity gate exists for Stable during rollback.

**Manual approval**

- [ ] Primary and backup approvers are designated.
- [ ] Approval packets include release ID, metrics, dashboards, and change records.
- [ ] Timeouts and non-response actions are defined.
- [ ] Promote/abort permissions are restricted and audit-logged.
- [ ] Approvals are bound to the exact image digest, config, and revision.
- [ ] Approvers cannot bypass a failed hard gate.

**Rollback and completion**

- [ ] Path exists to route traffic back to Stable.
- [ ] Stable images/configs remain ready.
- [ ] API/schema/event compatibility holds throughout the rollback window.
- [ ] Data and side-effect reconciliation plan is ready.
- [ ] Post-rollback routing, smoke tests, and business metrics verified.
- [ ] After reaching 100%, monitoring continues before decommissioning Stable and closing the release.

**Conclusion:** automated analysis provides continuous, consistent metric evaluation; manual approval adds judgment around context, risk, and accountability. A sound workflow requires PASS analysis and sufficient samples before promotion decisions, holds INCONCLUSIVE states to gather more evidence, and halts immediately when hard gates fail. Every approval must be tied to the exact release, decision-maker, evidence, and verified rollback plan.
