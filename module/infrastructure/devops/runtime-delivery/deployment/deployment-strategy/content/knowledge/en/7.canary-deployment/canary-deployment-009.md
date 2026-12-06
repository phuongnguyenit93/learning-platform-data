# Halting Expansion, Isolating the New Version, and Draining Traffic on Breach

> **Chapter: Canary Deployment.** In the `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` module, learners compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practice shifting traffic, checking health, observing releases, ensuring data compatibility, and rolling back on Kubernetes or cloud. This lesson focuses on responding when a Canary version shows failure signs: **halting traffic ramp-up, isolating the new version, shifting traffic back to the stable version, and verifying service recovery**.

## 1. Why define Canary stop rules in advance?

Canary delivers a new version to a slice of traffic before expanding to all users. The goal is limiting the blast radius while gathering evidence from production. Yet that benefit only materializes when the release team recognizes bad signals and acts early enough.

A rollout typically progresses in steps:

```text
Stable 100% / Canary 0%
       |
       v
Canary 5%  -> check guardrails
       |
       v
Canary 10% -> check guardrails
       |
       v
Canary 25% -> check guardrails
       |
       v
Canary 50% -> check guardrails
       |
       v
Canary 100% -> complete release
```

At every step, the system must make an explicit decision:

- **Continue:** data is trustworthy, metrics are within thresholds, ratio can increase.
- **Pause:** halt ratio increases to wait for enough samples, verify metrics, or investigate unclear signals.
- **Abort:** the new version breaches critical thresholds or shows evidence of harm; drain traffic from Canary and restore Stable.

If traffic merely auto-increments on a timer, the system can expand a broken build before humans notice. Release gates must check metrics and data state prior to each ramp-up step.

## 2. Distinguishing Pause, Abort, and Rollback

These three actions serve distinct purposes:

| Action | Behavior | When to use |
| --- | --- | --- |
| **Pause** | Holds current ratio without adding traffic; Canary may still receive a portion of requests | Metrics lack samples, minor anomalies appear, or on-call verification is needed |
| **Abort** | Halts rollout and returns traffic to Stable via the routing layer | Guardrails fail, critical bugs appear, or safe verification cannot continue |
| **Rollback** | Restores previous version/configuration and related components if needed | New version was deployed or altered system state; release bundle must be restored |

Pause does not mean Canary is isolated. At 25%, pausing typically leaves 25% of traffic hitting the new version. When data corruption, information leaks, duplicate transactions, or security bugs appear, abort/isolate immediately per incident procedures; never wait another observation window just for more samples.

Aborting traffic also does not necessarily terminate all Canary Pods. Keeping Pods running without traffic can be useful for collecting logs, heap dumps, or debugging. However, side effects such as consumers, schedulers, and background jobs must be isolated; dropping HTTP weight to 0 alone is insufficient if Canary continues pulling work on its own.

## 3. Defining guardrails and stop thresholds

Guardrails protect the service and its users. Before releasing, the team must define:

1. **Which metrics matter:** HTTP errors, business failures, latency, saturation, data, queues, or security.
2. **Comparison baseline:** Stable's baseline, absolute SLOs, or both.
3. **Measurement window:** 1 minute, 5 minutes, 15 minutes, or tailored to traffic patterns.
4. **Minimum sample size:** enough requests/transactions for meaningful conclusions.
5. **Warning and abort thresholds:** when to pause vs. when to pull traffic immediately.
6. **Automated or manual action:** who holds abort authority and which system executes it.

### 3.1. Metric groups to monitor

| Group | Suggested indicators | Signals to watch |
| --- | --- | --- |
| Reliability | HTTP 5xx, timeouts, connection resets, retry rate | Canary fails more than Stable or breaches SLO |
| Business | Payment success, order creation, login, transaction completion | HTTP 200 yet business actions fail |
| Performance | p50/p95/p99 latency, queue wait, processing time | Tail latency rises even before error rates climb |
| Resources | CPU, memory, throttling, GC pauses, connection pools | Canary causes saturation or impacts Stable too |
| Dependencies | Database errors/locks, cache misses, downstream latency, rate limits | New version overloads shared dependencies |
| Data | Schema errors, record invariants, duplicates, event lag | Corrupt writes or incompatible events emitted |
| Background | Queue lag, retries, dead-letters, scheduler overlap | Side effects continue even after HTTP traffic drains |
| Security | Anomalous access permissions, secret exposure, policy violations | Risk of data leaks or privilege escalation |

Never evaluate Canary using a single service-wide aggregate metric. For example, if 5% Canary fails 100% of the time while 95% Stable remains healthy, overall error rate ticks up only slightly. Metrics must be segmented by version, cohort, region, and transaction type.

