# Tracking Progress, Pausing, and Resuming Batch Rollouts

> **Chapter:** Rolling Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud platforms.

## Learning Objectives

After this lesson, learners can:

1. Read Deployment and ReplicaSet status to identify which rollout stage is active.
2. Distinguish between created Pods, Ready Pods, and Available Pods.
3. Understand how `maxSurge`, `maxUnavailable`, and `minReadySeconds` govern Rolling Update pacing.
4. Use `kubectl rollout status`, `pause`, `resume`, `history`, and `undo` for their intended purposes.
5. Place per-batch checkpoints, monitoring health and business metrics before letting a rollout proceed.
6. Recognize slow, stalled, or deadline-exceeded rollouts and respond per runbook without losing version tracking.
7. Distinguish pausing a rollout from stopping traffic, rolling back, or stopping the entire application.

## 1. Why Track Rollouts Batch by Batch?

Rolling Update replaces old-version Pods with new-version Pods incrementally. The goal is to preserve serving capability while changing versions. However, a newly created Pod does not mean the application is ready; a Ready Pod does not prove business logic works properly under real load either.

For instance, a Deployment has 8 replicas. During a release, the system may create some new Pods, wait for them to become ready, scale down old Pods, and move to the next batch. If new Pods have a configuration bug, the rollout can stall or reduce capacity. If it continues automatically without observation, the bug can spread across many replicas before operations notices.

Batch-by-batch tracking helps teams:

- Know how many replicas the new version has replaced.
- Verify new Pods start, turn Ready, and serve real requests.
- Track error rates, latency, saturation, and business indicators.
- Maintain sufficient capacity throughout the process.
- Halt progression on abnormal signals to investigate before blast radius grows.
- Resume after resolving root causes with evidence of safety.

**Rolling Update does not wait for operator approval between batches by default.** The Deployment controller progresses automatically per policy. `maxSurge` and `maxUnavailable` bound concurrent Pod changes; `pause`/`resume` let operators control when the controller advances. If an automated approval gate is required after each traffic step, a pipeline or dedicated progressive delivery tool may be needed.

## 2. Components That Form Rollout Progress

### 2.1. Deployment and ReplicaSet

A Deployment manages ReplicaSets; each Pod template revision typically maps to a ReplicaSet. In a Rolling Update:

1. The Deployment receives a new Pod template.
2. The controller creates a ReplicaSet for the new revision.
3. The new ReplicaSet scales up Pods within rollout limits.
4. Once new Pods meet readiness conditions, the old ReplicaSet scales down gradually.
5. Progression continues until desired replicas run the new revision and reach Available status.

Overview diagram:

```mermaid
flowchart TD
    A[Deployment: 8 replicas] --> B[Old ReplicaSet: 8 Pods]
    A --> C[New ReplicaSet: starts at 0 Pods]
    C --> D[Create a batch of new Pods]
    D --> E{New Pods Ready and Available?}
    E -->|Not yet| F[Hold state / investigate]
    E -->|Yes| G[Scale down part of old ReplicaSet]
    G --> H{8 new-version Pods reached?}
    H -->|Not yet| D
    H -->|Yes| I[Rollout complete]
```

This is a conceptual diagram; exact Pod increments/decrements depend on replica count, `maxSurge`, `maxUnavailable`, cluster state, and readiness timing.

### 2.2. Numbers in Deployment Status

When inspecting a Deployment, read multiple fields together:

| Field | Meaning | Interpretation |
|---|---|---|
| `metadata.generation` | Desired version of the resource configuration | Increments when spec changes |
| `status.observedGeneration` | Generation observed by controller | If lower than generation, status may not yet reflect the latest spec |
| `spec.replicas` | Desired replica count | Baseline for overall comparison |
| `status.replicas` | Total Pod replicas managed across ReplicaSets | Can include both old and new Pods |
| `status.updatedReplicas` | Pods belonging to the newest Pod template's ReplicaSet | Shows update progress, but does not mean all are Available |
| `status.readyReplicas` | Pods currently Ready | Point-in-time readiness signal |
| `status.availableReplicas` | Pods continuously Ready for at least `minReadySeconds` | More stable signal for evaluating progress |
| `status.unavailableReplicas` | Pods not yet Available | Read alongside desired replicas and rollout state |

