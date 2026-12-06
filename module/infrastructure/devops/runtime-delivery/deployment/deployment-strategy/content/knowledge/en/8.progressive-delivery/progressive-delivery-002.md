# Designing the Stage Sequence for Testing, Expansion, and Completion Verification

> **Chapter:** Progressive Delivery  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

Progressive Delivery is the practice of bringing a release to production through a sequence of controlled stages. At each stage, the release team limits the user scope or traffic volume exposed to the new version, observes technical and business signals, and then decides to **continue, hold for observation, abort, or roll back**.

A good sequence does not merely list traffic percentages like 1%, 5%, 25%, 50%, and 100%. It must define the objective of each step, the conditions required to advance, the observation duration, the minimum sample size, the decision owner, and the actions to take when signals are abnormal. Without these conditions, stepping up traffic percentages is just changing weights, not controlled progressive delivery.

After this lesson, learners can:

- Design stages from pre-release verification through completion confirmation.
- Define traffic percentages or cohorts, hold durations, and promotion criteria for each step.
- Establish baselines, guardrails, and version-scoped technical/business metrics.
- Distinguish pass, fail, and insufficient-data (inconclusive) outcomes.
- Automate analysis, manual approvals, rollout halts, and rollbacks.
- Apply the stage sequence on Kubernetes or cloud and rehearse it in staging.

## 1. Principles for designing a stage sequence

### 1.1. Each stage must answer a specific question

A release step is only useful if it reduces a specific uncertainty. For example:

| Stage | Question to answer |
|---|---|
| Pre-release checks | Are the artifact, configuration, data, and infrastructure ready? |
| Internal / smoke test | Does the new version start, connect to dependencies, and execute basic flows? |
| Very small traffic | Does the new version trigger severe errors when receiving real requests? |
| Controlled expansion | Do errors, latency, and business outcomes remain stable under higher load? |
| Full traffic | Can the new version handle full production load? |
| Bake time / verification | Do delayed, periodic, or segment-specific issues emerge? |
| Close release | Can the rollback window be closed, old resources removed, and results recorded? |

Not every service requires all stages or the same number of steps. A low-risk internal service may use fewer steps; payment, identity, or critical data systems may require internal cohorts, small traffic steps, multiple observation stages, and manual approvals.

### 1.2. Separate artifact deployment from traffic shifting

Progressive Delivery typically involves two related but distinct streams:

- **Version deployment:** creating Pods/instances, configuration, health checks, and capacity for the new version.
- **Traffic distribution:** deciding which requests or users are served by the new version.

Rolling Update can replace Pods gradually without guaranteeing an exact request percentage reaching the new version. Canary with weighted routing controls request ratios or cohorts as designed. Basic Blue-Green typically provisions the new environment and switches routes; ramping traffic by percentage requires adding traffic splitting. Therefore, the release plan must specify the actual routing mechanism rather than inferring traffic percentages from Pod counts.

### 1.3. Separate hard constraints from optimization goals

Before designing the sequence, identify non-negotiable constraints:

- Maximum downtime and minimum serving endpoints.
- Reserve capacity, quotas, and dependency limits.
- Maximum exposure allowed at each stage.
- Compatibility between old and new versions for schemas, APIs, events, and data.
- RTO/RPO, rollback time, and data safety conditions.
- Approval authority and change-control requirements.

Only then should you optimize release speed, cost, observation time, and automation level. Never increase traffic simply because a wait timer expired if metrics lack sufficient samples or unexplained alerts remain.

## 2. Preparation before the first stage

### 2.1. Define the release unit and change scope

Explicitly document which artifact is being released and which components change together:

- Image digest, build ID, source commit, and chart/manifest version.
- ConfigMaps, feature flags, secret references/versions, and policies.
- API contracts, database schemas, events/messages, and cache keys.
- Migrations, background jobs, queue consumers, and external side effects.
- Scope of users, regions, tenants, or request groups included in the rollout.

Changing the image, schema, gateway policy, and feature flag simultaneously makes root cause identification difficult when errors arise. Whenever possible, split changes into independent release units or explicitly document order and dependencies.

### 2.2. Verify rollback readiness before starting

Before sending production traffic to the new version, verify that:

