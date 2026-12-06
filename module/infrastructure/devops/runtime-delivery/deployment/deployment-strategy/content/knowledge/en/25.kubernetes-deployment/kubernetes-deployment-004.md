# Monitoring Rollout Progress and Understanding Progress Deadline Limits

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Kubernetes Deployment manages running a new Pod template and gradually replacing Pods of the old ReplicaSet. During a rollout, operations teams need to know whether the controller has created a new ReplicaSet, whether new Pods have scheduled and become Ready, how far old replicas have scaled down, and whether the new version is actually serving traffic.

`progressDeadlineSeconds` helps detect when a Deployment has made no progress within a specified duration. However, it is not a maximum duration limit for the entire release, not a request timeout, and does not trigger an automatic rollback upon expiration. It is simply a status signal allowing the controller to mark the rollout as stalled; operators or the delivery system must analyze the root cause and decide the next step.

This lesson guides reading rollout status, understanding what counts as progress, choosing a progress deadline aligned with startup and health checks, distinguishing controller deadlines from CLI command timeouts, diagnosing stalled Deployments, and verifying results across Recreate, Rolling Update, Blue-Green, and Canary strategies.

## 1. How Does a Deployment Rollout Proceed?

A Deployment manages ReplicaSets; a ReplicaSet manages the Pod count for a Pod template. When the Pod template changes, the Deployment controller creates a new ReplicaSet and adjusts replica counts between the new ReplicaSet and old ReplicaSets according to the rollout strategy.

With Rolling Update, the process typically includes:

1. A user or GitOps controller updates the Pod template—for instance, image digest, environment variables, or configuration.
2. The Deployment's `metadata.generation` increments; the controller observes the new generation.
3. The Deployment controller creates a new ReplicaSet for the new Pod template.
4. The new ReplicaSet creates Pods; the scheduler finds suitable nodes and kubelet pulls images and starts containers.
5. Startup probes, readiness probes, and other conditions determine whether Pods can accept traffic.
6. The Deployment controller scales up new replicas and scales down old replicas according to `maxSurge`/`maxUnavailable`.
7. When new replicas reach the desired count and meet the Available condition, the rollout completes.

```mermaid
flowchart TD
    A[Pod template updated] --> B[Deployment controller observes new generation]
    B --> C[Create new ReplicaSet]
    C --> D[New Pods created and scheduled]
    D --> E[Image pull and container startup]
    E --> F[Startup / Readiness checks]
    F --> G{New Pods Ready and Available?}
    G -->|No| H[Investigate pending, crash, or probe]
    H --> F
    G -->|Yes| I[Scale up new replicas, scale down old replicas per strategy]
    I --> J{Desired replicas reached?}
    J -->|No| D
    J -->|Yes| K[Rollout complete]
```

Recreate follows a different order: the Deployment scales the old ReplicaSet down to 0 first before bringing up the new ReplicaSet. Despite differing strategies, Pod status, ReplicaSets, health, and Deployment conditions still need to be monitored.

## 2. What Counts as Rollout Progress?

The Deployment controller treats certain state transitions as progress, such as:

- The Deployment creates a new ReplicaSet.
- The new ReplicaSet scales up.
- Old ReplicaSets scale down.
- New replicas become Ready/Available and the available replica count increases.

The key point is that the controller tracks rollout progress at the Deployment/ReplicaSet/Pod level. It does not directly measure business quality of requests, ingress traffic shift percentages, data correctness, or whether customers complete transactions.

For example, new Pods might be continually created and transition to Ready, so from the controller's perspective the Deployment is making progress. Yet the new version could still return HTTP 500 on a specific route or write corrupt data. Conversely, a Pending Pod due to resource scarcity can halt rollout progress even while the old application continues serving fine.

Therefore, combine:

- **Deployment progress:** ReplicaSets, replica counts, conditions, and deadlines.
- **Pod health:** scheduling, container state, startup/readiness/liveness probes.
- **Traffic health:** live requests broken down by version, route, and region.
- **Business health:** transactions, data, queues, and business metrics.