Never look only at `updatedReplicas`. For example, `updatedReplicas` equaling desired count while `availableReplicas` is low can indicate new Pods are still starting, failing readiness, or have not yet cleared `minReadySeconds`.

### 2.3. Pod Lifecycle, Ready, and Available Differ

- **Created/Scheduled:** the Pod object exists and may be assigned to a node; these are not Pod phase values and do not prove containers are running.
- **Running:** the main container has started, though the app may not be ready for traffic yet.
- **Ready:** Pod readiness conditions pass. Services typically use this condition to select endpoints.
- **Available:** Pod has stayed continuously Ready for the Deployment's `minReadySeconds`.

A Pod can be in the `Running` phase with `Ready=False` due to database connection failure, missing config, or failing probes. Even a `Ready` Pod can return wrong business results; external metrics and smoke tests remain necessary.

### 2.4. Progressing and Available Conditions

Deployment status includes conditions explaining progress:

- `Progressing=True` with reasons like `NewReplicaSetCreated`, `FoundNewReplicaSet`, or `NewReplicaSetAvailable` indicates the controller is observing progress or has completed the rollout.
- `Available=True` indicates the Deployment maintains sufficient Available Pods under its conditions.
- `Progressing=False` with reason `ProgressDeadlineExceeded` indicates the Deployment made no progress within `progressDeadlineSeconds`.

`ProgressDeadlineExceeded` is an investigation signal; Kubernetes does not automatically roll back a Deployment simply because of this condition. Operations must decide to pause, roll back, or forward-fix per runbook.

## 3. Controlling Batch Size with RollingUpdate Strategy

### 3.1. maxSurge

`maxSurge` defines the maximum number of Pods allowed above the desired replica count during an update. Values can be integers or percentages.

Example with 8 replicas:

- `maxSurge: 2`: the controller can create up to 2 Pods above desired replicas.
- During the transition, total Pods can reach 10 if resources and other constraints allow.

Surge enables creating new Pods before deleting old ones, but requires extra CPU, memory, IPs, quotas, volume attachments, and node capacity.

### 3.2. maxUnavailable

`maxUnavailable` defines the maximum number of Pods allowed to be unavailable during an update relative to desired replicas.

Example with 8 replicas:

- `maxUnavailable: 1`: the rollout can tolerate up to 1 unavailable Pod under strategy limits.
- `maxUnavailable: 0`: requires keeping the target Available Pod count during replacement; usually requires `maxSurge` greater than 0 to create new Pods first.

`maxUnavailable` does not guarantee at most one failing request. Traffic spikes, readiness issues, overloaded dependencies, node failures, and PodDisruptionBudgets can still affect real outcomes.

### 3.3. Percentages and Rounding

Kubernetes accepts percentages:

- Percentage `maxSurge` rounds up.
- Percentage `maxUnavailable` rounds down.
- Both cannot be set to 0 simultaneously.

Example with 3 replicas and `maxSurge: 25%`, surge rounds up to 1 Pod. With `maxUnavailable: 25%`, unavailable rounds down to 0 Pods.

For low-replica workloads, percentages can yield unexpected rollout steps. Use integers when exact per-step Pod counts must be tightly controlled.

### 3.4. minReadySeconds

`minReadySeconds` is how long a new Pod must remain continuously Ready before being counted as Available. It helps avoid treating a Pod that just passed its readiness probe as immediately stable.

Example:

- Readiness probe succeeds during the first few seconds.
- After 30 seconds under rising load, the application starts throwing errors or loses a dependency connection.
- With a long enough `minReadySeconds`, the rollout gets extra observation time before continuing to scale down old Pods.