1. The old artifact still exists and can be redeployed.
2. Configurations, secret references, permissions, and infrastructure for the old version remain usable.
3. New schemas and data remain compatible with the old version throughout the rollback window.
4. Requests, transactions, or messages processed by the new version can be reconciled or compensated.
5. Procedures to return traffic to stable and designated owners are in place.
6. Rollback duration has been measured in staging or a recent drill.

Application rollback does not automatically undo committed data, sent webhooks, delivered emails, or third-party transactions. For those changes, idempotency, outbox/inbox patterns, reconciliation, or compensation workflows are required.

### 2.3. Establish a baseline

A baseline is the operating level of the stable version under comparable load and user groups. Capture the baseline over a representative interval, including peak hours or critical business cycles if applicable.

| Signal group | Metric examples |
|---|---|
| Reliability | Request success rate, 5xx, timeouts, retries, and per-endpoint errors |
| Performance | p50/p95/p99 latency, throughput, queue lag, and job processing time |
| Resources | CPU, memory, throttling, restarts, saturation, and connection counts |
| Dependencies | Database connections/locks, cache hit rate, upstream latency, and broker health |
| Business | Checkout success rate, confirmed payments, duplicate orders, or declined transactions |
| User | Flow completion rate, abandon rate, crashes, or support tickets |

Segment metrics by `version`, `release`, `environment`, region, and cohort wherever possible. Looking only at system-wide metrics can let high stable volume mask errors in a small canary.

## 3. Designing a standard stage sequence

The sequence below is a reference template for a production API with weighted routing. Percentages and durations are illustrative only; adjust them to traffic, risk level, SLOs, user types, and observability.

```mermaid
flowchart TD
    A[Preflight: artifact, config, data, capacity] --> B[Deploy candidate, health checks]
    B --> C[Internal smoke test]
    C --> D[1% traffic: detect severe faults]
    D --> E{Metrics pass and sample sufficient?}
    E -->|Yes| F[5% traffic: observe real requests]
    E -->|No| X[Hold, investigate or abort]
    F --> G{Metrics pass?}
    G -->|Yes| H[20-25% traffic]
    G -->|No| X
    H --> I{Metrics pass?}
    I -->|Yes| J[50% traffic]
    I -->|No| X
    J --> K{Metrics pass?}
    K -->|Yes| L[100% traffic]
    K -->|No| X
    L --> M[Bake time and business validation]
    M --> N{Release accepted?}
    N -->|Yes| O[Close rollback window and clean up]
    N -->|No| X
    X --> P[Return traffic to stable, reconcile data]
```

### 3.1. Stage and decision gate table

| Stage | Sample scope | Objective | Example promotion criteria |
|---|---|---|---|
| Preflight | No production traffic | Verify artifact, config, data, capacity, and rollback | All mandatory checks pass; no drift or unexplained errors |
| Deploy candidate | 0% or internal route | Start new version and verify readiness | Candidate Ready/Available, dependencies healthy, smoke tests pass |
| Internal cohort | Staff/test tenants | Validate real flows within limited scope | No severe errors; metrics and logs sufficient for tracing |
| Canary 1% | 1% requests or small cohort | Catch critical faults at low exposure | No guardrails violated; sufficient requests and observation time |
| Canary 5% | 5% | Confirm behavior at higher load | Error rate, latency, and business metrics within thresholds |
| Expansion 20–25% | 20–25% | Validate performance and dependencies under meaningful load | Capacity headroom remains; no rising error trend |
| Expansion 50% | 50% | Confirm stability with candidate bearing a large load share | Guardrails pass across a representative observation window |
| Full rollout | 100% | Shift all production traffic | Stable/candidate routing accurate; no errors exceeding guardrails |
| Bake time | 100% for defined period | Catch delayed issues and validate business outcomes | Required business cycles passed, data reconciliation clean |
| Close release | 100%, rollback window ends | Conclude release and clean up resources | Completion approved; old stable eligible for scheduled removal |

At each stage, the release controller can run automated analysis. Critical steps such as 50% or 100% may require manual approval depending on risk. Document who holds promotion authority and who holds abort authority.

### 3.2. Choosing traffic percentages and hold durations

There is no universal canary ratio for every system. One rule of thumb is to start at a low traffic level that generates sufficient observable samples within a reasonable time without exceeding acceptable risk.