## 3. What Does `progressDeadlineSeconds` Mean?

`spec.progressDeadlineSeconds` is the maximum duration a Deployment is allowed to go without progress before the controller marks the rollout as stalled. Kubernetes defaults to 600 seconds (10 minutes) if omitted.

This value must be a positive integer and must not be smaller than `minReadySeconds`. When choosing a deadline, account for the time a Pod must stay Ready to count as Available. Whenever the controller records a new progress step, the stall-tracking clock resets; thus, the deadline is not a countdown of total elapsed time since the release began.

When no progress occurs within this period, the Deployment receives a condition with reason `ProgressDeadlineExceeded`. This is a signal for operators to investigate; the Kubernetes Deployment controller continues reconciling the Deployment and retrying based on current state.

Example configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  progressDeadlineSeconds: 600
  minReadySeconds: 10
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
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
          image: registry.example.com/checkout-api@sha256:0123456789abcdef
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 1
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

In this example, the startup probe allows roughly `36 × 5 = 180` seconds for initialization. A 600-second progress deadline provides extra buffer for scheduling, rollout, and other progress steps. This is a sample configuration; adjust it according to startup distribution, replica count, capacity, and service SLOs.

### 3.1. When the Deadline Is Exceeded

When a Deployment makes no progress within the configured period, the condition may report:

```text
Type:    Progressing
Reason:  ProgressDeadlineExceeded
Message: Deployment has timed out progressing.
```

Exact messages vary by Kubernetes version and rollout state. Read full conditions, ReplicaSets, Pods, and Events to pinpoint the cause.

Key points:

- `ProgressDeadlineExceeded` does not automatically delete the new ReplicaSet.
- Kubernetes does not automatically run `kubectl rollout undo`.
- The controller keeps reconciling and can record progress once the root cause is resolved.
- Pipelines/automation can use this condition as a Fail/Hold/Incident signal, but require separate logic to decide on rollback.
- If the Deployment is paused, the controller does not evaluate progress normally during the pause; check pause status before interpreting the deadline.

### 3.2. Deadline Is Not Total Rollout Duration

A common misconception is setting `progressDeadlineSeconds: 600` and assuming the entire rollout must finish within 10 minutes. Its real meaning is capping the duration spent with zero progress.

If each batch of Pods continues progressing steadily, a rollout can run longer than 10 minutes without being flagged as stalled. Conversely, if new Pods fail to schedule or stay unready with zero progress for 10 minutes, the Deployment may be marked stalled even if total elapsed time wasn't the sole concern.

To cap total pipeline/release execution time, add a timeout in the CI/CD system or delivery controller. That timeout is independent of `progressDeadlineSeconds`.

## 4. Distinguishing Related Timeouts and Durations

| Mechanism | Scope | What happens when it expires? |
|---|---|---|
| `progressDeadlineSeconds` | Window of zero progress for a Deployment | Deployment condition reports `ProgressDeadlineExceeded`; no auto-rollback |
| `kubectl rollout status --timeout` | Duration CLI client waits for rollout status | CLI command exits with timeout error; Deployment spec unchanged |
| CI/CD job timeout | Duration pipeline waits for deploy/analysis step | Job may fail/cancel; cluster actions depend on pipeline logic |
| `startupProbe` budget | Time allowed for container to finish startup | Container restarts if startup probe fails consecutively past threshold |
| `readinessProbe` | Checks ability to accept traffic | Pod transitions to NotReady on threshold failures; container is not restarted |
| `livenessProbe` | Checks whether process can continue operating | Container restarts on threshold failures |
| `minReadySeconds` | Time Pod must stay Ready before counting Available | Delays when replicas count as Available |
| `terminationGracePeriodSeconds` | Time allowed for process shutdown | Upon expiration, container may be forcibly terminated |

Example:

```bash
kubectl rollout status deployment/checkout-api --timeout=8m
```