This value does not replace metrics or business checks. Pick a duration based on startup time, load characteristics, and error detection latency.

### 3.5. progressDeadlineSeconds

`progressDeadlineSeconds` sets how long the Deployment waits for progress before reporting `ProgressDeadlineExceeded`. It must be large enough to cover:

- Scheduler time to find suitable nodes.
- Image pull and container startup duration.
- Startup/readiness probes.
- `minReadySeconds`.
- ReplicaSet scaling steps and dependency wait times.

Setting it too short triggers false alarms; setting it too long delays detecting stalled rollouts. This field does not automatically stop all Pods or roll back upon expiration.

## 4. Controlled Rolling Update Configuration Example

Example Deployment with 8 replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: production
spec:
  replicas: 8
  minReadySeconds: 20
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 300m
              memory: 384Mi
            limits:
              memory: 768Mi
```

Explanation:

- `maxSurge: 2` permits creating up to 2 Pods above desired replicas during rollout.
- `maxUnavailable: 1` allows at most 1 Pod to be unavailable under strategy limits.
- `minReadySeconds: 20` requires new Pods to stay continuously Ready for 20 seconds before counting as Available.
- `progressDeadlineSeconds: 600` gives the controller up to 10 minutes without progress before marking deadline exceeded.
- `terminationGracePeriodSeconds: 45` gives the application time for shutdown; the app must catch SIGTERM and drain requests properly.

This is an illustrative manifest. Verify quotas, node capacity, probe paths, resource profiles, shutdown durations, and cluster policies before use.

## 5. Tracking Progress with kubectl

### 5.1. Tracking Overall Rollout

Start the rollout via an approved pipeline or operation, then watch it:

```bash
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

This command waits until the rollout finishes or times out. A command timeout only stops client waiting; it does not cancel the rollout or roll back the Deployment.

To stream status continuously:

```bash
kubectl get deployment catalog-api -n production -w
```

Pressing `Ctrl+C` only stops the local terminal watch; it does not stop the Deployment controller or Pods.

### 5.2. Inspecting Old and New ReplicaSets

```bash
kubectl get rs -n production -l app=catalog-api
kubectl describe rs -n production -l app=catalog-api
kubectl get pods -n production -l app=catalog-api -o wide
```

Use a label selector scoped accurately to the workload. Too broad a selector may include Pods from other components. Compare:

- Which ReplicaSet holds the new image/template?
- What are the desired/current/ready replicas of each ReplicaSet?
- How many Pods has the old ReplicaSet scaled down?
- Are new Pods Pending, ContainerCreating, CrashLoopBackOff, or Ready?
- Are Pods skewed onto specific nodes or starved of resources?

### 5.3. Reading Detailed Deployment Info

```bash
kubectl describe deployment catalog-api -n production
kubectl get deployment catalog-api -n production -o yaml
kubectl get events -n production --sort-by=.lastTimestamp
```

In the output, examine:

- Conditions and reasons.
- Events for ReplicaSet scaling, failed scheduling, image pulls, and probe failures.
- Desired/updated/ready/available replicas.
- `observedGeneration` and `generation`.
- Selector, image, resources, probes, and rollout strategy.

Never share raw output if it may contain sensitive data. Filter or redact confidential fields before attaching output to tickets.

### 5.4. Inspecting New Pods

```bash
kubectl get pods -n production -l app=catalog-api
kubectl describe pod <pod-moi> -n production
kubectl logs <pod-moi> -n production --since=10m
kubectl logs <pod-moi> -n production --previous
```

`--previous` is useful when a container has restarted and logs from the prior run are needed. If a Pod has multiple containers, specify the target container with `-c`.

Look for these signs:

- `ImagePullBackOff` or `ErrImagePull`: registry, image, digest, or pull permissions.
- `Pending`: quotas, node capacity, taints/tolerations, affinity, PVCs, or scheduler constraints.
- `CrashLoopBackOff`: application crash, missing config, failing dependency, or wrong command.
- `Readiness probe failed`: app not ready yet, wrong endpoint, or unhealthy dependency.
- `OOMKilled`: memory limit or actual memory consumption.
- Increasing restarts: unstable application or liveness probe.