For example, 1% of 100 requests/minute yields only about 1 request/minute for the candidate. After 5 minutes, 5 requests are not enough to conclude a low error rate. Low-traffic services may need internal cohorts, synthetic tests, longer observation windows, or targeted business test suites.

Hold durations should be based on:

- Minimum number of requests or transactions required for observation.
- Error manifestation delay and end-to-end business flow completion time.
- Traffic cycles (peak hours, batches, end-of-day, periodic syncs).
- Cache warm-up, scale-up, and connection pool stabilization times.
- Time needed for metrics and alerts to reflect changes.

Only increase the percentage when both duration and sample conditions are satisfied. If duration passes without enough samples, hold the stage or run supplemental tests; if samples arrive very quickly before a critical business cycle occurs, continue observing.

## 4. Building release gates and guardrails

### 4.1. Categorizing results

Each metric/gate should have at least three states:

| State | Meaning | Action |
|---|---|---|
| **Pass** | Sufficient samples and all conditions within thresholds | Allow promotion if other gates also pass |
| **Fail** | Evidence of threshold violation or critical fault | Halt rollout; abort or roll back based on severity |
| **Inconclusive** | Insufficient samples, missing metrics, or unreliable observability | Hold current percentage; restore telemetry or collect more data |

Never treat "no alerts" as Pass if dashboards are receiving no data. Telemetry loss during a release is a reason to hold or stop, because the team no longer has evidence to safely increase exposure.

### 4.2. Guardrail examples

Thresholds should be derived from SLOs, baselines, and business requirements. The table below illustrates how to write conditions, not default values:

| Guardrail | Example condition | Response on violation |
|---|---|---|
| 5xx rate | Does not exceed baseline beyond allowance in a 5-minute window | Halt promotion; roll back if severe or sustained |
| p95 latency | Within SLO and no significant regression vs. concurrent stable | Hold percentage, inspect dependencies and resources |
| Transaction success rate | Does not drop beyond agreed threshold | Abort/rollback and reconcile transactions |
| Crashes/restarts | No restart loops or abnormal restart increases | Stop immediately and inspect startup/liveness/config |
| Dependency saturation | DB connections, queue lag, CPU, or upstream below protection thresholds | Stop increasing traffic; shed load or roll back if spreading |
| Error budget | Error budget burn stays within release policy | Stop promotion when burn rate exceeds limit |

### 4.3. Comparing candidate against stable

Whenever possible, compare both versions over the same time window and under the same load conditions. A system-wide metric can hide candidate failures because stable still handles the majority of requests.

Analyze:

- Error rate relative to each version's total requests, not just absolute error counts.
- Latency by endpoint and request type; separate heavy requests from light ones.
- Business metrics by tenant/cohort and transaction type.
- Resource usage per request or job to avoid confusing load growth with efficiency loss.
- Shared dependencies, as the candidate can impact stable even while stable's application metrics appear normal.

Avoid comparing non-equivalent groups. For instance, if the candidate receives only internal users while stable serves all external customers, error rates may differ due to request characteristics rather than version quality. Stratify groups or run controlled comparisons to reduce bias.

### 4.4. Sample size and confidence

A low error rate across a handful of requests does not prove system safety. Specify minimum sample sizes, observation times, and handling for insufficient data. For rare events such as failed transactions or tenant-specific bugs, observe enough relevant transactions or add targeted tests.

For example, the candidate handles 20 requests with zero errors. This does not prove the error rate is 0; a new bug may occur only on rarely used endpoints or under high load. Gates must account for volume, request distribution, and potential fault severity.

## 5. Automating promotion, hold, and abort

### 5.1. Promotion rules

Each step should clearly define:

```text
PROMOTE when:
  - health checks pass
  - technical metrics meet thresholds
  - business metrics meet thresholds
  - minimum sample size reached
  - minimum observation time elapsed
  - no critical alerts or new drift
  - dependencies have remaining capacity

HOLD when:
  - insufficient samples or metrics inconclusive
  - telemetry interrupted
  - warning alerts require investigation with unconfirmed impact

ABORT/ROLLBACK when:
  - critical fault or guardrail failure
  - data or side effects face safety risks
  - candidate cannot recover within allowed time
```

Separate `hold` and `abort` actions. Hold maintains the current percentage while the team investigates; abort stops the rollout and returns traffic to stable per runbook. Some errors require immediate rollback, while others only require holding to gather more data.