### 3.2. Combining absolute thresholds and baseline comparisons

Absolute thresholds guard SLOs; baselines catch regressions relative to the serving version.

Illustrative API example:

| Metric | Warning/pause condition | Illustrative abort condition |
| --- | --- | --- |
| HTTP 5xx | Canary exceeds Stable by ≥ 0.3 percentage points for 5 min | Canary > 2% and ≥ 1 percentage point above Stable for 2 consecutive windows |
| p95 latency | Canary > 1.25× Stable for 5 min | Canary breaches absolute SLO or stays > 1.5× Stable |
| Payment success rate | Drops vs. Stable cohort after normalizing by payment method | Drops past approved business limit or records mis-booked transactions |
| CPU throttling | Climbs steadily as traffic increases | Canary Pods fail load and degrade dependencies/Stable |
| Data integrity | Any discrepancy needing verification | Data loss, duplicate charges, or severe invariant breaches detected |

Values in this table only illustrate policy construction, not universal standards. Calibrate against baselines, SLOs, traffic volume, business sensitivity, and tolerable loss.

### 3.3. Ensuring sufficient samples before concluding

A Canary serving 10 error-free requests does not prove safety. With low baseline error rates, larger samples are needed to detect small deltas. Under low traffic:

- Extend the observation window if risk allows.
- Use synthetic tests to exercise critical flows.
- Stratify by endpoint, region, client, and transaction type.
- Combine production metrics with contract/integration tests.
- Keep rollout paused if evidence remains insufficient.

Never step up traffic merely because a pause timer expired. Continuation requires both minimum sample counts and passing guardrails. If queries fail, metrics lack data, or telemetry drops, the outcome is **inconclusive**—never treat it as pass.

### 3.4. Fair cohort comparison

Stable and Canary must be compared over equivalent request groups:

- Use the same time window, region, and device mix.
- Keep user assignments stable so users do not bounce between versions.
- Separate endpoints or business flows with distinct profiles.
- Exclude client input errors outside either version's responsibility per agreed rules.
- Measure actual traffic shares instead of trusting configured weights blindly.

If Canary handles only simple requests while Stable processes complex checkouts, comparing raw error rates misleads. Routing must keep cohorts representative of real load.

## 4. Setting stop conditions before every ramp step

A release policy should specify conditions to advance from each step to the next:

| Stage | Continue condition | Pause condition | Abort condition |
| --- | --- | --- | --- |
| 0% → 5% | Health checks, smoke tests, baseline metrics pass | Missing telemetry or insufficient traffic | Startup failure, severe schema error |
| 5% → 10% | Enough samples, guardrails pass, zero business bugs | Minor delta needing verification | Errors breach threshold or data corrupted |
| 10% → 25% | Error rate/latency stable across windows | Rising saturation or uncertain metrics | Dependencies overloaded or SLO threatened |
| 25% → 50% | Per-endpoint/region metrics pass, capacity ready | One cohort shows degradation | Widespread errors, duplicate transactions, or data loss |
| 50% → 100% | All guardrails and business criteria pass | Extra observation needed | Critical incident, security bug, or data incompatibility |

Critical abort conditions apply at any ratio without waiting for windows to end—for instance, balance miscalculations, data leaks, privilege escalation, or duplicate payment charges.

### 4.1. Observation windows and hysteresis

Aborting on a single noisy outlier can cause false-positive rollbacks. Waiting too long lets real bugs harm more users.

A practical policy often combines:

- Soft thresholds: require two or three consecutive failing windows before aborting.
- Hard thresholds: abort immediately on severe errors.
- Minimum samples: avoid deciding on tiny request counts.
- Cooldown: wait for routing to settle after changing weights before measuring the next window.
- Hysteresis: recovery thresholds can be stricter or offset from alert thresholds to prevent flapping.

Example: after shifting Canary from 5% to 10%, wait 2 minutes for routing to settle, then evaluate two 5-minute windows. If both breach the error threshold, abort. However, if even one transaction corrupts critical data, abort immediately without waiting for the second window.

## 5. Pause workflow when anomalies surface

Pausing fits when evidence is not yet conclusive enough to abort, yet expansion must stop.

1. Freeze all automated traffic increases.
2. Hold current ratio or reduce to a safer level per policy.
3. Verify metrics carry proper version/cohort tags and queries are not missing data.
4. Compare Stable and Canary across identical endpoints, regions, clients, and windows.
5. Inspect logs, traces, deployment events, resource saturation, and dependencies.
6. Check for data bugs, queue issues, side effects, and migrations.
7. Record the decision to resume, stay paused, or abort along with evidence.