## 6. Monitoring Health and Business Behavior per Batch

### 6.1. Pod Health Is One Observation Layer

Use all three probes for their intended purposes:

- **Startup probe:** gives slow-starting apps enough time; keeps liveness/readiness from checking prematurely.
- **Readiness probe:** controls whether a Pod receives traffic via the Service.
- **Liveness probe:** detects stuck processes needing a restart.

Readiness should reflect the application's ability to serve requests. If an external dependency suffers a transient glitch, evaluate probe design carefully to avoid marking every Pod NotReady simultaneously when processes can still serve partial traffic.

### 6.2. Health Checks Do Not Replace Business Metrics

At every checkpoint, observe at minimum:

| Group | Metrics | Question |
|---|---|---|
| Availability | Ready/Available replicas, endpoint count | Are enough Pods serving? |
| Error | HTTP 5xx, exceptions, failed requests | Is the new build increasing errors? |
| Latency | p50, p95, p99 | Are requests slower than baseline? |
| Saturation | CPU throttling, memory, OOM, connection pool | Is load exhausting resources? |
| Dependency | Database timeouts, cache errors, queue failures | Is the new build pressuring dependencies? |
| Business | Orders, checkouts, logins, completed jobs | Are critical business flows still accurate? |
| Runtime | Restarts, probe failures, scheduling events | Any instability on new Pods? |

Compare per version across matching time/load windows. Service-wide aggregate error rates can hide failures affecting only new Pods.

### 6.3. Placing Checkpoints per Batch

A useful checkpoint includes:

1. **Count milestone:** created, Ready, and Available new Pods; remaining old Pods.
2. **Time milestone:** observe long enough to catch startup, load, and dependency issues.
3. **Health milestone:** probes, restarts, events, and endpoints.
4. **Business milestone:** error rates, latency, throughput, and business metrics within bounds.
5. **Decision:** CONTINUE, PAUSE, ROLLBACK, or FORWARD FIX; record decision-maker and evidence.

You do not necessarily have to stop the entire workload between Pod groups if policy allows automatic rollout. When a manual gate is required, operators can pause the controller at a checkpoint before resuming.

## 7. Pausing the Rollout

### 7.1. When Should You Pause?

Pause when you need to freeze rollout progression to investigate, such as:

- Error rate or latency climbs sharply after new Pods take traffic.
- New Pods are Ready yet business metrics degrade.
- Repeated OOMKilled events, restarts, or probe failures occur.
- Database connection pools, queue backlogs, or downstream services saturate.
- Some new Pods run fine while others are unstable.
- Schema, feature flags, network policies, or secrets need verification before continuing.
- On-call staff need time to gather evidence and align on a decision.

Pause is a progression control measure. It does not fix bugs automatically, revert traffic to the old version, or undo requests already processed by the new version.

### 7.2. Pause Command

```bash
kubectl rollout pause deployment/catalog-api -n production
```

Confirm the resource is paused:

```bash
kubectl get deployment catalog-api -n production -o yaml
kubectl describe deployment catalog-api -n production
```

Look for `spec.paused: true` in the Deployment. Keep monitoring Pods, ReplicaSets, logs, events, and metrics during the investigation.

### 7.3. What Does Pause Actually Do?

When a Deployment is paused:

- The controller stops advancing the rollout until resumed.
- Running Pods continue running; in-flight requests continue executing.
- Services and load balancers keep routing to existing Ready endpoints.
- Pause does not delete new Pods, shift traffic back to old Pods, or restore replica counts.
- Other actions like scaling replicas may behave separately; do not treat pause as a cluster-wide freeze.
- Pod template edits made while paused are batched; upon resume, the controller rolls out the modified template as a rollout. Only do this when intentionally changing the release candidate.