This command only waits up to 8 minutes for the current CLI invocation. If the command times out, the Deployment can still keep running in the cluster. `progressDeadlineSeconds` remains governed by the Deployment spec.

## 5. Status Fields to Read

When inspecting `kubectl get deployment`, do not look solely at the `READY` column. Cross-check desired state, observed state, and conditions.

| Field | Meaning |
|---|---|
| `metadata.generation` | Latest spec generation updated by user/controller |
| `status.observedGeneration` | Generation that the Deployment controller has observed/processed |
| `status.replicas` | Total current replicas belonging to the Deployment |
| `status.updatedReplicas` | Replicas running the latest Pod template |
| `status.readyReplicas` | Replicas currently Ready |
| `status.availableReplicas` | Replicas counted Available per readiness and `minReadySeconds` |
| `status.unavailableReplicas` | Replicas not yet Available relative to desired state |
| `status.conditions` | Conditions such as Progressing, Available, and ReplicaFailure |

Common condition interpretations:

| Condition/reason | Practical meaning |
|---|---|
| `Progressing=True`, `NewReplicaSetAvailable` | Deployment completed the rollout by controller criteria |
| `Progressing=True`, `ReplicaSetUpdated` or corresponding progress reason | Controller is recording active rollout progress |
| `ProgressDeadlineExceeded` | No progress within the configured deadline |
| `Available=True`, `MinimumReplicasAvailable` | Minimum required Available replicas met per Deployment spec |
| `ReplicaFailure=True`, `FailedCreate` | ReplicaSet failed to create Pods; usually inspect Events/quotas/admission |

Conditions can coexist and exact messages vary by situation. `Available=True` does not guarantee all new replicas are ready; the Deployment might still have partial old capacity serving traffic.

### 5.1. Compare Generations to Avoid Reading Stale Status

If `metadata.generation` is greater than `status.observedGeneration`, the controller has not finished processing the latest spec. Do not conclude a rollout is hung based on stale status immediately after an update.

Once `observedGeneration` catches up, proceed to inspect replica counts, conditions, and events. A Deployment with updated `observedGeneration` whose `updatedReplicas` does not rise may be stuck on scheduling, image pulls, admission, or Pod creation.

## 6. Parameters Affecting Rollout Speed

### 6.1. `maxSurge` and `maxUnavailable`

For Rolling Update:

- `maxSurge` limits how many Pods can exceed desired replicas during rollout.
- `maxUnavailable` limits how many Pods can be non-Available relative to desired replicas during rollout.
- If expressed as percentages, `maxSurge` rounds up and `maxUnavailable` rounds down.
- Both `maxSurge` and `maxUnavailable` cannot be 0.

For example, a Deployment with 4 replicas, `maxSurge: 1`, and `maxUnavailable: 0`: the controller can create one extra new Pod, but will not proactively drop Available Pods below the desired count per strategy limits. If the cluster lacks CPU/memory or quota for the surge Pod, the new Pod may sit Pending and the rollout makes no progress.

### 6.2. `minReadySeconds`

`minReadySeconds` is the time a Pod must maintain continuous Ready status before the Deployment counts it as Available. Default is 0.

Setting a value > 0 helps avoid treating a Pod that stays Ready for a few seconds and crashes as stable. However, it delays increments to `availableReplicas` and can lengthen the rollout. Factor this interval into progress planning and deadlines.

### 6.3. `revisionHistoryLimit`

`revisionHistoryLimit` specifies how many old ReplicaSet revisions are kept for rollout history/rollback. It does not speed up rollouts and does not replace data backups. Setting it too low can leave the team without the desired revision for `kubectl rollout undo`; setting it high requires accounting for the retained old ReplicaSets.

### 6.4. Replica Count and Cluster Resources

Replica counts, resource requests/limits, node capacity, quotas, topology spread, affinity, taints/tolerations, and volume attachments all affect how quickly new Pods schedule. `progressDeadlineSeconds` does not conjure resources and cannot resolve capacity shortages.

