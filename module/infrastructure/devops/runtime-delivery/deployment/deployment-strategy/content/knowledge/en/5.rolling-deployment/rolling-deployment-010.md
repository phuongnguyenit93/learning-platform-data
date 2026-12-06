# Evaluating Completion Time and Multi-Batch Rollback Complexity

> **Chapter:** Rolling Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** estimating wave-by-wave rollout duration, impact of `maxSurge` and `maxUnavailable`, inter-batch observation, and the complexity of partial or full multi-batch rollbacks on Kubernetes or cloud platforms.

## 1. Learning Objectives

After this lesson, learners can:

1. Describe how Rolling Update replaces Pods in batches and why wave count affects completion time.
2. Estimate rollout duration from replica count, batch size, scheduling, image pull, startup, readiness, warm-up, and drain durations.
3. Explain the impact of `maxSurge`, `maxUnavailable`, `minReadySeconds`, and `progressDeadlineSeconds` on progression and capacity.
4. Distinguish automated Kubernetes Deployment rollouts from progressive delivery workflows with per-batch gates.
5. Analyze system state when failures are detected in the first batch, mid-rollout, or after all Pods have updated.
6. Build a multi-batch rollback plan that maintains data compatibility and verifies the service post-rollback.

## 2. How Does Batch-by-Batch Rolling Update Work?

**Rolling Update** replaces old instances with new instances incrementally. In a Kubernetes Deployment, the controller creates a new ReplicaSet, scales up new Pods, waits for them to pass readiness conditions, and gradually scales down the old ReplicaSet. This repeats until the new replicas reach the desired count and the old group scales to zero.

Consider a service with 12 `v1` Pods. Configured to allow up to 3 extra Pods and forbid Available Pods from dropping below target, the controller can spin up `v2` in small waves. Once a batch of new Pods is ready, old Pods are scaled down to free capacity for the next wave.

```text
Initial:       v1 v1 v1 v1 v1 v1 v1 v1 v1 v1 v1 v1

Wave 1:        v1 v1 v1 v1 v1 v1 v1 v1 v1 | v2 v2 v2
               verify 3 new Pods

Wave 2:        v1 v1 v1 v1 v1 v1 | v2 v2 v2 v2 v2 v2
               verify 3 more new Pods

Wave 3:        v1 v1 v1 | v2 v2 v2 v2 v2 v2 v2 v2 v2

Wave 4:        v2 v2 v2 v2 v2 v2 v2 v2 v2 v2 v2 v2
               rollout complete
```

This diagram illustrates batch planning conceptually. The Kubernetes Deployment controller scales ReplicaSets dynamically based on actual state and constraints; it does not necessarily execute exact fixed groups like a manual pipeline.

### Three States to Track

- **Desired:** desired replica count and Pod template declared by the operator.
- **Updated:** Pods currently running the new template.
- **Available:** Pods ready and meeting availability conditions, including `minReadySeconds` if configured.

Never equate Updated Pods with Available Pods. A Pod can be created from the new image yet not Ready, or briefly Ready without stabilizing long enough to count as Available.

## 3. Parameters Governing Rollout Cadence

Kubernetes Deployments support two strategy types: `Recreate` and `RollingUpdate`. For Rolling Update, the two key parameters are `maxSurge` and `maxUnavailable`.

### 3.1. maxSurge — Extra Pods Allowed

`maxSurge` is the maximum number of extra Pods allowed above the desired replica count during a rollout.

For example, `replicas: 12` with `maxSurge: 3` lets total Deployment Pods reach roughly 15 during the update. Values can be integers or percentages. For percentages, Kubernetes rounds up.

Higher surge lets new Pods start faster without waiting to remove old Pods first. In return, more CPU, memory, IPs, scheduling slots, and shared dependency capacity are required.

### 3.2. maxUnavailable — Max Pods Allowed Unavailable

`maxUnavailable` is the maximum number of Pods allowed to be unavailable relative to desired replicas during a rollout. Percentage values round down.

For example, `replicas: 12` and `maxUnavailable: 2` allows Available Pods to drop at most 2 below target under rollout policy. This reduces surge requirements at the cost of lower serving capacity during replacement.