If Canary still takes 10% of traffic while paused, on-call engineers must recognize that 10% of users remain exposed. If investigation risks ongoing harm, reduce weight or abort per thresholds rather than leaving traffic exposed simply because rollout is paused.

## 6. Isolating Canary and draining traffic

When guardrails breach, isolation must cover both synchronous traffic and background work.

### 6.1. Draining HTTP/API traffic

Execute in an order suited to your platform:

1. Halt weight increases and lock further promotion steps.
2. Set Canary weight to 0 or route all new requests back to Stable.
3. Verify route configuration is applied by the controller and endpoint/target health reflects the change.
4. Drain existing Canary connections; handle HTTP keep-alive, HTTP/2/gRPC, and WebSockets per policy.
5. Watch whether new requests still leak to Canary via cached routes or session affinity.
6. Scale down or delete Canary only after capturing debugging evidence and draining active connections/tasks.

For severe failures requiring immediate termination, force-close connections or scale down per incident procedures, accepting that in-flight requests may fail and require retries/idempotency.

### 6.2. Isolating workers, schedulers, and queue consumers

Weight 0 controls only traffic passing through the router. Canary may still:

- Poll queues and process messages.
- Execute cron jobs/schedulers.
- Send emails, fire webhooks, or call payment providers.
- Run migrations or background backfills.
- Emit events to downstream systems.

Separate traffic-serving permissions from side-effect permissions. On abort:

1. Disable consumers or pause Canary subscriptions.
2. Stop schedulers/crons or transfer leases back to Stable.
3. Wait for running tasks to finish or checkpoint.
4. ACK messages only after durable persistence.
5. Inspect queue lag, redeliveries, dead-letters, and duplicates.
6. Reconcile outbound side effects before re-enabling Stable workers.

Use fencing tokens or time-bounded leases for exclusive jobs rather than in-memory Pod flags. If both Stable and Canary hold authority for the same job, duplicates can happen even after HTTP traffic reaches zero.

### 6.3. Retaining Canary for investigation without serving

After draining traffic, keep Canary ReplicaSets/Pods briefly to:

- Collect logs, traces, metrics, core dumps, or heap dumps per security policy.
- Compare configs and artifact digests.
- Inspect threads, connection pools, memory leaks, or anomalous queries.
- Reproduce bugs in an isolated setting.

While retaining Pods, ensure they receive no requests, hold no unintended write permissions, and run no background workers. Limit retention time and access per incident policies.

## 7. Abort workflow and recovery verification

### Step 1 — Trigger abort

Record:

- Release ID, Stable and Canary versions.
- Traffic share at detection time.
- Breached guardrail, measurement window, and sample size.
- Person/system triggering abort and timestamp.
- Scope of affected users, endpoints, regions, and transactions.

### Step 2 — Shift routing to Stable

Set Canary weight to 0 and confirm the routing controller updates. With multiple gateways or regions, verify every serving point. Inspect both new requests and persistent connections.

### Step 3 — Isolate side effects

Disable Canary queue consumers, schedulers, crons, migration runners, or write permissions as appropriate. Ensure this does not accidentally halt the active Stable workers.

### Step 4 — Drain and preserve evidence

Let valid in-flight requests finish within deadlines, log any force-closed requests, and preserve logs/traces. Do not delete Canary before capturing needed evidence unless emergency shutdown is required to halt ongoing damage.

### Step 5 — Verify Stable

- Stable has enough Ready replicas and capacity for 100% traffic.
- Error rate and latency return to baseline/SLO.
- Critical business transactions succeed.
- Database holds no invariant-breaking records or incompatible migrations.
- Queues, caches, sessions, and external side effects show no lingering anomalies.

### Step 6 — Close incident

Document time to detect, time to drain traffic, recovery time, affected requests/transactions, data remediation needed, root cause, and preventive actions. Reopen rollout only with an approved, fixed release candidate.

## 8. Canary policy example

Suppose `orders-api` runs Stable v2.4 and Canary v2.5. The ops team chooses steps 5%, 10%, 25%, 50%, 100%. The thresholds below illustrate policy structure only:

```yaml
canaryPolicy:
  service: orders-api
  stableVersion: "2.4"
  canaryVersion: "2.5"
  trafficSteps:
    - 5
    - 10
    - 25
    - 50
    - 100
  observation:
    settleSeconds: 120
    windowSeconds: 300
    consecutiveWindows: 2
    minimumRequests: 1000
  guardrails:
    http5xx:
      absoluteMaximum: 0.02
      maxIncreaseOverStable: 0.01
      action: abort
    p95Latency:
      maxMultiplierOverStable: 1.5
      absoluteMaximumMs: 500
      action: pause-or-abort
    businessSuccess:
      minimumRate: 0.995
      action: abort
    dataIntegrity:
      anyInvariantViolation: abort-immediately
  onAbort:
    canaryTrafficWeight: 0
    disableCanaryConsumers: true
    disableCanarySchedulers: true
    drainConnections: true
    preserveCanaryForInvestigation: true
```