If rollouts routinely stay Pending due to insufficient resources, adjust capacity, surge strategy, or deployment scheduling; raising the deadline merely makes the system wait longer before reporting stalled.

## 7. Calculating the Deadline from Real Progress Intervals

Since `progressDeadlineSeconds` measures intervals without progress, estimate the longest reasonable interval for a single progress step to complete—not simply the total rollout time.

For the first Pod of a new ReplicaSet, components may include:

- Controller and scheduler processing time.
- Image pull time if the node does not have the image cached.
- Init container and container startup time.
- Startup probe time allowing application initialization.
- Readiness probe time confirming the Pod can serve traffic.
- `minReadySeconds` stability time before counting the replica Available, if progress/availability criteria wait on it.

A conservative planning approach:

\[
T_{first\ progress}=T_{schedule}+T_{image}+T_{init}+T_{startup}+T_{readiness}+T_{stability}
\]

Then add margin for infrastructure variance and choose `progressDeadlineSeconds` larger than that total. This formula is an estimation model; not every component always runs strictly sequentially or applies to every rollout.

Example:

| Component | Expected budget |
|---|---:|
| Scheduling and admission | 20 seconds |
| Image pull | 45 seconds |
| Init container | 30 seconds |
| Application startup | 120 seconds |
| Readiness and stability confirmation | 25 seconds |
| Total estimate | 240 seconds |

If p99 cold start is around 4 minutes and nodes sometimes pull images, a 5–6 minute deadline is a reasonable starting point to test. For a service booting in 20 seconds, a 30-minute deadline delays alerting when Pods cannot schedule. Measure p95/p99 startup and monitor deadline-exceeded occurrences across multiple releases.

Do not set the deadline too tightly against the startup budget. A single probe timeout, slow image pull, or node pressure can cause the rollout to be flagged stalled even when the application just needs slightly more valid time.

## 8. Reading Rollout Status with `kubectl`

Common commands:

```bash
# Watch rollout; timeout here belongs solely to the CLI client
kubectl rollout status deployment/checkout-api --timeout=8m

# View status and replica counts
kubectl get deployment checkout-api -o wide

# View conditions, strategy, events, and related ReplicaSets
kubectl describe deployment checkout-api

# View ReplicaSets for the service
kubectl get rs -l app=checkout-api -o wide

# View Pods, nodes, readiness, and container states
kubectl get pods -l app=checkout-api -o wide

# View revision history
kubectl rollout history deployment/checkout-api

# View latest events in namespace
kubectl get events --sort-by=.lastTimestamp
```

To watch a specific revision, use:

```bash
kubectl rollout status deployment/checkout-api --revision=7 --timeout=8m
```

If a new rollout begins while watching without pinning a revision, `kubectl rollout status` may switch to tracking the newest rollout instead of the original one. Use `--revision` when checking a specific revision.

### 8.1. Viewing Conditions and Replica Counts as YAML

```bash
kubectl get deployment checkout-api -o yaml
```

Focus on:

- `metadata.generation` and `status.observedGeneration`.
- `status.updatedReplicas`, `readyReplicas`, `availableReplicas`, `unavailableReplicas`.
- `status.conditions[].type`, `status`, `reason`, `message`, `lastUpdateTime`, and `lastTransitionTime`.
- `spec.progressDeadlineSeconds`, `minReadySeconds`, and `strategy`.

### 8.2. Recording Change Cause and Revision History

Revision history is more useful when each update carries an intelligible change cause. Depending on deployment tooling, you can annotate:

```bash
kubectl annotate deployment/checkout-api \
  kubernetes.io/change-cause="Deploy checkout-api v2.4.1; change CHG-2048"
```

Annotations are solely operator-facing metadata; they do not replace a release record containing artifact digests, commits, analyses, and traffic decisions. Avoid writing secrets or sensitive data into annotations.