Kubernetes forbids setting both `maxSurge` and `maxUnavailable` to 0. There must be at least one way to make progress: adding new Pods or allowing some Pods to become unavailable.

### 3.3. Percentage Rounding

With `replicas: 10`, a `25%` configuration yields:

- `maxSurge: 25%` → rounds up to 3 Pods.
- `maxUnavailable: 25%` → rounds down to 2 Pods.

Do not estimate headroom by applying percentages and rounding arbitrarily. Follow Kubernetes rounding rules using the actual replica count.

### 3.4. Parameters Supporting Progress and Observation

| Parameter | Purpose | Impact |
|---|---|---|
| `minReadySeconds` | Continuous Ready duration before a new Pod counts as Available | Improves reliability, but lengthens each wave |
| `progressDeadlineSeconds` | Time limit Deployment waits for rollout progress | Useful for detecting stalled rollouts; does not auto-rollback |
| `revisionHistoryLimit` | Number of old ReplicaSet revisions retained | Affects history visibility and revision rollback |
| `startupProbe` | Gives application startup time | Prevents premature restarts on slow startups |
| `readinessProbe` | Determines whether Pod receives new requests | Determines when new Pods join the Service |
| `livenessProbe` | Detects stuck processes needing restart | Misconfiguration can cause restart loops |

Readiness must reflect real serving ability. If a probe only checks whether a port is open without waiting for caches or critical dependencies, Pods can take traffic too early. If readiness depends too tightly on a flaky downstream, all Pods can get pulled from the Service simultaneously.

### 3.5. PDB Does Not Replace maxUnavailable

A **PodDisruptionBudget (PDB)** limits Pods disrupted by voluntary disruptions such as evictions. Deployment Rolling Update uses `maxUnavailable` within the Deployment's own strategy to control Pod replacement. Never treat PDB as a substitute for `maxUnavailable` or assume PDB creates per-batch approval gates.

## 4. Estimating Rollout Completion Time

Rollout time is far more than running `kubectl apply`. A new Pod must be scheduled onto a node, pull its image, start containers, finish startup, pass readiness, and possibly warm up before handling steady traffic.

### 4.1. Time Components

Total time can be broken down as:

```text
T_total ≈ T_preflight
        + T_rollout
        + T_observation
        + T_final_validation
        + T_cleanup
```

Where:

- `T_preflight`: verifying manifests, quotas, images, capacity, migrations, and dependencies.
- `T_rollout`: time replacing Pods per surge/unavailable cadence.
- `T_observation`: time observing metrics after each batch or traffic step.
- `T_final_validation`: smoke tests, business checks, and SLO verification.
- `T_cleanup`: reclaiming old resources, closing change records, and ending the release window.

An estimate per wave:

```text
T_wave ≈ T_schedule
       + T_image_pull
       + T_startup
       + T_readiness
       + T_minReady
       + T_drain
```

Components can overlap: image pulls happen in parallel across nodes, old Pods drain while new Pods warm up, and the controller reconciles ReplicaSets continuously. Thus this formula serves as a conservative estimate; measure actual durations from prior rollouts.

### 4.2. Estimating Wave Count

In a gated batch workflow or progressive delivery process, replacing `N` replicas in target batches of `B`:

```text
Number of waves ≈ ceil(N / B)
```

This is a planning formula for explicitly defined waves. It is **not** an exact model for every Kubernetes Deployment reconciliation loop, since the controller continuously adjusts using Available Pods, surge, unavailable limits, and ReplicaSet status.

For automated Deployments, maximum surge Pods can serve as a rough wave-size reference when `maxUnavailable: 0`, yet inspect actual cluster status rather than assuming fixed-size waves.

### 4.3. Time Calculation Example

Suppose:

- 12 replicas.
- Each planned wave adds 3 new Pods.
- 4 waves replace all 12 Pods.
- Each wave averages 75 seconds to create Pods, pass readiness, and stabilize.
- Each wave includes a 60-second metric observation window before continuing.
- Preflight takes 2 minutes, final validation 2 minutes, cleanup 1 minute.

Estimate:

```text
T_rollout_and_gates = 4 × (75s + 60s) = 540s = 9 minutes

T_total = 2 minutes + 9 minutes + 2 minutes + 1 minute
        = 14 minutes
```