**Remember:** pausing a Deployment is not pausing traffic. To stop requests from hitting the new version, use appropriate traffic routing/Service/Ingress/service mesh controls and follow a dedicated runbook. To roll back a revision, a paused Deployment must be resumed before executing rollback.

### 7.4. Investigating While Paused

Follow a structured order:

1. Record running revision and image; log the pause timestamp.
2. Inspect Deployment conditions, ReplicaSets, and Pod events.
3. Check new container logs and `--previous` logs.
4. Compare per-version metrics against stable/baseline.
5. Check dependencies, databases, queues, secrets, and networking.
6. Determine whether the issue can be fixed via config/capacity or requires a code rollback.
7. Document data impact and requests already processed by new Pods.
8. Choose CONTINUE, ROLLBACK, or FORWARD FIX.

Do not edit the Pod template ad hoc while paused. Changing images or configs alters the revision applied on resume, obscuring the release candidate under investigation.

## 8. Resuming the Rollout After Verification

### 8.1. Prerequisites Before Resuming

Resume only when:

- The root cause is identified or strong evidence confirms the issue no longer recurs.
- New Pods show stable readiness with no rising restarts.
- Per-version metrics have returned within allowed bounds.
- Dependencies have sufficient capacity with no abnormal backlog or errors.
- Any config changes have been reviewed, documented, and approved.
- An operator is actively watching the remainder of the rollout.
- Rollback/forward-fix remains viable against current data state.

If the root cause is still unknown, do not resume merely because a Pod stayed Ready for a few seconds.

### 8.2. Resume Command

```bash
kubectl rollout resume deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

After resuming, re-verify:

- Does the new ReplicaSet continue scaling up desired/current replicas?
- Does the old ReplicaSet scale down per policy?
- Do updated/ready/available replicas converge toward desired replicas?
- Do events show any new scheduling, probe, or quota errors?
- Do metrics and business outcomes stay stable?

Resume simply allows the controller to proceed. It does not guarantee completion; the original issue may reoccur.

### 8.3. Resuming After Editing the Pod Template

If the team modified the image or Pod template while paused, treat the edited state as a new release candidate:

1. Record changes and rationale.
2. Inspect the manifest/rendered diff.
3. Verify the image digest and configuration.
4. Check compatibility with still-running old Pods.
5. Resume and observe the newly created revision/ReplicaSet.

Never confuse resuming an original rollout with deploying a template edited during pause.

## 9. Practice Example: Pause, Investigate, and Resume

### Scenario

Deployment `catalog-api` has 8 replicas. Version `v2` has updated 3 Pods. Metrics show p95 latency climbing from 180 ms to 620 ms and HTTP 5xx creeping up, while new Pods remain Ready.

### Step 1 — Capture State

```bash
kubectl get deployment catalog-api -n production
kubectl get rs -n production -l app=catalog-api
kubectl get pods -n production -l app=catalog-api -o wide
kubectl rollout history deployment/catalog-api -n production
```

Record old and new ReplicaSet counts, image digests, Ready/Available Pod counts, timestamps, and active dashboards.

### Step 2 — Pause

```bash
kubectl rollout pause deployment/catalog-api -n production
kubectl get deployment catalog-api -n production -o yaml
```

Confirm `spec.paused: true`. Existing Pods continue running and traffic continues routing to Ready endpoints.

### Step 3 — Investigate

```bash
kubectl describe deployment catalog-api -n production
kubectl get events -n production --sort-by=.lastTimestamp
kubectl logs <pod-v2> -n production --since=15m
```

Suppose investigation reveals `v2` issues extra database queries pushing the connection pool near its limit. The team examines queries, pool metrics, DB saturation, and impact across old/new Pods.

### Step 4 — Choose Remediation

- If anomalies stemmed from an independent load spike with clear evidence, you may proceed once dependencies stabilize.
- If pool or query tuning is needed, review the fix, verify it will not overload the database, and update the release candidate in a controlled way.
- If the bug lies in `v2` logic and cannot be safely resolved within the release, roll back per runbook.

Do not increase pool sizes blindly to mask latency; doing so can overwhelm the database further.

### Step 5 — Resume or Roll Back

Once root cause is fixed and metrics stabilize:

```bash
kubectl rollout resume deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