## 9. Diagnosing Stalled Deployments by Stage

When encountering `ProgressDeadlineExceeded`, do not immediately bump the deadline. Find the last completed progress step and the next step that is blocked.

| Symptom | Possible cause | Check next |
|---|---|---|
| No new ReplicaSet created | Invalid selector/template, admission/policy block, or controller hasn't observed generation | `describe deployment`, conditions, controller events, and manifest |
| New ReplicaSet exists but cannot create Pods | Quota, admission webhook, service account, or invalid Pod config | `describe rs`, namespace events, quota, and webhooks |
| Pod Pending | Insufficient CPU/memory, node selector/affinity, taint/toleration, unbound PVC | `describe pod`, scheduler events, node capacity, and storage |
| `ImagePullBackOff` | Wrong image/tag/digest, registry auth, or network issue | Pod events, image reference, `imagePullSecrets`, and registry |
| `CrashLoopBackOff` | App crash, missing config/secret, bad command, or failing dependency startup | Container logs, previous logs, config references, and startup probe |
| Startup probe failing | Startup budget too low, app failing to boot, or wrong endpoint | Startup histogram, probe path/port, logs, and dependencies |
| Readiness probe failing | App cannot accept requests, route/pool unready, or wrong health endpoint | Readiness endpoint, mandatory dependencies, EndpointSlice, and logs |
| Pod Ready then back to NotReady | Flapping, CPU pressure, GC pauses, unstable dependency | Probe latency, restart count, resource saturation, and readiness transitions |
| New Pods Available yet rollout incomplete | Old replicas haven't scaled down, desired replicas changed, another rollout started, or controller waiting | ReplicaSet counts, HPA events, strategy, and rollout revision |
| Rollout slow during scale-down | Long requests, `preStop`, termination grace, or volume detach | Pod termination timeline, in-flight requests, and node/storage events |

### 9.1. Pod Pending Due to Insufficient Capacity

With `maxSurge: 1`, Kubernetes needs extra capacity to create a new Pod before removing an old Pod. If the cluster is full, new Pods stay Pending. Increasing `progressDeadlineSeconds` does not help the scheduler find CPU/memory.

Options to consider:

- Add nodes/capacity or tune the autoscaler.
- Review resource requests if over-provisioned compared to measured usage.
- Adjust `maxSurge`/`maxUnavailable` if SLOs allow.
- Schedule rollouts during lower cluster load.
- Check whether affinity, topology spread, or quotas are excluding suitable nodes.

Do not arbitrarily cut resource requests just to get Pods scheduled; doing so can trigger CPU throttling or OOM under live traffic.

### 9.2. Readiness Failing

A Pod may have running containers yet remain NotReady. Check whether the readiness endpoint returns proper status, which dependencies are essential, whether connection pools opened, and whether the startup probe succeeded.

Readiness probes should not query a long list of optional dependencies. If a minor auxiliary service fails and marks every Pod NotReady, traffic can concentrate elsewhere and trigger cascading failures. Distinguish serving-capability readiness from the health of every dependency.

### 9.3. Liveness Restart Loops

Liveness failures restart containers. If liveness depends on external databases or APIs, a dependency outage can restart all Pods at once. Inspect `lastState`, restart counts, container logs, and probe failure events. Liveness should detect unrecoverable hung processes; readiness controls traffic when an instance temporarily cannot serve.

## 10. `kubectl rollout status` and Pipeline Timeouts Are Not Identical

A pipeline may have three independent timers:

1. `progressDeadlineSeconds` on the Deployment: detects lack of progress.
2. `kubectl rollout status --timeout`: limits how long a single CLI invocation waits.
3. CI/CD job timeout: limits how long the pipeline step/job may run.

For example, a Deployment has a 10-minute progress deadline, the CLI command timeout is 5 minutes, and the CI job timeout is 15 minutes. After 5 minutes, the CLI command can exit while the Deployment keeps progressing inside the cluster. The pipeline can retry or keep checking per policy; never assume a CLI timeout means the rollout failed in the cluster.