This is an illustrative estimate for a workflow with four sequential wave gates. If an automated Deployment runs without inter-wave observation gates, do not add 60 seconds per wave. Conversely, if each wave waits for manual approval, slow image pulls, or long startups, total time can be longer.

### 4.4. Why More Waves Increase Total Time

Shrinking batch size can reduce per-wave risk and make observation easier, yet increases how many times you wait for readiness, metric checks, and approvals.

Comparison for the same 12 Pods:

| Planned wave size | Waves | Pod replacement time at 75s/wave | Observation time at 60s/wave |
|---:|---:|---:|---:|
| 2 Pods | 6 | 7.5 minutes | 6 minutes |
| 3 Pods | 4 | 5 minutes | 4 minutes |
| 4 Pods | 3 | 3.75 minutes | 3 minutes |
| 6 Pods | 2 | 2.5 minutes | 2 minutes |
| 12 Pods | 1 | 1.25 minutes | 1 minute |

This table only compares sequential wave math. Larger waves can also raise concurrent startup load, database pressure, image registry traffic, and downstream load. Per-wave duration can lengthen when many Pods schedule or warm up simultaneously.

## 5. Kubernetes Rolling Update Configuration Example

The manifest below illustrates the `checkout-api` service with 12 replicas, up to 3 extra Pods during rollout, and zero tolerance for Available Pods dropping below Deployment target.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 12
  revisionHistoryLimit: 5
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 3
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api:v2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

With this configuration:

- During rollout, the controller can create up to 3 extra Pods above the 12 desired replicas.
- `maxUnavailable: 0` maintains the Deployment's target Available Pods during updates, requiring sufficient surge capacity.
- `minReadySeconds: 20` requires new Pods to remain continuously Ready for 20 seconds before counting as Available.
- `progressDeadlineSeconds: 600` flags rollouts making no progress within 10 minutes; does not auto-rollback.
- `revisionHistoryLimit: 5` retains prior ReplicaSets for history inspection and revision rollback.

This example uses tag `v2` for readability. Production should prefer immutable image digests and manifests managed in Git/Helm.

### Tracking Progress

```bash
kubectl apply -f deployment.yaml
kubectl rollout status deployment/checkout-api --timeout=10m
kubectl get deployment checkout-api -o wide
kubectl get replicasets -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl get events --sort-by=.lastTimestamp
```

Inspect history with:

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=<revision>
```

Do not look only for `successfully rolled out`. Check Ready Pod counts, HTTP errors, latency, restarts, saturation, and business metrics by version.

## 6. Automated Rollout vs. Gated Batch Rollout

Kubernetes Deployment RollingUpdate automatically reconciles ReplicaSets according to `maxSurge` and `maxUnavailable`. This guarantees Pod replacement follows availability states, yet **does not run business metric analysis or pause for operator approval after each batch**.

To pause after each batch and compare error rates, latency, or conversions, add progressive delivery mechanisms:

- Pipelines splitting rollouts into stages waiting for conditions/approvals.
- Argo Rollouts or Flagger providing progressive delivery and configurable analysis/gates.
- Gateways, Ingress, or service meshes controlling weighted traffic when canary routing is needed.
- Monitoring/alerting providing metrics distinguishing stable and canary.

`kubectl rollout pause` can pause Deployment progression for human review. It does not create batch gates, analyze metrics, or decide when resuming is safe. For approved batch-by-batch deployment, explicitly define who or which controller opens the next gate.

## 7. Observing Quality After Every Batch

Each batch is a chance to validate changes under load. Compare these signals between new Pods/version and the old group:

| Group | Metrics | Question |
|---|---|---|
| Availability | Ready Pods, endpoint count, HTTP 5xx, timeouts | Is serving capacity degraded? |
| Latency | p95/p99, dependency processing times | Is the new version slower than baseline? |
| Capacity | CPU, memory, throttling, restarts, queue depth | Does the new batch strain resources? |
| Database | connection pools, query latency, locks, replication lag | Are load or schema errors rising? |
| Business | successful orders, failed payments, duplicate transactions | Is business behavior accurate? |
| Dependencies | downstream error rate, retries, circuit breakers | Does the change overload dependent systems? |

Define stop thresholds in advance. Example: do not open the next batch if the new version's 5xx rate exceeds baseline by more than the agreed threshold, p95 latency breaches the SLO, or billing errors appear. Never reuse one fixed threshold across all systems; tailor thresholds to SLOs, traffic, severity, and minimum sample sizes.

### Example Verification Gate

```text
After each batch:
  1. Wait for new Pods to become Ready and clear minReadySeconds.
  2. Run smoke tests.
  3. Collect metrics over the observation window.
  4. Compare the new version against baseline.
  5. If PASS: authorize the next batch.
  6. If FAIL: halt rollout, preserve evidence, and evaluate rollback.