If rolling back instead of continuing, resume the Deployment first and then execute undo:

```bash
kubectl rollout resume deployment/catalog-api -n production
kubectl rollout undo deployment/catalog-api -n production
kubectl rollout status deployment/catalog-api -n production --timeout=10m
```

The `undo` command restores the Pod template from the previous revision. It does not revert migrations, transactions, emails, payments, or messages created by `v2`. Reconcile data and side effects per business runbooks.

## 10. Slow or Stalled Rollouts

### 10.1. Symptom Classification

| Symptom | Possible cause | Where to check first |
|---|---|---|
| New Pod Pending | Insufficient CPU/RAM, quota, nodes, taints, PVCs | Pod events, nodes, quotas |
| ImagePullBackOff | Wrong image/digest, registry auth, networking | Pod events, image pull secrets |
| CrashLoopBackOff | App crash, config, dependency, command | Container logs, previous logs |
| Readiness fail | Wrong endpoint, dependency not ready | Probe config, app logs, dependencies |
| Updated replicas up but Available low | Slow startup, flapping readiness, `minReadySeconds` | Pod conditions, Deployment status |
| New ReplicaSet not scaling up | Deployment paused, selector/template issue, controller has not observed spec | `spec.paused`, generation, conditions |
| Old ReplicaSet not scaling down | New Pods not Available, rollout limits, PDB, or other constraints | Deployment/ReplicaSet status, events |
| ProgressDeadlineExceeded | No progress for too long | Conditions, events, Pod status |

This table guides investigation; it does not imply a symptom has only one possible cause.

### 10.2. ProgressDeadlineExceeded Is Not a Rollback

When `progressDeadlineSeconds` expires, the Deployment controller updates conditions to report stalled progress. The controller does not automatically revert the image to an earlier revision.

Runbooks should require:

1. Pausing if needed to freeze rollout state for investigation.
2. Identifying the Pod/ReplicaSet blocking progress.
3. Assessing traffic and data impact.
4. Choosing fix-and-resume, rollback, or forward-fix.
5. Re-verifying conditions and metrics afterward.

### 10.3. PodDisruptionBudget and Rolling Update

A PodDisruptionBudget (PDB) limits voluntary disruptions via the Eviction API, such as node drains. A PDB does not replace a Deployment's `maxUnavailable` and is not the primary gate for a Rolling Update directly scaling Pod replicas via the Deployment controller.

When a rollout slows down, check PDBs if concurrent node drains or evictions are occurring, but do not assume every stalled rollout is caused by a PDB.

### 10.4. Capacity and Quotas

Rolling Update can demand more resources than steady state. For instance, 8 replicas with `maxSurge: 2` may need room for 10 Pods during transition.

If the cluster lacks capacity:

- New Pods stay Pending and the rollout stalls.
- HPA may scale up replicas, raising resource demand further.
- Node autoscaler takes time or hits cloud quotas.
- Storage attachment, IP addresses, or topology constraints can become bottlenecks.

Remediation must be data-driven: add capacity, trim surge safely, pick a suitable window, or adjust rollout policy after weighing downtime/risk. Never blindly lower `maxUnavailable` or raise `maxSurge` without understanding impact.

## 11. When to Continue, Roll Back, or Forward-Fix?

| Decision | When appropriate | Required actions |
|---|---|---|
| **CONTINUE / RESUME** | Root cause fixed or anomaly explained with evidence; health stable | Resume, watch next batch, record checkpoint |
| **ROLLBACK** | New version causes severe errors, old version compatible with current data, traffic recoverable | Resume if Deployment paused, undo/deploy old revision, reconcile side effects |
| **FORWARD FIX** | Rollback unsafe or migration/data reached backward-incompatible state | Keep rollout controlled, ship compatible fix, verify migration |
| **HOLD / ESCALATE** | Root cause unclear, missing telemetry, or unknown data impact | Keep paused, gather evidence, engage owners, follow incident process |