### 5.2. Manual and automated approvals

Automation suits quantitative metrics with reliable data sources and clear thresholds. Manual approval is valuable when evaluating business outcomes, high-risk changes, migrations, or events that metrics do not fully capture.

| Gate | Good fit for automation | May require manual approval |
|---|---|---|
| Artifact/config | Signatures, digests, policy checks, manifest diffs | Policy exceptions or permission changes |
| Health | Readiness, startup, restarts, endpoint probes | Evaluating complex functional faults |
| Low traffic | Error rate, latency, crashes | Feedback from internal test cohorts |
| 25–50% | SLOs, dependencies, business metrics | Schema changes or significant product impact |
| 100% | Ongoing health and guardrail monitoring | Go/no-go for critical releases |
| End of rollback window | Stable metrics, completed checklists | Release sign-off and permission to remove old stable |

Do not allow the same person to both relax a guardrail threshold and approve bypassing a gate without an audit record. Every override requires an accountable owner, justification, expiration, and evidence.

## 6. Implementing the stage sequence on Kubernetes

### 6.1. Required components

Kubernetes Deployment supports Rolling Update, readiness probes, and rollout status. To distribute weighted traffic and analyze each step, one or more additional components are typically needed:

- An ingress controller, gateway, or service mesh supporting weighted routing.
- A progressive delivery controller such as Argo Rollouts or Flagger.
- A metrics backend such as Prometheus along with dashboards/alerting.
- Analysis rules tied to version/candidate and stable.
- A pipeline or operators with promotion/abort permissions.

Standard Kubernetes Service selectors route endpoints by label; they do not provide exact request percentages like 95/5. If using only Deployment Rolling Update, understand that the ratio of new Pods does not guarantee the exact ratio of requests hitting the new version.

### 6.2. Argo Rollouts Canary example

The example below illustrates a 1% → 5% → 20% → 50% → 100% sequence with pause intervals and metric analysis steps. It assumes Argo Rollouts is installed on the cluster, Istio traffic routing is configured, stable/canary Services exist, and metrics carry the `track` label.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: catalog-api
  namespace: prod
spec:
  replicas: 10
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
  strategy:
    canary:
      stableService: catalog-stable
      canaryService: catalog-canary
      trafficRouting:
        istio:
          virtualService:
            name: catalog-vs
            routes:
              - primary
      stableMetadata:
        labels:
          track: stable
      canaryMetadata:
        labels:
          track: canary
      maxSurge: 25%
      maxUnavailable: 0
      steps:
        - setWeight: 1
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 5
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 20
        - pause:
            duration: 15m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 50
        - pause:
            duration: 20m
        - analysis:
            templates:
              - templateName: catalog-canary-check
        - setWeight: 100
        - pause:
            duration: 30m
        - analysis:
            templates:
              - templateName: catalog-canary-check
```

This is a structural example. Create `catalog-stable`, `catalog-canary`, VirtualService, and AnalysisTemplate resources matching your cluster. For the 100% step, decide whether bake time and manual approval are required before completing the rollout. `maxSurge`/`maxUnavailable` control Pods; traffic weights are enforced by the traffic router.

### 6.3. AnalysisTemplate example

The following template demonstrates evaluating 5xx rates via Prometheus:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: catalog-canary-check
  namespace: prod
spec:
  metrics:
    - name: canary-error-rate
      interval: 1m
      count: 5
      successCondition: result[0] <= 0.01
      failureLimit: 1
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{service="catalog-api",track="canary",status=~"5.."}[5m]))
            /
            sum(rate(http_requests_total{service="catalog-api",track="canary"}[5m]))
```

The 1% threshold is only an example. Actual metrics must match application label names and instrumentation. When the candidate has not received enough traffic, the query may have no samples or return an undefined result; handle inconclusive/insufficient-sample states explicitly instead of interpreting missing data as a 0 error rate. Add p95 latency, minimum request counts, and relevant business metrics.

### 6.4. Observation and control commands

With Argo Rollouts:

```bash
kubectl -n prod argo rollouts get rollout catalog-api --watch
kubectl -n prod get analysisruns.argoproj.io
kubectl -n prod argo rollouts promote catalog-api
kubectl -n prod argo rollouts abort catalog-api
kubectl -n prod argo rollouts undo catalog-api
```