Conversely, the Deployment can report `ProgressDeadlineExceeded` before the CI job times out. Pipelines should inspect conditions and apply Hold/Fail/Incident policies rather than waiting blindly for the job timeout.

A robust pipeline should:

- Track the exact Deployment/revision and cluster/namespace.
- Read `observedGeneration` before evaluating status.
- Treat `ProgressDeadlineExceeded` as a signal requiring investigation.
- Enforce a separate overall release timeout.
- Never auto-rollback without verifying data compatibility and side effects.
- Record artifact digest, config revision, analysis evidence, and decision.

## 11. Progress Deadlines Across Deployment Strategies

`progressDeadlineSeconds` belongs to a specific Deployment. It does not manage multi-Deployment workflows or traffic-switching steps at higher layers.

| Strategy | How progress is interpreted | Limits to remember |
|---|---|---|
| Recreate | Deployment scales down old workload then brings up new ReplicaSet | There may be a gap with zero Available Pods; deadline does not directly measure user downtime |
| Rolling Update | New ReplicaSet scales up, new Pods become Ready/Available, old ReplicaSet scales down | Deadline does not guarantee new-version requests have good quality |
| Blue-Green | Typically two separate Deployments; each Deployment has its own progress deadline | Green Deployment completing does not mean routes shifted; traffic switch is a separate step |
| Canary | May use a separate Deployment for canary or progressive delivery tools | Deployment deadline does not evaluate analysis windows, sample sizes, or weight increments |

With Blue-Green, a Green Deployment can finish its rollout while the load balancer still routes 100% to Blue. With Canary, canary Pods can be Ready while per-version metrics still lack sufficient samples. You need a release controller tracking both Kubernetes status and traffic/analysis.

## 12. Health Checks and Rollout Progress Are Not Synonymous

Readiness probes decide whether Pods can receive traffic. `minReadySeconds` decides how long Pods must stay Ready to count as Available. Deployment rollout status uses replica states and conditions to judge completion.

However, health checks have limits:

- `/readyz` can return 200 while a business route throws errors.
- Pods can be Ready while dependency connections degrade shortly afterward.
- Readiness does not prove output data is accurate or free of duplicate side effects.
- A Deployment can complete despite high per-version error rates if probes do not detect them.
- Overly sensitive probes can cause Pods to flap even while the app handles most requests.

Therefore, pair progress status with request error rates, latency, saturation, traces, and business metrics. For Canary, split stable/candidate by version labels and check freshness/sample adequacy before promoting.

## 13. Rolling Back When the Progress Deadline Is Exceeded

`ProgressDeadlineExceeded` signals a stalled rollout, not an automatic rollback decision. Before reverting to an old revision, check:

- Can the old version read the schema and data written by the new version?
- Are newly emitted messages/events compatible with old consumers?
- Are sessions, tokens, signing keys, and credentials still compatible?
- Do external side effects that already occurred need reconciliation or compensation?
- Does rollback meet RTO/RPO without losing valid writes?

If rollback is safe, follow a tested runbook:

```bash
# View revision history
kubectl rollout history deployment/checkout-api

# Inspect details of a specific revision
kubectl rollout history deployment/checkout-api --revision=6

# Revert to the chosen revision after verifying compatibility
kubectl rollout undo deployment/checkout-api --to-revision=6

# Monitor recovery rollout
kubectl rollout status deployment/checkout-api --timeout=8m
```

`kubectl rollout undo` reverts the Deployment's Pod template to a previous revision; it does not undo database migrations, published messages, payments, or external system changes.

If rollback is unsafe, halt promotion and contain blast radius. You can toggle feature flags if data-compatible, hold traffic at current exposure, fix configuration, ship a hotfix, or migrate forward. Record the decision and evidence rather than merely changing image tags.

## 14. Practical Example: Stalled `checkout-api` Rollout