```

Under low traffic, a 1-minute window may yield too few samples. Longer windows or synthetic tests may be needed. If errors affect only one tenant or region, aggregate metrics can mask the issue.

## 8. Why Is Multi-Batch Rollback More Complex Than a Single Replacement?

Once a rollout has replaced part of the Pods, the system enters a **mixed-version** state: some Pods run `v1`, others run `v2`. When a failure is discovered, answer:

- How many Pods have updated?
- Which requests and jobs did `v2` process?
- Has `v2` written data or emitted new events?
- Is `v1` still compatible with current schemas and messages?
- Is there enough capacity to restart `v1` while `v2` still holds resources?
- Does traffic rely on sticky sessions, long-lived connections, or versioned caches?

Rollback does not erase what `v2` already did. It updates the desired application state to recreate old Pods and scale down new Pods via a reverse rollout. Completed requests, emitted messages, sent emails, and committed transactions remain.

### 8.1. Rollback Posture by Detection Time

| Detection point | System state | Assessment required |
|---|---|---|
| Before new Pods are Ready | Most or all old Pods still running | Startup, image, or config error; halt rollout and fix or roll back template |
| After first batch | `v1`/`v2` coexist | Per-version Pod counts, traffic served, side effects, and reversibility |
| Roughly halfway through rollout | Many requests hit `v2`, some `v1` remain | Schema/event compatibility, capacity to scale `v1`, and data reconciliation scope |
| After all Pods become `v2` | No `v1` Pods serving, though old ReplicaSet may remain | Restoring `v1` recreates Pods; verify revision, config, DB, and headroom |
| After old data structures are dropped | `v1` code may fail to read current state | Forward-fix, restore, or compensate; do not roll back images blindly |

### 8.2. Complexity Grows with the Amount of Change Absorbed

Evaluate rollback complexity along four dimensions:

1. **Version footprint:** fraction of Pods updated and number of coexisting versions.
2. **Data footprint:** records, events, cache keys, or jobs created/modified by `v2`.
3. **Dependency footprint:** services that received new API calls/messages and may lack `v1` compatibility.
4. **Recovery capacity:** headroom, old images/configs, revision history, and time needed to restore `v1`.

Batch count alone does not make rollback easy or hard. A 10-batch rollout updating stateless code with compatible schemas can roll back cleanly. A single-batch rollout that ran a destructive data migration can be very hard to reverse.

## 9. Executing a Multi-Batch Rollback

### 9.1. Stop Adding More of the New Version

Upon detecting anomalies, stop the pipeline or progressive delivery controller so no further batches open. Gather:

- Current Deployment, ReplicaSets, Pods, and revisions.
- Updated/available/ready Pod counts per version.
- Error rates, latency, and business metrics.
- Image digests, ConfigMap/Secret versions, and recent changes.
- Executed migrations, queues/events, and side effects.

For a Kubernetes Deployment, pause to investigate:

```bash
kubectl rollout pause deployment/checkout-api
kubectl get deployment checkout-api -o yaml
kubectl get rs -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
```

Pause stops controller rollout progression during investigation; it does not shift traffic back to the old version or restore the service on its own. Once rollback is decided, execute the appropriate rollback procedure. A paused Deployment must be resumed before running a revision rollback command; prevent concurrent pipelines from overwriting the Pod template simultaneously.

### 9.2. Verify Target Revision and Compatibility

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=<known-good-revision>
```

Confirm the target revision uses the exact known-good image digest and config. Verify current schemas, queued events, cache serialization, and dependencies. If `v2` wrote data `v1` cannot read, restore data compatibility first or opt for a forward-fix.