These commands require the Argo Rollouts kubectl plugin and appropriate permissions. Before running `promote`, verify all gates and approvals per the release plan. `abort` halts canary progression; afterward, still confirm that stable receives traffic, data is reconciled, and side effects are handled.

## 7. Mapping the stage sequence to cloud

Cloud platforms can provide progressive deployment via deployment controllers, load balancer weighted targets, traffic splitting, feature flags, or release orchestration.

| Stage | Common mechanisms | Evidence to verify |
|---|---|---|
| Preflight | CI/CD policies, artifact registry, IaC plans | Digest, provenance, config diff, and access permissions |
| Candidate deploy | New instance/container group or separate environment | Health checks, capacity, and dependency connectivity |
| Internal cohort | Header/cookie/tenant routing or feature flags | Exact target user group, no traffic leakage outside cohort |
| Canary | Weighted target group, gateway, or service mesh | Actual request ratio, per-version metrics, and ability to set weight to 0 |
| Expansion | Increasing weight via release controller | Guardrails pass at each level and sufficient capacity |
| Full rollout | Switching listener/route to candidate | Targets healthy, connection draining, and stable errors/latency |
| Bake/close | Retaining old version or rollback target within window | Business metrics, data compatibility, and closure decision |

Service names, weight semantics, and propagation times vary across providers. Verify whether weights apply per request, connection, or target; check sticky sessions, connection reuse, DNS caching, deregistration delays, and actual rollback mechanics.

## 8. End-to-end example: checkout API

A checkout API is preparing to release v2. The team selects Canary because the gateway supports weighted routing, metrics are split by version, and the schema has been expanded so both v1 and v2 can read it.

### 8.1. Constraints and baseline

- Zero planned downtime accepted.
- First production step capped at 1% of requests.
- Must not exceed database connection limits.
- Track 5xx, p95 latency, and checkout success rate.
- Transactions must carry idempotency keys; events emitted via outbox.
- Keep v1 runnable for 24 hours post-cutover, provided data remains compatible.

The baseline is captured from stable over a representative window. The team sets promotion thresholds based on SLOs and normal metric variance, and specifies the minimum number of checkout requests to observe. If traffic is too low, a stage cannot auto-pass on duration alone.

### 8.2. Sample release sequence

| Step | v2 traffic | Minimum duration | Gate |
|---|---:|---:|---|
| Internal smoke test | 0% production | 10 minutes | Health, test checkout flow, DB and outbox working |
| Canary 1 | 1% | 10 minutes and sufficient samples | No critical 5xx; checkout success does not drop past threshold |
| Canary 2 | 5% | 10 minutes and sufficient samples | p95, 5xx, DB connections, and outbox lag pass |
| Expansion 1 | 20% | 15 minutes and sufficient samples | No degrading trends; capacity headroom remains |
| Expansion 2 | 50% | 20 minutes and sufficient samples | Technical and business metrics stable; release lead approval |
| Full | 100% | Continuous monitoring | All new traffic on v2; no guardrail violations |
| Bake | 100% | Across a representative business cycle | Order/payment reconciliation and metrics stable |
| Close | 100% | After 24-hour rollback window | Approval to remove v1 once data and operations meet conditions |

If 5xx exceeds the threshold at the 5% step, the team halts traffic expansion. If a severe fault impacts payments, they set v2 weight to 0 per the runbook, verify v1 is serving traffic, and reconcile transactions routed to v2. If metrics merely lack samples, hold at 5% or revert to cohort testing to gather more data; never auto-promote.

### 8.3. Decisions after each step

The release lead records:

- Configured weight and measured request percentage.
- Start/end timestamps and observed request/transaction counts.
- Stable/candidate metrics, baseline, and thresholds.
- Alerts, incidents, capacity changes, and dependency states.
- Pass/Fail/Inconclusive status and supporting evidence.
- Who approved promotion or decided to abort.
- Rollback actions and reconciliation results if halted.

## 9. Common mistakes when designing progressive delivery