This is a custom illustrative policy schema, not a Kubernetes API or Argo Rollouts native format. Map each field to your progressive delivery, monitoring, and routing systems. `minimumRequests` applies per relevant cohort/metric; do not sum disparate endpoints into one pool.

### 8.1. Decision flow example

```mermaid
flowchart TD
    A[Canary receiving traffic] --> B[Collect version and cohort metrics]
    B --> C{Critical error?}
    C -->|Yes| F[Abort immediately]
    C -->|No| D{Sufficient samples and valid telemetry?}
    D -->|No| E[Pause, wait, or supplement tests]
    E --> B
    D -->|Yes| G{Guardrails met?}
    G -->|No| H[Pause or Abort per threshold]
    H -->|Pause| B
    H -->|Abort| F
    G -->|Yes| I{Reached 100%?}
    I -->|No| J[Step up weight]
    J --> B
    I -->|Yes| K[Complete release and keep observing]
    F --> L[Canary weight = 0]
    L --> M[Isolate workers and side effects]
    M --> N[Drain, verify Stable and data]
    N --> O[Close incident / fix release]
```

## 9. Implementing on Kubernetes and Argo Rollouts

Plain Kubernetes Deployments support `RollingUpdate` but do not natively provide request-percentage weighted routing for Canary. Accurate ratio control typically requires an Ingress controller, service mesh, gateway, or progressive delivery controller such as Argo Rollouts.

### 9.1. Rollout snippet with Canary steps

The example below illustrates traffic ramp steps and pauses for analysis. Corresponding stable/canary Services and traffic routing configs are required; ingress names, plugins, and `AnalysisTemplate` must match your real environment.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 10
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/team/orders-api:2.5.0
          ports:
            - name: http
              containerPort: 8080
  strategy:
    canary:
      stableService: orders-api-stable
      canaryService: orders-api-canary
      trafficRouting:
        nginx:
          stableIngress: orders-api
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 10
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 25
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 50
        - pause:
            duration: 10m
        - analysis:
            templates:
              - templateName: orders-api-guardrails
        - setWeight: 100
```

This example depends on Argo Rollouts and NGINX traffic routing; it is not a standard Deployment manifest. `AnalysisTemplate` must be defined separately with Prometheus or provider queries, success/failure conditions, measurement counts, and missing-metric handling. Test routing plugins and abort behavior in staging before production.

### 9.2. Observing and aborting

With the Argo Rollouts kubectl plugin, you can monitor and abort:

```bash
kubectl argo rollouts get rollout orders-api -n production --watch
kubectl argo rollouts abort orders-api -n production
kubectl get pods -n production -l app=orders-api -o wide
kubectl get services orders-api-stable orders-api-canary -n production
```

The abort command requires the Argo Rollouts plugin installed and appropriate RBAC permissions. Afterward, verify Rollout status, Service selectors/traffic weights, EndpointSlices, and client-side metrics. Never assume a single CLI command drained traffic across every layer if gateways, CDNs, or persistent connections remain.

With self-managed routing, the equivalent steps are updating routes so Stable gets 100% and Canary gets 0%, waiting for propagation, draining connections, and disabling Canary workers. Save the prior config revision before editing for auditability.

### 9.3. Isolating workers in Kubernetes

Separate workers from APIs into dedicated Deployments with explicit permissions/flags. For example, Canary workers activate only when release gates approve:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-worker-canary
  namespace: production
spec:
  replicas: 0
  selector:
    matchLabels:
      app: orders-worker
      track: canary
  template:
    metadata:
      labels:
        app: orders-worker
        track: canary
    spec:
      containers:
        - name: worker
          image: registry.example.com/team/orders-worker:2.5.0
          env:
            - name: CONSUMER_ENABLED
              value: "false"
```

Setting `replicas: 0` illustrates keeping Canary workers inactive. For active workers, drain messages and confirm zero in-flight tasks before scaling to 0. Environment variables only work if the app enforces them; pair them with queue permissions, separate subscriptions, leases/fencing, and idempotency to guard against misconfiguration.