### 11.1. Inspecting Revisions Before Undo

```bash
kubectl rollout history deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production --revision=2
```

Confirm the target revision carries the exact expected image/config. `revisionHistoryLimit` affects how many old ReplicaSets are retained for rollback; if a revision was pruned, you cannot rely on undoing to it. Store release manifests/digests and know how to redeploy old artifacts directly.

### 11.2. Application and Data Rollback

Before running undo, answer:

- What data/schemas did the new version write?
- Can old Pods read that data?
- Are new messages compatible with old consumers?
- Were external side effects like emails, payments, or webhooks triggered?
- Is reconciliation, replay, compensation, or forward migration needed?
- Who is accountable for confirming business operations returned to normal?

Rolling back a Pod template is not equivalent to rolling back the entire system. For schema changes, prefer phased compatible migrations such as expand, migrate, contract.

## 12. Organizing Checkpoints and Decision Authority

A batch-based workflow should predefine:

| Role | Responsibility |
|---|---|
| Release operator | Monitors rollout, logs Pod counts, and runs pause/resume per runbook |
| Service owner | Evaluates app bugs, compatibility, and business metrics |
| Platform/SRE | Checks cluster capacity, scheduling, networking, and health |
| Data owner | Verifies migrations, backups, consistency, and data rollback feasibility |
| Incident commander / approver | Decides to proceed, roll back, or hold when risk exceeds threshold |

Not every system needs five separate individuals. One person can wear multiple hats, provided decision rights and accountability remain clear.

### 12.1. Checkpoint Template

```text
Release:
Deployment:
Namespace:
Revision:
Image digest:
Checkpoint timestamp:
On-call operator:

Desired replicas:
New ReplicaSet: desired / current / ready
Old ReplicaSet: desired / current / ready
Pods Ready:
Pods Available:
Pod restarts / probe failures:

HTTP error rate:
Latency p95 / p99:
CPU / memory:
Dependency health:
Business metrics:
Queue / database signals:

Deviations or anomalies:
Known impact:
Action: CONTINUE / PAUSE / ROLLBACK / FORWARD FIX
Reason and evidence:
Approver:
Next review time:
```

### 12.2. Sample Criteria to Advance to the Next Batch

Predefined conditions might include:

- New Pods are Ready and Available per `minReadySeconds`.
- Available replicas remain at or above the defined floor.
- No abnormal rise in restarts or probe failures.
- Error rate and latency stay within SLO/thresholds versus baseline.
- Dependencies retain sufficient headroom.
- Business metrics show no data errors or unwanted side effects.
- Dashboards and alerts remain operational.
- Operator confirms it is safe to proceed.

Exact numeric thresholds must derive from the service's SLOs and profile. An example like "5xx under 1% for 5 minutes" is purely illustrative, not a universal standard.

## 13. Differences Between Deployment Rolling Update and Progressive Delivery

Kubernetes Deployment RollingUpdate manages old/new Pod counts via replicas and rollout strategy. It does not natively provide:

- Exact request-percentage traffic splitting.
- Canary analysis driven by business metrics.
- Automated approval gates after each traffic increment.
- Automatic rollback based on custom metrics.
- Coordinated orchestration across multiple services or database migrations per release.

When those capabilities are needed, use pipelines with approval gates, service mesh/Ingress traffic splitting, or progressive delivery controllers such as Argo Rollouts or Flagger. Evaluate the specific platform tooling and routing mechanisms in use.

**Key distinctions:**

- `maxSurge`/`maxUnavailable`: control Pod counts during a Rolling Update.
- `pause`/`resume`: control when the Deployment advances progression.
- Canary traffic weight: controls the share of traffic hitting the new version.
- Rollback: restores a revision/route or executes a defined recovery procedure.