Suppose `checkout-api` has 4 replicas, Rolling Update with `maxSurge: 1`, `maxUnavailable: 0`, `minReadySeconds: 10`, and `progressDeadlineSeconds: 420`. The new version uses a new image digest and takes about 2 minutes to start with a cold cache.

**Step 1 — Monitor status.** The pipeline runs `kubectl rollout status` and watches the Deployment. After a few minutes, `updatedReplicas` remains 0; `metadata.generation` briefly exceeded `status.observedGeneration`.

**Step 2 — Inspect ReplicaSets and Pods.** Once the controller observed the new generation, the new ReplicaSet appeared, but its Pod is Pending. `kubectl describe pod` shows the scheduler could not find a node with enough memory per resource requests.

**Step 3 — Distinguish the root cause.** This is a capacity/scheduling issue, not a startup probe or application bug. The progress deadline cannot create resources; increasing the deadline only prolongs waiting.

**Step 4 — Controlled remediation.** The team adds node capacity or adjusts the rollout window per policy. Keep `maxUnavailable: 0` so current serving capacity isn't actively reduced. The new Pod schedules, pulls the image, and starts up.

**Step 5 — Verify progress.** The startup probe succeeds, readiness passes, the Pod remains Ready for `minReadySeconds`, `availableReplicas` rises, and the old ReplicaSet scales down gradually. Watch conditions to confirm Deployment completion.

**Step 6 — Verify application health.** Even after rollout completion, the team continues comparing 5xx, p95/p99, saturation, and payment reconciliation by version. If business metrics degrade, halt further expansion or roll back per the compatibility runbook.

If Pods remained Pending past 420 seconds and conditions reported `ProgressDeadlineExceeded`, the controller would not auto-rollback. The pipeline would create an incident/Hold decision, archive events and artifact/config revisions, and execute recovery after identifying the cause.

## 15. Checklist for Monitoring Rollouts and Progress Deadlines

### Before Rollout

- [ ] Identify Deployment, namespace, cluster, artifact digest, and revision.
- [ ] Measure p95/p99 startup, image pull, init container, and readiness durations.
- [ ] Choose `progressDeadlineSeconds` with buffer for valid zero-progress intervals.
- [ ] Check `maxSurge`, `maxUnavailable`, `minReadySeconds`, and capacity.
- [ ] Health endpoints match intent; readiness/liveness do not trigger dependency cascades.
- [ ] Overall CI/CD timeout is configured independently of the progress deadline.

### During Rollout

- [ ] Track `metadata.generation` and `status.observedGeneration`.
- [ ] Track `updatedReplicas`, `readyReplicas`, `availableReplicas`, and `unavailableReplicas`.
- [ ] Read Progressing, Available, ReplicaFailure conditions and Events.
- [ ] Inspect ReplicaSets/Pods by revision when progress stalls.
- [ ] Distinguish Pending, `ImagePullBackOff`, `CrashLoopBackOff`, and readiness failures.
- [ ] Compare desired traffic against observed traffic when external routing is involved.
- [ ] Monitor application and business metrics by version.

### When Deadline Is Exceeded

- [ ] Identify the last progress step and the stage currently blocked.
- [ ] Check scheduling, quotas, image registry, init containers, probes, and dependencies.
- [ ] Do not assume `ProgressDeadlineExceeded` triggers auto-rollback.
- [ ] Do not confuse CLI timeouts or CI job timeouts with controller deadlines.
- [ ] Evaluate database/message/session/key/side-effect compatibility before rolling back.
- [ ] If rollback is unsafe, contain and roll forward per runbook.
- [ ] Record the release decision, evidence, owner, and post-recovery verification steps.

`progressDeadlineSeconds` is a detector for a Deployment making no progress, not an auto-rollback switch or a cap on total release time. Read conditions alongside generation, replica counts, Pod events, and health checks to locate the exact blocked stage; then combine application metrics and data compatibility before choosing to proceed, hold, roll back, or roll forward.
