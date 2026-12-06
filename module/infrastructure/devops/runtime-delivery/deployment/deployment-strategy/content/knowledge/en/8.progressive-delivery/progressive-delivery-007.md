# Setting Time Limits and Mechanisms to Prevent Stuck Deployments

> **Lesson scope:** Progressive Delivery within the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module. This lesson guides setting deadlines for each deployment stage, observation windows, metric analysis, manual approvals, traffic shifting, and rollbacks; and building mechanisms to detect and resolve stuck releases on Kubernetes, Argo Rollouts, and cloud/CI/CD pipelines.

## 1. Why does progressive delivery need time limits?

Progressive Delivery brings a new version to users through controlled steps. For instance, Canary may ramp traffic from 5% to 20%, 50%, and 100%; Blue-Green may provision Green, validate it, await approval, and switch routes. Each step may wait for Pod startup, sufficient metric samples, a soak window, route mutations, or human decisions.

Without time limits, a release can stay stuck waiting indefinitely:

- New Pods stay unready due to insufficient resources or failing probes.
- Analysis never finishes because metrics lack samples or Prometheus returns no data.
- Canary stays at 5% while nobody decides to ramp traffic or roll back.
- Blue-Green waits for manual approval after Green becomes ready.
- A pipeline waits on an unresponsive step while holding a release lock.
- Traffic shifted, yet drain/soak steps lack clear completion criteria.
- Rollback starts without a deadline to confirm service recovery.

A stuck release does not merely slow delivery. It ties up resources, prolongs dual-version coexistence, increases costs, and leaves operators unsure whether the system is in a safe state.

Every stage needs **an expected duration, a maximum deadline, progress signals, expiration actions, and an accountable owner**. Deadlines do not make an application healthier; they detect when progress exceeds limits and trigger controlled decisions.

## 2. Distinguishing timeout and deadline types

Do not apply a single global timeout across an entire release. Each timer protects a distinct layer.

| Time limit type | Scope | Purpose | Action upon expiration |
| --- | --- | --- | --- |
| **Startup timeout** | Single container/Pod | Bound initialization duration | Mark probe failed, restart per config, or block readiness |
| **Readiness/liveness timeout** | Health probes | Bound single-probe duration and failure count | Remove Pod from endpoints or restart container |
| **Rollout progress deadline** | Deployment/Rollout | Detect controller stalling | Mark rollout stalled/degraded; optionally abort depending on controller |
| **Analysis deadline** | Metric analysis | Bound measurement count and wait for results | PASS, FAIL, or Inconclusive per policy |
| **Pause/approval deadline** | Wait or approval step | Prevent indefinite manual waits | Auto-resume, keep HOLD with owner, or abort per policy |
| **Traffic propagation deadline** | Gateway, service mesh, load balancer | Verify new routes took effect | Hold traffic in safe state, investigate, or roll back |
| **Soak window** | Post-traffic-shift | Gather enough data before ramping | Promote only when samples and guardrails pass |
| **Pipeline/job timeout** | CI/CD workflow | Prevent infinite jobs or pipelines | Cancel job, release lock, and run cleanup |
| **Rollback deadline** | Recovery | Bound time to restore steady state | Escalate, shift to mitigation/forward fix |
| **Retention/drain window** | Old resources and connections | Define backend retention and in-flight work completion | Scale down or retain per gate |

### 2.1. Timeout differs from expected wait duration

- **Expected duration:** time typically needed under normal conditions.
- **Timeout/deadline:** maximum limit before the system or operator must decide.
- **Soak duration:** intentional observation time; expiration does not mean automatic PASS if samples are insufficient.
- **Retry interval:** delay between retry attempts.
- **Grace period:** time allowed to finish in-flight work before termination.
- **Retention window:** period for retaining the old version or recovery capability.

For example, a Pod usually starts in 30 seconds, the team allows up to 120 seconds; readiness must then pass and stay Ready for 15 seconds. These are three distinct concepts: startup time, readiness check window, and `minReadySeconds`.

### 2.2. Every deadline must have a concrete action

A timeout configuration line is useless without knowing what happens on expiration. Each deadline should specify:

1. Start trigger condition.
2. Normal completion condition.
3. How ongoing progress is verified.
4. Action upon expiration.
5. Whether retries apply and the maximum attempts.
6. Who receives alerts and who holds decision authority.
7. Whether to hold current traffic, disable the new version, or roll back.

Do not configure every timeout expiration to trigger an automatic rollback. For example, missing Prometheus data may leave analysis inconclusive; that might call for HOLD/Inconclusive. Conversely, corrupted transactions or severe SLO breaches may require immediate ABORT.

## 3. Building a time budget for a release

A release needs both an overall budget and per-stage budgets. Setting timeouts only on individual steps without summing the whole allows consecutive retries or unbounded pauses to drag pipelines on too long.

### 3.1. Sample stages and budgets

| Stage | Illustrative expected duration | Illustrative deadline | Required outcome |
| --- | ---: | ---: | --- |
| Pre-flight | 2m | 5m | Valid artifacts, config, capacity, and permissions |
| Scheduling/image pull | 1m | 3m | Pods scheduled, image pull succeeded |
| Startup/readiness | 1m | 3m | Pods Ready, probes stable |
| Analysis | 5m | 8m | Sufficient metric samples, definitive result |
| Canary soak per step | 5m | 10m | Guardrails and sample volume met |
| Manual approval | 5m | 15m | GO/HOLD/ABORT decision recorded |
| Traffic propagation | 1m | 3m | New requests reaching intended backends |
| Drain | 2m | 10m | In-flight requests/connections/jobs finished or handed off |
| Rollback | 3m | 10m | Backends stable and requests verified |

Numbers above are illustrative for a hypothetical service. Services with large images, slow startups, low traffic, or long batches need different budgets.

### 3.2. Calculating total time with buffer

Suppose a Canary has three observation windows of 5 minutes each; each window may take up to 8 minutes to collect enough data. Adding 5 minutes pre-flight, 3 minutes rollout, and 3 minutes traffic propagation yields a total release deadline around 35–40 minutes, plus approved contingency buffer.

Do not add parallel steps as if they always run sequentially; nor should you omit retries, manual approvals, and rollback time. Determine the maximum acceptable worst-case duration.

### 3.3. Reserve dedicated time for rollback

If the entire maintenance window is spent waiting on analysis and soak periods, the team may run out of recovery time if the final step fails. Reserve part of the budget for rollback/mitigation.

Example 60-minute release window:

- 5 minutes pre-flight.
- 5 minutes deployment and readiness.
- 25 minutes for Canary/analysis steps.
- 10 minutes investigation buffer.
- 15 minutes reserved for rollback or mitigation.

This is an illustrative allocation. For services with tight RTOs, measure actual rollback duration in tests rather than guessing.

### 3.4. Do not use timeouts to replace capacity planning

If Pods stay Pending because the cluster lacks CPU, raising the deadline from 5 to 30 minutes only prolongs waiting. Set timeouts suited to likely failure modes, but address capacity, quotas, image pulls, and scheduling separately.

## 4. Designing state-based timeout rules

A progressive delivery workflow should clearly define outcomes when a step expires.

| State | Meaning | Suggested action |
| --- | --- | --- |
| **PASS** | Success criteria met with sufficient samples | Allow next step |
| **FAIL** | Metrics exceeded defined failure thresholds | Abort or roll back by severity |
| **INCONCLUSIVE** | Insufficient data or unreliable provider | Hold traffic, bounded retry, or HOLD |
| **TIMEOUT** | Time limit expired without resolution | Apply step-specific policy |
| **PAUSED** | Waiting on duration or approval | Enforce deadline and owner |
| **STALLED** | No progress within time limit | Alert, investigate, abort if policy requires |
| **ABORTED** | Release halted | Run rollback/mitigation and verify |
| **COMPLETED** | Passed all gates | Hand off and clean up per retention |

### 4.1. FAIL differs from INCONCLUSIVE

- **FAIL:** reliable data shows the new version violated conditions.
- **INCONCLUSIVE:** cannot conclude due to missing data, provider errors, empty query samples, or insufficient window.
- **TIMEOUT:** time limit expired; underlying cause may be FAIL, INCONCLUSIVE, or a stuck process.