| Design mistake | Consequence | Fix |
|---|---|---|
| Ramping weights on a fixed schedule | Candidate expands despite bad metrics or insufficient samples | Promotion must depend on gates and sample counts |
| Measuring only system-wide 5xx | Candidate errors hidden by stable | Split metrics by version, endpoint, and cohort |
| Treating missing metrics as success | Traffic increases without evidence | Use inconclusive state and hold |
| Canary percentage too small for traffic volume | Long observation without sufficient samples | Calculate volume, use internal cohorts, or add synthetic tests |
| Monitoring only CPU/memory | Misses business, data, or dependency faults | Add business and dependency metrics |
| No rollback window | Stable torn down before delayed bugs appear | Define retention period and exit criteria |
| Rolling back only by swapping images | Incompatible data or side effects | Verify schemas, idempotency, reconciliation, and compensation |
| Using Pod count as traffic percentage | Actual distribution differs from expectation | Use weighted routing and measure actual traffic |
| Unrestricted promotion permissions | Unauthorized personnel can expand releases | Enforce RBAC, approval gates, and audit logs |
| Insufficient capacity when increasing weight | Candidate or dependencies overload | Calculate capacity upfront and monitor saturation at each step |

## 10. Hands-on lab: designing and rehearsing a release sequence

Practice in staging or a cloud sandbox. Use mock data; do not generate real transactions or trigger customer-facing side effects.

1. **Select service and change.** Describe the API or worker, stable/candidate versions, dependencies, schemas/events, and release scope.
2. **Set constraints.** Lock in downtime limits, capacity, initial exposure, RTO/RPO, and rollback window.
3. **Capture baseline.** Collect per-version technical, business, and dependency metrics; define minimum sample counts.
4. **Design the sequence.** Select internal cohorts, traffic weights, hold durations, and gates for each step up to 100%.
5. **Configure routing.** Use Argo Rollouts with a traffic router or cloud tooling; verify how actual request ratios differ from replica counts.
6. **Configure analysis.** Define metrics, success/failure conditions, and inconclusive states; test behavior when data is missing.
7. **Run normal release.** Promote step by step as gates pass; record metrics, sample counts, durations, and approvers.
8. **Rehearse hold.** Drop a metric or lower traffic to simulate insufficient samples; verify the rollout holds its weight.
9. **Rehearse abort.** Inject a controlled fault into the candidate; verify the rollout halts, traffic returns to stable, and data is reconciled.
10. **Confirm completion.** Run bake time, verify business metrics, and decide when to close the rollback window.

Result table:

| Item | Recorded result |
|---|---|
| Stable/candidate artifacts | … |
| Routing mechanism | … |
| Weight/cohort steps | … |
| Observation duration per step | … |
| Minimum vs. actual sample counts | … |
| Technical guardrails | … |
| Business guardrails | … |
| Dependency/capacity guardrails | … |
| Pass / Fail / Inconclusive counts | … |
| Actual request ratio by version | … |
| Detection and abort time | … |
| Rollback and recovery time | … |
| Data/side effects needing reconciliation | … |
| Bake time and release closure conditions | … |

**Completion criteria:** learners can design a sequence with objectives, weights/cohorts, durations, and gates for each stage; explain Pass/Fail/Inconclusive handling; prove routing and metrics distinguish stable/candidate; execute hold and abort; and verify completion conditions and rollback window closure.

## 11. Pre-start checklist for progressive delivery

- [ ] Artifacts, configs, secret references, and dependencies verified.
- [ ] Stable/candidate data-compatible throughout the rollback window.
- [ ] Baselines established by version, endpoint, and relevant user group.
- [ ] Stage sequence defines clear objectives, weights/cohorts, and hold durations.
- [ ] Minimum sample counts and low-traffic rules defined.
- [ ] Technical, business, and dependency guardrails configured.
- [ ] Clear distinction between Pass, Fail, and Inconclusive.
- [ ] Routing supports the chosen traffic split and actual percentages are observed.
- [ ] Owners/permissions assigned for promotion, hold, abort, and rollback.
- [ ] Metric failures, insufficient samples, and candidate faults rehearsed.
- [ ] Plan for post-rollback data and side-effect reconciliation in place.
- [ ] Bake time, rollback window, and old-stable removal criteria defined.
- [ ] Stage-by-stage results recorded in the release record.

**Completion principle:** expand scope only when the current stage has sufficient evidence; confirm release completion only after the new version serves core business flows stably; and close the rollback window only once data, metrics, and dependencies are confirmed safe.