These four controls are related but not interchangeable.

## 14. Common Operational Mistakes

1. **Looking only at `updatedReplicas`.** New Pods may be created yet not Available; read Ready, Available, conditions, and metrics too.
2. **Confusing `rollout status` timeout with canceling a rollout.** Timeout only ends the watch command; pause/rollback requires a separate decision.
3. **Pressing Ctrl+C on watch and thinking the rollout stopped.** Ctrl+C only stops the client watch.
4. **Pausing and expecting traffic to return to the old version.** New Pods still take traffic if Ready; traffic routing or rollback is required separately.
5. **Editing the Pod template while paused without tracking revisions.** Resuming can deploy the edited template rather than the original candidate.
6. **Resuming just because Pods turned Ready.** Health, business metrics, dependencies, and proof the root cause is fixed are needed.
7. **Assuming `ProgressDeadlineExceeded` rolls back automatically.** It is only a progress condition; operations must act.
8. **Using PDB instead of Deployment strategy.** PDB primarily guards voluntary evictions; rollouts need proper `maxSurge`, `maxUnavailable`, and readiness.
9. **Running undo without checking data.** Old revisions may fail to read schemas/messages written by the new version.
10. **Skipping checkpoint logs.** The next responder will not know how many Pods shifted, which revision is running, or why it paused.

## 15. Self-Check Questions

**Question 1.** A Deployment has 8 replicas, `maxSurge: 2`, `maxUnavailable: 1`. What do these two parameters control?

*Suggested answer:* `maxSurge` allows up to 2 Pods above desired replicas; `maxUnavailable` allows up to 1 Pod unavailable under strategy limits during updates. They govern Pod replacement cadence, not request ratios directly.

**Question 2.** `updatedReplicas` equals 8 while `availableReplicas` is only 5. Can you conclude the rollout is finished?

*Suggested answer:* No. Eight Pods from the new template exist/count as updated, yet only five are Available. Inspect readiness, `minReadySeconds`, events, and Deployment conditions.

**Question 3.** Running `kubectl rollout status ... --timeout=5m` times out. Does the rollout stop automatically?

*Suggested answer:* No. Timeout only terminates client waiting. The Deployment controller continues reconciling unless explicit control actions or other conditions intervene.

**Question 4.** After `kubectl rollout pause`, does traffic automatically revert to old Pods?

*Suggested answer:* No. Pause freezes rollout progression; existing Pods stay running and the Service still selects Ready endpoints. Changing traffic or rolling back requires separate actions.

**Question 5.** When should you resume after a pause?

*Suggested answer:* When the root cause is understood and resolved, Pod health is stable, business metrics and dependencies meet thresholds, configurations are reviewed, and someone is monitoring the next batch.

**Question 6.** The Deployment reports `ProgressDeadlineExceeded`. Does Kubernetes undo the revision automatically?

*Suggested answer:* No. The condition reports that the rollout failed to progress within the configured time. Operations must investigate and choose resume, rollback, or forward-fix.

**Question 7.** Why should you avoid editing the image casually while a Deployment is paused?

*Suggested answer:* Changes to the Pod template while paused are batched into the configuration applied upon resume, which can create a new revision and alter the release candidate being investigated.

## Conclusion

Tracking a Rolling Update requires combining **Deployment/ReplicaSet/Pod status**, readiness and availability, events, logs, capacity, and business metrics. `maxSurge`, `maxUnavailable`, and `minReadySeconds` shape rollout pacing; checkpoints enable evidence-based evaluation of each batch.

When anomalies appear, pause to hold progression under control, investigate root causes, and evaluate blast radius. Resume only when safety conditions are verified; otherwise choose rollback or forward-fix based on application and data compatibility. Always remember: pause does not shift traffic, timeouts do not cancel rollouts, and undoing an image does not undo data side effects.