For example, Canary receives zero requests for 5 minutes. A 0 error rate from zero requests does not prove safety. The outcome should be Inconclusive or HOLD until adequate traffic or synthetic checks arrive.

### 4.2. Never retry infinitely

Retries require:

- Maximum attempt count.
- Delay between attempts.
- Appropriate backoff.
- Early-exit conditions for severe faults.
- Idempotency for operations with side effects.
- An overall deadline spanning all retries.

For example, allow at most two retries on transient metrics-query errors spaced 30 seconds apart. If data remains unavailable, transition to Inconclusive/HOLD rather than looping forever.

## 5. Time limits in Kubernetes Deployments

Kubernetes Deployment provides fields to govern progress and health, though not every field triggers automatic rollback.

### 5.1. progressDeadlineSeconds

Example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 6
  minReadySeconds: 15
  progressDeadlineSeconds: 300
  revisionHistoryLimit: 8
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            timeoutSeconds: 2
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            timeoutSeconds: 2
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              memory: 768Mi
~~~

- **progressDeadlineSeconds: 300**: if the Deployment makes no progress within the defined period, the controller sets condition `Progressing=False` with reason `ProgressDeadlineExceeded`.
- **minReadySeconds: 15**: Pods must stay Ready for 15 seconds before being considered Available.
- **startupProbe**: accommodates slow-starting apps; e.g., 24 checks every 5 seconds yields roughly a 120-second window before the probe fails as configured.
- **readinessProbe**: checks readiness to serve requests; failure removes the Pod from ready endpoints.
- **livenessProbe**: detects stuck processes and can trigger container restarts.

Set the progress deadline larger than a reasonable startup/readiness window, factoring in scheduling, image pulls, `minReadySeconds`, and expected retries. Setting it too short marks healthy slow-starting rollouts as stalled; setting it too long delays fault detection.

This is a deadline for **periods without controller-observed progress**, not a hard timeout for the entire release. If a rollout continually makes tiny increments of progress, total time can exceed this value. Pipelines still need an overall release deadline to bound total execution.

### 5.2. ProgressDeadlineExceeded does not auto-roll back

Kubernetes Deployment reports missed progress deadlines but **does not automatically revert to an old revision** merely because `ProgressDeadlineExceeded` appears. Operators or external pipelines/controllers must decide to:

- Hold for investigation.
- Fix configuration and continue.
- Roll back using a known-good manifest/revision.
- Trigger mitigation if dependencies or data are affected.

Document this in runbooks and alerts. Never treat seeing the condition as proof that the application has recovered.

### 5.3. Timeout of kubectl rollout status

~~~bash
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

The `--timeout` flag bounds how long the client command waits for a result. On timeout, the command exits with a wait error; **it does not cancel the rollout on the cluster**. The Deployment controller may keep operating. Inspect the true state and run pause/rollback separately if needed.

### 5.4. Pause can wait indefinitely

~~~bash
kubectl -n production rollout pause deployment/checkout
~~~

Pause is an operator-initiated state. The existing Deployment keeps serving, and the controller does not automatically expire pauses after a generic timeout. In workflows with manual gates, enforce pipeline timeouts, automation/watchdogs, or owner/timebox rules to avoid abandoned releases.

Furthermore, while a Deployment is paused, do not rely on progress deadlines to close an approval wait step. Maintain a dedicated pause deadline specifying whether expiration leads to HOLD, RESUME, or rollback.

## 6. Configuring timeouts for health probes and shutdown

Probe timeouts and rollout deadlines are related, but do not replace each other.

### 6.1. Startup probe

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 24
~~~

The maximum probe window is roughly 120 seconds (24 checks at 5-second intervals), though actual elapsed time also depends on scheduling and kubelet execution. If the app needs 3 minutes to start, tune this based on observed data rather than arbitrarily inflating the progress deadline.

### 6.2. Readiness and liveness

~~~yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Readiness should remove unhealthy backends from traffic quickly. Liveness should avoid deep checks against every external dependency; if a DB blips and all Pods restart together, the system can enter a restart storm.

### 6.3. Graceful termination and drain

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
~~~