### 9.3. Revert to the Previous Revision

Once reversibility is confirmed, execute through the authoritative deployment source. For directly managed Deployments:

```bash
kubectl rollout undo deployment/checkout-api --to-revision=<known-good-revision>
kubectl rollout status deployment/checkout-api --timeout=10m
kubectl get rs -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
```

The `undo` command sets the Deployment's Pod template back to the selected revision. Because the strategy remains RollingUpdate, bringing `v1` back is itself a rollout: the controller scales up `v1` Pods and scales down `v2` Pods under current `maxSurge`/`maxUnavailable`. It is not an instant swap of all Pods.

If managed by GitOps or Helm, revert via the canonical source of truth. Direct `kubectl` edits may be overwritten by the GitOps reconciler.

### 9.4. Ensure Sufficient Capacity for the Reverse Rollout

A common mistake is sizing capacity only for rolling forward to `v2`, forgetting capacity needed to restore `v1`.

Suppose `v2` occupies all 12 desired Pods. Rolling back with `maxSurge: 3` and `maxUnavailable: 0` requires space to create new `v1` Pods before scaling down corresponding `v2` Pods. If nodes lack capacity or quotas are hit, `v1` Pods stay Pending and rollback drags out.

Before release, calculate headroom in both directions:

- Peak when scaling from `v1` to `v2`.
- Peak when scaling back from `v2` to `v1`.
- Minimum capacity serving traffic throughout.
- Node provisioning speed and image pull time during rollback.
- DB/downstream load spike when restarted old Pods initialize concurrently.

Never relax surge/unavailable mid-incident without evaluating impact. Allowing more unavailable Pods can unblock rollback in a tight cluster, yet cuts serving capacity and risks violating SLOs.

### Factoring RTO and RPO into the Rollback Plan

- **RTO (Recovery Time Objective)** is the target time to return service to acceptable levels. For multi-batch rollbacks, measure from error detection through stop decision, pipeline cancellation, restarting old Pods, readiness waits, endpoint checks, and smoke tests—not just ReplicaSet switching time.
- **RPO (Recovery Point Objective)** is the maximum acceptable data loss. Reverting an image does not delete transactions or events written by `v2`. If post-deploy data cannot be read by `v1`, pre-assessed forward-fixes, data conversions, or compensation/restore procedures are required.

For example, a 10-minute RTO can be breached if reverse rollout needs four waves taking 90 seconds each for old Pods to turn Ready, before counting investigation and smoke tests. If `v2` wrote incompatible data for 3 minutes prior to detection, RPO is not met merely by reverting code to `v1`; identify exact records needing reconciliation or recovery.

### 9.5. Monitor Reverse Rollout and Verify

Track Pod counts per revision, endpoints, and metrics. Once reverse rollout completes:

1. Confirm all target replicas run the selected image/version.
2. Confirm Pods are Ready and Available.
3. Inspect EndpointSlices and request paths across Service/Ingress/Gateway.
4. Run safe read/write smoke tests.
5. Verify queues, workers, databases, caches, and downstreams.
6. Reconcile transactions/jobs processed by `v2`.
7. Monitor error rate, latency, and business metrics across a stabilization window.

Never close an incident just because `kubectl rollout status` succeeded. That command confirms controller progression, not data or business accuracy.

## 10. Parameter Selection and Rollback Duration Example

Suppose:

- Deployment has 12 replicas.
- Each Pod requests 500m CPU and 512 MiB memory.
- `maxSurge: 3`, `maxUnavailable: 0`.
- Planned wave size is 3 new Pods.
- Each wave takes 75 seconds to create and reach available status.
- Post-wave observation window is 60 seconds.

Forward rollout estimate across four waves:

```text
T_forward ≈ 4 × (75s + 60s)
          = 540s
          = 9 minutes
```

If failure is detected after wave three, 9 Pods may already run `v2` and take traffic while 3 `v1` Pods remain. Rollback requires:

- Halting new waves.
- Assessing what those 9 `v2` Pods processed.
- Checking whether `v1` is compatible with current data.
- Bringing `v1` Pods back at the surge/unavailable cadence.
- Watching the reverse rollout and validating business state.