## 10. Common mistakes when halting Canary

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Only pausing rollout during urgent isolation | Canary keeps receiving current traffic share | Abort and verify weight is 0 |
| Only setting traffic weight to 0 | Workers/schedulers still cause side effects | Isolate consumers, crons, and write permissions |
| Relying on aggregate error rate | Canary errors masked by Stable | Segment metrics by version/cohort |
| Aborting on a tiny sample | False positives and unnecessary rollbacks | Minimum samples, windows, and distinct hard limits |
| Ignoring missing telemetry | Promoting without data | Missing data must be inconclusive/pause |
| Dropping traffic without draining | Active requests/streams get reset | Graceful protocol-aware draining |
| Scaling down immediately | Loss of logs and debugging evidence | Keep Canary isolated briefly under control |
| Stable lacks capacity | Stable overloads on 100% traffic post-abort | Verify capacity and autoscaling pre-rollout |
| Skipping data checks | Stable misreads records written by Canary | Contract tests, data invariants, forward-fix plan |
| Non-idempotent retries | Duplicate transaction execution | Idempotency keys and reconciliation |

## 11. Practice: aborting Canary on threshold breach

### Scenario

`orders-api` is transitioning from v2.4 (Stable) to v2.5 (Canary). Traffic reached 25%. In the latest 5-minute window, the team observes:

| Metric | Stable | Canary | Policy threshold |
| --- | ---: | ---: | --- |
| Requests | 20,000 | 5,000 | Canary minimum 1,000 requests |
| HTTP 5xx | 0.2% | 2.4% | Max 2%, max +1 percentage point over Stable |
| p95 latency | 180 ms | 410 ms | Max 1.5× Stable and 500 ms |
| Order creation success | 99.7% | 98.9% | Minimum 99.5% |
| Queue lag | 2 sec | 35 sec | No sustained growth |
| Data integrity | Zero errors | 3 invalid-state records | Zero invariant violations allowed |

### Tasks

1. Decide Continue, Pause, or Abort; state supporting evidence.
2. Write the sequence to shift traffic to Stable and verify routing.
3. Define how to isolate Canary workers and handle in-flight messages.
4. Decide whether to keep Canary Pods for investigation.
5. Verify Stable has enough capacity and compatibility with current data.
6. Set conditions to reopen writes and close the incident.

### Suggested solution

**Abort immediately** because HTTP 5xx and business success breached thresholds while invariant-breaking records appeared. Never wait for a second window once data corruption is detected. Freeze promotion, set Canary traffic to 0, verify gateway/Ingress/EndpointSlices, and drain connections. Disable Canary consumers/schedulers, wait for or checkpoint in-flight messages, and avoid ACKing uncommitted messages. Retain Pods isolated for logs/traces if safe.

Before reopening full writes on Stable, confirm Stable/Blue can read the records mutated by Green. Reconcile the three invalid-state records via an approved data procedure; inspect queue redeliveries/duplicates and external side effects. Stable must handle 100% traffic capacity. Close the incident only when metrics recover, synthetic/test transactions pass, and data invariants are verified.

## 12. Release gate and abort checklist

### Before increasing traffic

- [ ] Metrics separated by Stable/Canary, endpoint, and cohort.
- [ ] Baselines, SLOs, pause/abort thresholds, and minimum samples agreed.
- [ ] Queries/telemetry carry valid data; missing data treated as inconclusive.
- [ ] Waited for routing to settle after prior weight change.
- [ ] Stable has capacity for full traffic on abort.
- [ ] Clear on-call owner and abort authority.
- [ ] Workers, schedulers, and side effects have isolation controls independent of HTTP routing.
- [ ] Data compatibility and rollback plan verified.

### On abort

- [ ] Halted all promotion steps.
- [ ] Set Canary weight to 0 and verified across every gateway/region.
- [ ] Drained active requests/connections.
- [ ] Disabled Canary consumers, schedulers, and exclusive jobs.
- [ ] Preserved logs, traces, metrics, and release metadata.
- [ ] Verified Stable Ready state, capacity, and dependencies.
- [ ] Reconciled data, queues, duplicates, and side effects.
- [ ] Confirmed recovery of error rates, latency, and business SLIs.
- [ ] Logged timestamps, blast radius, root cause, and next actions.

## Key Takeaways

Canary limits risk only when release gates can **halt expansion and drain the new version fast enough**. Distinguish pause (for investigation) from abort (for isolation); set thresholds on version-specific metrics; enforce minimum samples yet abort immediately on severe errors.

When draining traffic, address both open requests/connections and background workers, queues, schedulers, and side effects. Verify Stable has capacity and reads data written by Canary before reopening full operations. An abort is complete only when routing returns to Stable, data and business state are safe, metrics recover, and incident evidence is preserved.