When a Pod enters Terminating, the app must handle `SIGTERM`, stop accepting new work, and finish in-flight requests within the grace period. If actual draining takes longer than the grace period, requests may be severed. If set too high without bounds, terminating Pods hold resources and drag out rollouts.

Determine:

- Maximum request timeout.
- Long-lived connection drain time.
- Consumer/scheduler shutdown time.
- Application shutdown duration.
- Behavior when the grace period expires.
- Whether client retries are idempotent.

## 7. Progressive Delivery with Argo Rollouts

Argo Rollouts provides Canary/Blue-Green steps, pauses, analysis, and dedicated deadline fields. Distinguish Argo Rollouts CRD fields from standard Kubernetes Deployments; do not copy Argo fields into regular Deployment manifests.

### 7.1. Bounding total Rollout progress

Canary Rollout example:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Rollout
metadata:
  name: checkout
  namespace: production
spec:
  replicas: 6
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 600
  progressDeadlineAbort: true
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        version: canary
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
  strategy:
    canary:
      maxSurge: 1
      maxUnavailable: 0
      steps:
        - setWeight: 5
        - pause:
            duration: 5m
        - analysis:
            templates:
              - templateName: checkout-health
        - setWeight: 20
        - pause:
            duration: 10m
        - setWeight: 50
        - pause:
            duration: 15m
        - setWeight: 100
~~~

- **progressDeadlineSeconds**: bounds how long a Rollout may go without progress.
- **progressDeadlineAbort: true**: in Argo Rollouts, allows automatic abort when the progress deadline is exceeded per controller behavior.
- **setWeight**: sets Canary traffic share when traffic routing is integrated and properly configured.
- **pause.duration**: waits for a set interval and automatically advances to the next step unless halted by another condition.

Duration-based pauses timebox soak windows. Using a durationless pause or an unbounded approval step can leave progression waiting manually forever. Set timeouts in the pipeline or a separate watchdog mechanism.

`progressDeadlineAbort` is an Argo Rollouts field, not a Kubernetes Deployment field. Verify installed CRD/controller versions and schema support before applying manifests.

### 7.2. AnalysisTemplate limiting measurement counts

An AnalysisTemplate can bound both measurement counts and frequency:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AnalysisTemplate
metadata:
  name: checkout-health
  namespace: production
spec:
  metrics:
    - name: success-rate
      interval: 1m
      count: 5
      successCondition: result[0] >= 0.99
      failureCondition: result[0] < 0.95
      failureLimit: 1
      consecutiveErrorLimit: 2
      provider:
        prometheus:
          address: http://prometheus.monitoring.svc:9090
          query: |
            sum(rate(http_requests_total{app="checkout",version="canary",status!~"5.."}[5m]))
            /
            sum(rate(http_requests_total{app="checkout",version="canary"}[5m]))
~~~

In this example, analysis takes up to five measurements at one-minute intervals. Also check minimum request counts in the query; under low traffic, results may not be representative. Thresholds like 99%/95% are illustrative and must be replaced with service-SLO guardrails.

The Rollout step in section 7.1 references the AnalysisTemplate named `checkout-health`. In labs, apply the AnalysisTemplate before or alongside the Rollout so the controller can create the AnalysisRun. If the AnalysisTemplate is missing or the provider is unreachable, analysis cannot be treated as PASS.

- **count** limits the number of measurements.
- **interval** defines spacing between measurements.
- **successCondition** defines success criteria.
- **failureCondition** defines failure criteria.
- **failureLimit** limits acceptable failed measurements.
- **consecutiveErrorLimit** limits consecutive provider errors.

Analysis must not run forever. If queries return no samples, providers disconnect, or results are undefined, enforce clear policies for Inconclusive, bounded retries, and escalation. Never treat an empty query result as success.

### 7.3. Manual pause with timeout

If human approval is needed after Canary reaches 20%, use a durationless pause paired with a deadline outside the controller:

~~~yaml
steps:
  - setWeight: 20
  - pause: {}
~~~