If each rollback wave also averages 75 seconds with no observation gates, Pod replacement takes roughly 4 waves × 75s = 5 minutes. With 60-second checks per wave, add ~4 minutes. These are planning estimates; real duration varies with cached images on nodes, scheduling, warm-up, draining, and metrics.

### Illustrative State Table

| Milestone | `v1` Pods | `v2` Pods | Action |
|---|---:|---:|---|
| Before rollout | 12 | 0 | Baseline |
| After wave 1 | 9 | 3 | Observe |
| After wave 2 | 6 | 6 | Observe |
| After wave 3 | 3 | 9 | Bug detected, stop expansion |
| Mid-rollback | 6 | 6 | Verify `v1` scaling back up |
| Rollback complete | 12 | 0 | Verify business flows |

This table uses 3-Pod batches for illustration rather than dictating exact Kubernetes control loop states. Terminating, Pending, or unready Pods may coexist, so read live cluster data.

## 11. Causes of Prolonged Multi-Batch Rollbacks

| Cause | Impact | Preparation |
|---|---|---|
| No headroom left | New `v1` Pods Pending during reverse scale | Reserve bidirectional capacity; check quotas/nodes |
| Old image pruned from registry | `v1` Pods fail to pull | Retain artifacts per retention policy; use immutable digests |
| Config/secrets mutated independently | `v1` image fails on new config | Version configs/secrets and bind them to releases |
| Misconfigured readiness | `v1` or `v2` takes traffic early or never becomes Available | Validate probes against real startup behavior |
| Breaking schema migration | `v1` fails read/write after rollback | Expand–Migrate–Contract; defer contract phase |
| New message/event format | Old consumers fail deserializing or misread | Versioned contracts, replay tests, adapters |
| Altered cache serialization | `v1` fails reading `v2` cache entries | Version keys/namespaces or maintain serializer compatibility |
| Irreversible side effects | Issued payments/emails/jobs persist | Idempotency, audit trails, compensation, reconciliation |
| GitOps reconciliation | Imperative rollback gets overwritten | Revert the canonical source of truth |
| Active pipeline | New rollout keeps pushing during rollback | Cancel pipelines, lock releases, assign single coordinator |

## 12. Reducing Multi-Batch Rollback Complexity

### 12.1. Maintain Compatibility Across the Entire Rollout Window

- Keep APIs/schemas/events compatible with both old and new versions.
- Never drop old fields/columns in the same rollout.
- Ensure consumers handle queued legacy messages.
- Version cache keys and payloads when needed.
- Test rollback after `v2` has written representative data.

### 12.2. Use Immutable Images and Configurations

Each release should carry an explicit set of references:

```text
release_id
  -> application image digest
  -> Deployment manifest revision
  -> ConfigMap version
  -> Secret reference/version
  -> migration version
  -> dependency contract version
```

This lets operators pinpoint exactly what must revert versus remain untouched during rollback.

### 12.3. Define Stop Thresholds Before Starting

Predefine:

- Maximum error rate or timeout rate.
- Maximum p95/p99 latency.
- Minimum Ready Pod count.
- CPU/memory and database connection ceilings.
- Business invariants such as zero billing discrepancies or dropped orders.
- Observation window and minimum request sample count.
- Personnel authorized to pause or roll back.

Thresholds must reflect SLOs and baselines. Critical data corruption may require an immediate stop without waiting for metric windows to close.

### 12.4. Conditional Rollback Automation

Progressive delivery controllers can pause rollouts or automatically revert to stable when analysis metrics fail. However, automated rollback is safe only when:

- Metrics are trustworthy and accurately split by version.
- Failure criteria are precisely specified.
- Code rollback does not break data or contracts.
- Stable retains enough capacity.
- No migrations/side effects require manual intervention.

Never automate rollback based solely on Pod readiness when bugs lie in business logic or data.

## 13. Practice Exercise: Four-Wave Rollout and Rollback After Wave Three

**Scenario:** `inventory-api` runs 12 `v1` replicas. The team deploys `v2` using Rolling Update with `maxSurge: 3` and `maxUnavailable: 0`. Each Pod handles steady traffic, shares a database, and a worker reads events from a queue.

### Tasks