- The pipeline opens an approval task and records the start timestamp.
- The approval task has a time limit, such as 15 minutes.
- Upon expiration, the pipeline alerts and moves the release to HOLD/ABORT per policy.
- Approvers choose promote or abort; never leave tasks pending indefinitely.
- If the pipeline is canceled, a watchdog must verify whether the Rollout remains paused and notify the owner.

Do not let two systems auto-resume/abort independently without a single source of truth. Orchestration needs clear ownership and idempotent operations.

For standard Kubernetes Deployments, pause/resume commands are:

~~~bash
kubectl -n production rollout pause deployment/checkout
kubectl -n production get deployment checkout
kubectl -n production rollout resume deployment/checkout
kubectl -n production rollout status deployment/checkout --timeout=300s
~~~

These commands do not replace traffic control or approval deadlines. With Argo Rollouts, use the Rollout's promote/abort mechanisms and the release-managing pipeline; do not assume Deployment commands behave identically on custom resources.

### 7.4. Blue-Green with preview windows

With Argo Rollouts Blue-Green, you can keep a preview open for validation prior to promotion:

~~~yaml
strategy:
  blueGreen:
    activeService: checkout-active
    previewService: checkout-preview
    autoPromotionEnabled: false
    scaleDownDelaySeconds: 60
    previewReplicaCount: 2
~~~

- `activeService` points to the serving version.
- `previewService` points to the new ReplicaSet for pre-promotion testing.
- `autoPromotionEnabled: false` requires manual promotion.
- `scaleDownDelaySeconds` delays scaling down the old ReplicaSet after switching the active service, giving routing components time to converge.

This config requires manual promotion. If auto-promotion after a delay is desired, configure auto-promotion according to your Argo Rollouts version (including `autoPromotionSeconds` if supported) and set pipeline deadlines to avoid conflicting timers. `scaleDownDelaySeconds` only briefly delays scaling down the old ReplicaSet after switching `activeService`—it is not a long-term rollback retention window. Retaining Blue for hours or across business cycles requires a separate retention policy rather than a short delay field.

## 8. Setting timeouts for each Canary step

A Canary progression needs maximum durations per traffic tier and data sufficiency rules.

Example plan:

| Step | New traffic | Expected soak | Step deadline | Guardrails |
| --- | ---: | ---: | ---: | --- |
| Baseline | 0% | 5m | 8m | Baseline metrics have enough samples |
| Canary 1 | 5% | 5m | 10m | Errors, latency, and business |
| Canary 2 | 20% | 10m | 15m | Enough requests per endpoint |
| Canary 3 | 50% | 10m | 15m | Capacity and dependencies stable |
| Promote | 100% | 15m | 20m | SLOs and business metrics |
| Retention | 100% | Per policy | Separate deadline | Rollback remains viable |

Ratios and durations are examples only. Low-traffic services may need longer soaks; high-volume services may gather samples sooner yet still need to cover peaks and business flows.

### 8.1. Verify sample sufficiency before promoting

Do not merely wait 5 minutes. Promotion criteria should require:

- Minimum observation time elapsed.
- Minimum request count per version met.
- Zero critical errors.
- Error rate and latency within guardrails.
- Business metrics show no degradation.
- Metrics provider returns fresh data rather than stale samples.
- No open alerts or incidents tied to the release.

If the deadline expires before samples suffice, the outcome is Inconclusive/HOLD; never auto-promote just because the timer finished.

### 8.2. Cap the number of traffic ramps

Each step may promote only once after passing. Avoid logic that repeatedly increases traffic on pipeline retries. Persist current weight, release revision, and step index so automation can resume safely after worker/pipeline restarts.

### 8.3. Do not treat traffic weight as an exact proxy for users

5% of traffic does not guarantee 5% of users or 5% of CPU. Sticky sessions, connection reuse, request sizes, tenant skew, and routing algorithms can skew load. Timeouts and guardrails must track actual request ratios, user/cohort counts, and saturation.

## 9. Mechanisms to prevent stuck deployments

Timeouts are one layer. Add detection and recovery mechanisms when controllers, pipelines, or approval tasks stop progressing.

### 9.1. Watchdogs and heartbeats

A watchdog monitors conditions such as:

- Release running longer than overall deadline.
- No changes to step index or replica progress within expected intervals.
- AnalysisRun stuck in Running too long.
- Approval pending past deadline.
- Rollout paused without an active owner or ticket.
- Traffic switch started but failing to converge.
- Rollback executing without achieving readiness before deadline.

Heartbeats should carry release ID, controller status, current step, last update timestamp, traffic weight, and accountable owner. Watchdogs should not merely check process liveness—they must verify whether progress is actually advancing.

### 9.2. Time-bounded locks and leases

Pipelines often use concurrency locks to prevent two releases from mutating one service simultaneously. If a runner dies without releasing the lock, subsequent releases can stay blocked.

Lock designs should include:

- Owner/release ID.
- Creation timestamp and lease expiration.
- Heartbeat renewals while active.
- Stale-lock reclamation after verifying no mutation remains in flight.
- Idempotency and fencing tokens if concurrent runners could overlap.

Never delete a lock merely because it looks old. First verify the original controller or pipeline has stopped and no mutating task is still executing.

### 9.3. Bounded retries with backoff

- Retry transient network or provider failures.
- Never infinitely retry data, permission, or schema errors.
- Use exponential backoff and jitter to avoid thundering herds.
- Enforce max attempts and overall deadlines.
- Ensure repeated operations do not create duplicate side effects.
- After the final retry, enter an explicit state and notify the owner.

### 9.4. Cleanup and state release

When a pipeline is canceled or times out:

- Check whether the Rollout/Deployment is paused.
- Check current traffic weights.
- Verify which version is serving requests.
- Keep backends stable and preserve rollback resources.
- Release locks only after confirming the controller is in a safe state.
- Save logs, analysis results, release ID, and timeout cause.
- Alert the owner and create follow-up actions.

Cleanup must be idempotent and never delete old environments while traffic state is ambiguous.

## 10. Detecting stuck states with metrics and alerts

Useful signals include:

| Signal | Illustrative alert condition | Action |
| --- | --- | --- |
| Deployment progress | No progress before deadline | Alert and inspect Pods/ReplicaSets |
| Rollout paused | Pause exceeds approval deadline | Escalate to owner, hold current traffic |
| AnalysisRun | Running exceeds analysis budget | Inspect provider/query, mark Inconclusive |
| Canary weight | No step change within max duration | Inspect controller, traffic routing, and approvals |
| Pod readiness | New Pods not Ready within startup budget | Diagnose probes, scheduling, images |
| Traffic propagation | Routes not converged before deadline | Hold old backend, inspect dataplane |
| Rollback | Not recovered within RTO | Escalate, mitigate, or roll forward |
| Pipeline | Job runtime exceeds max limit | Cancel job cleanly, check locks and release state |

Alerts must carry actionable context: service, environment, release ID, revision, step, traffic weight, elapsed time, deadline, stable/canary state, and dashboard/log links.

Never create timeout alerts without runbooks. Every critical alert needs an owner, severity, and initial troubleshooting steps.

## 11. Workflow for resolving a stuck release

### Step 1 — Determine true state

- Fetch Deployment/Rollout status and controller conditions.
- Identify current step, traffic weight, and request-serving versions.
- Check Pods/ReplicaSets, AnalysisRuns, pipeline jobs, and approval tasks.
- Note the timestamp of last observed progress.

### Step 2 — Secure a safe state

- Stop ramping traffic.
- Do not delete stable or preview backends.
- If Canary sits at a small weight, hold or revert to stable based on severity.
- If routes are unclear, maintain current safe state or switch to a verified backend.
- Pause rollout when necessary to stop the controller from advancing further.

### Step 3 — Classify the root cause

| Cause | Examples | Remediation |
| --- | --- | --- |
| Capacity | Pods Pending, insufficient quota | Adjust capacity or rollout budget |
| Startup/health | Probe timeouts, CrashLoop | Inspect app and probes |
| Analysis | Query error, insufficient samples | Inspect provider, query, and samples |
| Manual gate | Nobody approves | Escalate to owner, expire per policy |
| Routing | Weight updated yet traffic unshifted | Inspect Gateway/service mesh/LB |
| Controller | Step/condition not updating | Inspect controller logs and version |
| Pipeline | Runner died, stale lock | Verify job, safely reclaim lock |
| Data/dependency | DB locks, queue lag, schema mismatch | Mitigate dependency or roll forward |

### Step 4 — Decide

- **RESUME:** root cause fixed and continuation criteria pass.
- **HOLD:** more evidence needed while system remains in a safe state.
- **ABORT:** severe fault or unable to recover within deadline.
- **FORWARD FIX:** rollback unsafe due to data or migrations.
- **ESCALATE:** deadline expired without enough information for automated action.

### Step 5 — Verify and close incident

- Verify actual traffic and endpoints.
- Verify error rate, latency, and business metrics.
- Confirm rollback/mitigation completion.
- Save release state, logs, analysis results, and timeline.
- Release locks, close approval tasks, and notify owners.
- Close the incident only once the service is stable and data is verified.

## 12. Kubernetes and Argo Rollouts hands-on lab

### Objectives

- Configure progress deadlines and probe budgets.
- Build a Canary with time-bounded pause and analysis steps.
- Simulate an AnalysisRun with insufficient data.
- Simulate unready Pods and a stalled rollout.
- Handle expired manual pauses.
- Verify rollback and cleanup.

### Lab prerequisites

- Test Kubernetes cluster and `kubectl`.
- Argo Rollouts controller/CRD compatible with manifests.
- Test Prometheus or metric provider.
- Demo app emitting version-labeled metrics.
- Namespace `demo-progressive`.
- Never run fault-injection or auto-abort tests in production.

### Exercise A — Pod startup exceeds budget

1. Create a Deployment/Rollout with a startup probe allowing 120 seconds.
2. Use a slow-starting lab image or failing startup endpoint.
3. Set progress deadline shorter than expected startup time to observe the stalled condition in the lab.
4. Inspect Pod events, logs, probe status, and controller conditions.
5. Tune budgets to match actual timings instead of blindly extending deadlines to mask faults.
6. Restore the healthy image and confirm readiness.

### Exercise B — Time-bounded Canary analysis

1. Create an AnalysisTemplate with `count: 5`, `interval: 1m`, and version-scoped guardrails.
2. Deploy Canary with a 5% step and 5-minute pause.
3. Send enough test requests for query samples.
4. Simulate an empty-data query and verify the result is not treated as PASS.
5. Fix the metric provider/query and rerun within bounded retries.
6. Promote to 20% only once analysis passes with sufficient samples.

### Exercise C — Manual approval timeout

1. Add a durationless pause after Canary 20%.
2. Have the pipeline open an approval task with a 10-minute deadline.
3. Do not approve in the lab; observe watchdog alerts.
4. Confirm policy transitions the release to HOLD or ABORT as designed.
5. Verify traffic stays safe and locks are not held indefinitely.
6. Complete cleanup and record escalation recipients.

### Exercise D — Rollback timeout

1. Simulate a new version failing readiness.
2. Trigger abort/rollback per policy.
3. Measure time from abort until stable endpoints resume serving.
4. Simulate rollback exceeding RTO; verify escalation alerts and mitigations.
5. Inspect data, routes, locks, and controller state before closing the incident.

### Lab log

| Milestone | Step | Elapsed | Deadline | Traffic | Status | Action |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Start | Pre-flight | 2m | 5m | 0% | PASS | Begin |
| Deploy | Pod startup | 1m | 3m | 0% | PASS | Await Ready |
| Canary | 5% | 5m | 10m | 5% | PASS/HOLD | Enough samples? |
| Analysis | Metric check | 5m | 8m | 5% | PASS/INCONCLUSIVE | Promote or hold |
| Approval | Manual gate | 10m | 10m | 20% | TIMEOUT | Escalate/Abort |
| Recovery | Rollback | 6m | 10m | 0% | PASS | Verify stable |

Milestones are illustrative data. During labs, record actual timestamps, timezones, release IDs, and individual measurement results.

## 13. Short runbook: preventing stuck releases

**Before starting**

- Define timeouts for startup, readiness, rollout, analysis, pause, traffic shift, soak, pipeline, and rollback.
- Set an overall release deadline and reserve rollback time.
- Verify metric providers, queries, sample sizes, and dashboards.
- Assign owners for each gate and escalation paths on timeout.
- Verify automation can pause/abort/resume idempotently.