1. Calculate planned wave count for 3 new Pods per wave.
2. Measure time from Pod creation to Available status in staging.
3. Calculate rollout duration if each wave takes 70s plus 50s observation.
4. After wave 1, verify per-version readiness, error rate, and latency.
5. After wave 2, test concurrent `v1`/`v2` DB read/write and old consumer reading new events.
6. After wave 3, simulate `v2` spiking HTTP 5xx and emitting a new event type.
7. Stop opening the next wave, collect evidence, and evaluate whether `v1` understands the new event/schema.
8. If compatible, roll back the revision and watch batches revert to `v1`.
9. If incompatible, propose a forward-fix or adapter before reverting code.
10. Measure actual RTO and compare against target.

### Calculation Hint

```text
Planned waves = ceil(12 / 3) = 4

T_forward ≈ 4 × (70s + 50s)
          = 480s
          = 8 minutes
```

When rolling back after wave 3, count more than Pod replacement time. Add pipeline stop, investigation, compatibility checks, `v1` scale-up, readiness, observation, and data reconciliation.

### Sample Recording Table

| Milestone | `v1` Pods | `v2` Pods | Ready/Available | Error rate | p95 | Decision |
|---|---:|---:|---|---|---|---|
| Baseline | 12 | 0 | | | | Proceed |
| Wave 1 | 9 | 3 | | | | |
| Wave 2 | 6 | 6 | | | | |
| Wave 3 | 3 | 9 | | | | Stop / continue |
| Rollback started | | | | | | |
| Rollback complete | 12 | 0 | | | | |

### Self-Check Questions

1. **Why can raising `maxSurge` shorten rollout yet fail to guarantee shorter total release time?**  
   *Scheduling, startup, readiness, observation, and dependency times may dominate; higher surge also increases resource pressure.*

2. **Why can `maxUnavailable: 0` still get stuck?**  
   *New Pods can remain Pending, fail Ready, lack node capacity, or fail startup; the controller cannot scale down old Pods to advance.*

3. **Is rolling back after wave three as simple as deleting 9 `v2` Pods?**  
   *No. `v1` Pods must be recreated under the rollout strategy while maintaining capacity, verifying data, and auditing requests/jobs handled by `v2`.*

4. **When is rolling back an image unsafe?**  
   *When schemas, messages, or data changed in ways `v1` cannot parse, or when side effects cannot be reversed.*

5. **Does a Deployment reporting `successfully rolled out` prove business correctness?**  
   *No. Check per-version metrics, smoke tests, and business KPIs.*

## 14. Checklists Before and During Multi-Batch Rollouts

**Before rollout**

- [ ] Determined replica count, `maxSurge`, `maxUnavailable`, and peak capacity.
- [ ] Measured scheduling, image pull, startup, readiness, and drain durations.
- [ ] Calculated planned wave count and observation windows.
- [ ] Checked node capacity, quotas, IPs, and shared dependencies.
- [ ] Retained old image digests, manifest revisions, and config/secret versions.
- [ ] Tested `v1`/`v2` concurrent read/write against schemas, caches, and events.
- [ ] Defined stop thresholds, dashboards, and decision owners.

**During each wave**

- [ ] Confirmed new Pods use the exact image digest.
- [ ] Waited for Ready and Available per configuration.
- [ ] Checked EndpointSlices and live requests.
- [ ] Compared error rates, latency, saturation, and business metrics.
- [ ] Opened the next wave only after passing the gate.

**During rollback**

- [ ] Halted pipelines/progressive rollout.
- [ ] Recorded Pod counts per version and failure evidence.
- [ ] Verified target revision, image, and configuration.
- [ ] Evaluated schemas, events, caches, and side effects.
- [ ] Confirmed headroom for the reverse rollout.
- [ ] Monitored `v1` Pods returning, endpoints, and metrics.
- [ ] Reconciled transactions/jobs processed by `v2`.

**Conclusion:** Rolling Update completion time depends on Pod replacement waves, time for each Pod to reach Available, and inter-wave observation windows. Small batches limit blast radius and aid early detection at the cost of longer wait times; large batches reduce cycle count while raising capacity pressure and blast radius. Multi-batch rollback is a controlled reverse rollout requiring bidirectional headroom, known-good revisions/images/configs, compatible data, and post-recovery business verification.