**During release**

- Track step index, traffic weight, ReplicaSets, and elapsed time.
- Do not promote without sufficient samples.
- Alert when pauses or analysis exceed deadlines.
- Retain stable backends and old artifacts during the retention window.
- Log all decisions and traffic mutations.

**Upon timeout**

- Inspect real controller state; do not assume a client timeout canceled the rollout.
- Keep traffic in a safe state.
- Classify FAIL, INCONCLUSIVE, or STALLED.
- Use bounded retries for transient errors; never retry infinitely.
- Resume, abort, or roll forward per policy and authorized owners.
- Verify recovery, data, and locks before concluding.

**Post-release**

- Confirm completion and soak pass.
- Clean up temporary AnalysisRuns/jobs/logs per retention.
- Release locks and approval tasks.
- Record actual durations to calibrate future budgets.
- Retain rollback artifacts and old resources per policy.

## 14. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting timeouts only on the pipeline | Rollout keeps running after client job times out | Inspect controller state and enforce cleanup |
| Treating `ProgressDeadlineExceeded` as auto-rollback | Kubernetes Deployment does not auto-revert revisions | Build separate runbooks/automation |
| Pauses with no deadline | Releases wait indefinitely for approval | Timebox approvals and add watchdogs |
| Promoting on timer expiration despite low samples | Misjudges Canary health | Combine duration and sample thresholds |
| Infinite metric-query retries | Analysis never ends | Set max attempts, backoff, and total deadline |
| Treating missing metrics as zero errors | Failing Canary goes unobserved | Classify Inconclusive/HOLD or fail-closed per policy |
| Setting progress deadlines too short | Healthy slow-starting rollouts marked stalled | Account for startup, scheduling, and `minReadySeconds` |
| Setting deadlines too long | Outages drag on, resources tied up | Base on SLO, RTO, and observed timings |
| Using `scaleDownDelaySeconds` as retention | Blue removed before business cycles finish | Manage a separate retention window |
| Timing out without releasing locks | Subsequent releases blocked | Use leases, heartbeats, and stale-lock recovery |
| Auto-aborting every timeout | Unnecessary rollbacks when only telemetry lags | Tailor policy by timeout type and severity |
| Reserving zero time for rollback | Maintenance window ends before service recovers | Reserve recovery budget before GO |

## 15. Knowledge self-check

1. Distinguish `progressDeadlineSeconds` from `kubectl rollout status --timeout`.
2. When a Kubernetes Deployment reports `ProgressDeadlineExceeded`, does it auto-roll back?
3. Why can a durationless pause leave a Canary waiting forever?
4. If an AnalysisRun lacks metrics because Prometheus disconnected, should the result count as PASS?
5. A Pod needs 100s for startup and `minReadySeconds` is 15s. Why might a 60s progress deadline be too short?
6. Why is an overall release deadline needed beyond individual step deadlines?
7. When should a timeout lead to HOLD instead of ABORT?
8. Why does a pipeline job timeout not guarantee the controller halted the rollout?
9. What signals should a watchdog monitor beyond process liveness?
10. Why does `scaleDownDelaySeconds` not replace a rollback retention window?

**Reference answers:** (1) one is a controller-side progress deadline, the other is a client wait limit; (2) no; (3) no duration or automation exists to advance it; (4) no, that is Inconclusive/HOLD per policy; (5) startup, scheduling, image pulls, and Ready hold time must fit; (6) retries and pauses can accumulate past total bounds; (7) when data is missing or errors are transient while state stays safe; (8) the client job can exit while the controller keeps running; (9) step index, last progress, traffic weight, analysis, approvals, controller conditions, and elapsed time; (10) `scaleDownDelaySeconds` only briefly delays scale-down after route cutover, whereas retention must cover soak periods and business cycles.

---

**Operational principle:** every progressive delivery step must have a deadline, success criteria, and expiration actions. Pair timeouts with sufficient metric samples, clear owners, watchdogs, bounded retries, and rollback budgets so releases neither stall indefinitely nor advance blindly in unsafe states.
