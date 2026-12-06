# Coordinating Rolling Update with Autoscaling

> **Chapter:** Rolling Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk; practicing traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud platforms.

Rolling Update replaces old-version Pods in batches. A Horizontal Pod Autoscaler (HPA) can simultaneously adjust a Deployment's replica count as load rises or falls. These two controllers coordinate through the desired replica count: HPA determines how much scale is needed, while the Deployment controller distributes Pods between old and new ReplicaSets as the rollout progresses.

This coordination lets a service ship a new version while responding to real traffic. However, budgeting resources only for the initial replica count can cause rollouts to exceed capacity; if HPA scales down too aggressively, serving Pod counts can drop before the new version stabilizes. A safe release must budget for both **autoscaling-requested replicas** and **surge Pods created by Rolling Update**.

After this lesson, learners can:

- Explain the roles of the Deployment controller, ReplicaSet, HPA, and Cluster Autoscaler.
- Configure `maxSurge`, `maxUnavailable`, HPA, and resource requests to match load.
- Estimate peak Pod counts and resource demand when HPA scales during a rollout.
- Control scale-up, scale-down, metrics, and stabilization windows for new Pods.
- Detect rollouts blocked by capacity, readiness, quotas, or metrics.
- Observe progress, pause rollouts, and roll back while autoscaling remains active.

## 1. How Do the Controllers Coordinate?

### 1.1. Deployment and ReplicaSet

A Deployment manages revision history and the application's desired state. When the image or Pod template changes, the Deployment creates a new ReplicaSet. During Rolling Update, the controller scales up the new ReplicaSet and scales down the old ReplicaSet according to `maxSurge` and `maxUnavailable`.

`spec.replicas` is the current total desired replica count. Without an autoscaler, an operator or configuration tool sets this value. During a rollout, the Deployment controller maintains total Pods toward the target while shifting them from the old ReplicaSet to the new one.

### 1.2. Horizontal Pod Autoscaler

HPA watches workload metrics and updates desired replicas via the Deployment's scale subresource. For example, if average CPU exceeds the target, HPA increases `spec.replicas`; when load drops steadily, HPA scales down toward `minReplicas`.

For percentage-based CPU utilization metrics, Kubernetes compares average CPU usage against Pod **CPU requests**. Therefore, containers must declare `resources.requests.cpu`; without required requests, utilization cannot be calculated properly for that metric and HPA cannot scale as intended.

HPA does not replace Rolling Update. HPA adjusts Deployment scale; the Deployment controller continues orchestrating old and new ReplicaSets. During a rollout, HPA can scale replicas up or down, so actual Pod counts can change even when operators make no manifest edits.

### 1.3. Cluster Autoscaler and Node Capacity

HPA creates Pod demand. If new Pods cannot schedule because nodes lack CPU, memory, IPs, or quotas, they remain `Pending`. Cluster Autoscaler can provision nodes upon detecting unschedulable Pods in matching node groups, yet node provisioning takes time and can hit cloud quotas or limits.

Distinguish three concepts:

- **Pod autoscaling:** adjusts workload replica counts, usually via HPA or KEDA.
- **Node autoscaling:** adds/removes nodes to supply Pod capacity, via Cluster Autoscaler or equivalents.
- **Rollout surge:** temporary Pods above desired replicas created to replace versions while preserving configured availability.

HPA can request Pods faster than new nodes become ready. Without headroom, rollouts can slow down or stall even when metrics trigger scale-up.

## 2. Understanding `maxSurge` and `maxUnavailable` Before Enabling Autoscaling

These two parameters govern Pod replacement during Rolling Update:

| Parameter | Meaning | Trade-off |
|---|---|---|
| `maxSurge` | Extra Pods allowed above desired replicas during rollout | Higher surge gets new Pods ready before removing old ones, but demands more capacity |
| `maxUnavailable` | Max Pods allowed unavailable relative to desired replicas during rollout | Higher values cut surge demand, yet reduce active serving endpoints |

Values can be integers or percentages. For percentages:

- `maxSurge` rounds up.
- `maxUnavailable` rounds down.
- Both cannot be set to 0; at least one must allow replacement to advance.

Example Deployment with 6 replicas:

| Configuration | Effective `maxSurge` | Effective `maxUnavailable` | Possible total Pods during rollout |
|---|---:|---:|---:|
| `maxSurge: 25%`, `maxUnavailable: 0` | 2 | 0 | Up to ~8 under surge budget |
| `maxSurge: 1`, `maxUnavailable: 25%` | 1 | 1 | Up to ~7; can drop to 5 available Pods under unavailable budget |
| `maxSurge: 0`, `maxUnavailable: 1` | 0 | 1 | Delete-one-old then create-one-new style; accepts capacity dip |

These are rollout orchestration limits, not guarantees that the application always maintains an exact number of healthy endpoints. Node failures, failing readiness, overloaded dependencies, or application errors can still cause disruptions.

`maxUnavailable: 0` is often appropriate when available Pods must be preserved during rollout and the cluster has surge capacity. If new Pods lack scheduling space, the controller cannot remove old Pods at the desired pace and the rollout can stall.

## 3. Autoscaling Changes Scale Mid-Rollout

### 3.1. When Load Increases

Suppose a Deployment has 8 replicas and starts a Rolling Update. Traffic spikes push CPU over target, so HPA raises desired replicas to 12. The Deployment controller must adjust total Pods to the new scale while continuing version replacement. With `maxSurge: 25%`, surge at 12 replicas allows up to 3 extra Pods under percentage math.

Capacity budgets must therefore reflect the replicas HPA can request, not just the initial `replicas`. If HPA has `maxReplicas: 30` and rollout uses `maxSurge: 25%`, account for roughly 38 Pods during surge at peak scale (30 desired replicas plus up to 8 surge Pods), excluding system resources and sidecars.

### 3.2. When Load Decreases

After a load spike, CPU may drop while the rollout is still underway, prompting HPA to reduce desired replicas. Scaling down too early shrinks Pod counts before the new version has had enough time to serve stably or collect sufficient metric samples.

Dampen oscillations using `behavior.scaleDown.stabilizationWindowSeconds` and scale-down rate limits. The stabilization window retains higher replica recommendations for the configured period before scaling down. This slows scale-down rather than locking autoscaling throughout a release.

For critical releases, teams may temporarily raise `minReplicas` or tune scale-down policies per approved operational procedures. Once rollout completes and metrics stabilize, restore normal policies. Document temporary overrides so they are not forgotten.

### 3.3. When Metrics Reflect Two Versions

During a rollout, a Deployment's HPA typically observes all Pods of that workload, spanning both old and new ReplicaSets. If the two versions differ in CPU, memory, or request cost, average metrics can mask differences between them.

For example, `v2` consumes more CPU than `v1` due to added encryption. Deployment-wide average CPU rises and HPA scales out—a valid response to protect latency, though it may raise database load or cost. Conversely, if `v2` deadlocks and consumes little CPU, average CPU can hide functional failure.

During releases, split dashboards by `version` or ReplicaSet to track errors, latency, and business metrics per version. HPA acts on workload scaling metrics; release gates need release-level metrics to decide whether to proceed or roll back.

## 4. Calculating Capacity for Autoscaling Plus Surge

### 4.1. Estimation Formulas

Let:

- (N): current desired replicas set by HPA or configuration.
- (S): effective `maxSurge` after Kubernetes rounding rules.
- (R_c): CPU request per Pod.
- (R_m): memory request per Pod.

Estimated schedulable Pods during surge:

\[
N_{peak} \approx N + S
\]

Peak requested resources:

\[
CPU_{peak} \approx N_{peak} \times R_c
\]

\[
Memory_{peak} \approx N_{peak} \times R_m
\]

This calculates the budget for a simple workload. For real capacity planning, add sidecars, init containers, DaemonSets, Pod overhead, topology constraints, system reservations, and co-located workloads. With multi-container Pods, sum container requests per Kubernetes scheduling rules.

`N + S` estimates active desired and surge Pods managed by the rollout controller. Terminating old Pods can keep running during `terminationGracePeriodSeconds` and consume resources after replacement Pods are created. When shutdowns take long, add this overlapping resource demand to the real budget; `maxSurge` is not an absolute cap on concurrently executing processes consuming CPU/memory.

### 4.2. Calculation Example

An API uses HPA `minReplicas: 6`, `maxReplicas: 30`; `maxSurge: 25%`, `maxUnavailable: 0`. Each Pod requests 250m CPU and 512 MiB memory.

When HPA requests 12 replicas:

| Component | Calculation | Result |
|---|---|---:|
| Desired replicas | (N=12) | 12 Pods |
| Surge | (ceil(12 \times 25\%)) | 3 Pods |
| Estimated peak Pods | (12+3) | 15 Pods |
| CPU requests | (15 \times 250m) | 3.75 vCPU |
| Memory requests | (15 \times 512\ MiB) | 7,680 MiB (7.5 GiB) |

At HPA's maximum of 30 replicas:

| Component | Calculation | Result |
|---|---|---:|
| Desired replicas | (N=30) | 30 Pods |
| Surge | (ceil(30 \times 25\%)) | 8 Pods |
| Estimated peak Pods | (30+8) | 38 Pods |
| CPU requests | (38 \times 250m) | 9.5 vCPU |
| Memory requests | (38 \times 512\ MiB) | 19,456 MiB (19 GiB) |

The cluster needs enough allocatable capacity to schedule Pods by requests plus headroom for system and other workloads. Provisioning capacity only for 30 Pods can leave 8 surge Pods Pending and stall the rollout.

### 4.3. Dependency Capacity Must Also Scale

Adding Pods increases more than app CPU and memory. It also increases:

- Database connections and connection pools.
- Concurrent requests to caches, search services, or upstream APIs.
- Consumer counts and concurrency for queue workers.
- Pod IPs, load balancer targets, and network limits.
- Per-instance logging, tracing, metric, and licensing costs.

For instance, if each Pod opens up to 20 DB connections, 38 Pods can demand up to 760 connections—before counting workers and other services. If the database only supports 400 connections, scaling out under load can overwhelm the dependency. Cap pool sizes within system-wide budgets, use connection proxies/pooling where appropriate, and watch saturation before raising replica limits.

## 5. Sample Deployment and HPA Configuration

The example below illustrates a stateless API. Replace image, namespace, resource requests, probes, and CPU targets using real measurements.

### 5.1. Rolling Update Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
  namespace: prod
spec:
  # HPA will manage replicas via the scale subresource.
  # In HPA-managed systems, avoid syncing a hardcoded replicas field.
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 25%
      maxUnavailable: 0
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
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

When using HPA, let HPA manage replica counts and avoid declaring a static `spec.replicas` value that deployment tools overwrite on every apply. With GitOps or Helm, configure diff-ignoring on `replicas` or use the tool's supported HPA integration.

### 5.2. HPA autoscaling/v2

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: catalog-api
  namespace: prod
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: catalog-api
  minReplicas: 6
  maxReplicas: 30
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 0
      selectPolicy: Max
      policies:
        - type: Percent
          value: 100
          periodSeconds: 60
        - type: Pods
          value: 4
          periodSeconds: 60
    scaleDown:
      stabilizationWindowSeconds: 300
      selectPolicy: Min
      policies:
        - type: Percent
          value: 25
          periodSeconds: 60
        - type: Pods
          value: 2
          periodSeconds: 60
```

This HPA keeps at least 6 Pods, scales up to 30, and targets 65% average CPU utilization against CPU requests. Scale-up is allowed to react faster than scale-down; scale-down waits 5 minutes and is rate-limited to avoid shrinking replicas immediately after a brief spike.

These values are examples only. If CPU does not reflect load well, use custom/external metrics such as request rate, queue depth, or pending jobs via an appropriate adapter. For queue-based workloads, KEDA is commonly used to feed queue events and metrics to HPA.

## 6. Release Workflow with Active HPA

### 6.1. Before Rollout

1. Confirm HPA has valid metrics (not `<unknown>`) and current replicas are within expectations.
2. Verify `minReplicas`, `maxReplicas`, scale behavior, and quota limits.
3. Calculate capacity for `maxReplicas + maxSurge` or an agreed release cap.
4. Confirm Cluster Autoscaler has matching node groups, cloud quota, and acceptable node provisioning times.
5. Verify CPU/memory requests, startup/readiness probes, startup duration, and graceful shutdown.
6. Confirm old and new versions are compatible across shared schemas, APIs, events, and data.
7. Record baseline per-version metrics and dependency metrics (DB connections, queue lag, latency).

### 6.2. During Rollout

1. Monitor HPA desired replicas, total Pods, Ready/Available Pods, and Pending Pods.
2. Watch the new ReplicaSet scaling up and old ReplicaSet scaling down.
3. If load rises, verify HPA scale-up has matching capacity; if Pods stay Pending, inspect scheduling events and Cluster Autoscaler.
4. If load drops, watch scale-down policy and stabilization window; prevent shrinking capacity too fast before release gates pass.
5. Compare technical and business metrics across old and new versions; do not rely solely on Deployment-wide average CPU.
6. Advance only when new Pods are Ready/Available, errors and latency stay within bounds, dependencies have headroom, and sample counts suffice.

### 6.3. After Rollout

- Confirm the Deployment finishes and the old ReplicaSet scales to 0 as planned.
- Continue monitoring metrics once 100% of traffic hits the new version.
- Confirm HPA operates normally and replica count matches load.
- Inspect queue backlogs, DB connections, error rates, latency, and business outcomes.
- Remove temporary capacity or restore `minReplicas`/policies after the observation window closes.

## 7. Observing and Handling Anomalies

These commands inspect HPA, Deployment, ReplicaSet, Pod status, and scheduling events:

```bash
kubectl -n prod get hpa catalog-api -w
kubectl -n prod describe hpa catalog-api
kubectl -n prod get deployment catalog-api -w
kubectl -n prod get rs -l app=catalog-api
kubectl -n prod get pods -l app=catalog-api -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod rollout status deployment/catalog-api --timeout=10m
kubectl -n prod rollout history deployment/catalog-api
```

| Symptom | Common cause | Inspection and remediation |
|---|---|---|
| HPA shows `<unknown>` | Metrics Server/adapter error, missing requests, or unreachable metric | `describe hpa`, inspect metrics API, resource requests, and adapter |
| HPA scales up but Pods Pending | Nodes lack CPU/memory, quotas, IPs, or constraints fail | `describe pod`, events, Cluster Autoscaler, and cloud quotas; add capacity or adjust limits |
| Rollout stalls on new version | Readiness failing, image pull error, missing surge capacity, or unschedulable Pods | Inspect Pod events, logs, probes, and ReplicaSets; never delete old Pods without serving capacity |
| CPU spikes during rollout | `v2` uses more CPU, cold start, cache warm-up, or real traffic jump | Analyze per-version metrics, check throttling and dependencies; tune scale target with evidence |
| HPA oscillates up/down | Noisy metrics, missing stabilization, or bad threshold | Tune `behavior`, observation window, and metrics; verify baseline |
| New Pods Ready but business errors rise | Readiness only confirms traffic readiness, not business accuracy | Pause rollout, inspect business metrics, route traffic to stable, and roll back if needed |
| Database overloaded after scale-out | Connection pools/concurrency grow with Pod count | Cap pools, limit concurrency, use proper proxies, and set max replicas to match DB capacity |
| Rollout reports `ProgressDeadlineExceeded` | Deployment made no progress within `progressDeadlineSeconds` | Investigate root cause; pause/roll back per runbook. This condition does not auto-rollback |

### 7.1. Avoid These Misconceptions

- **HPA does not guarantee node capacity.** HPA can raise desired replicas while Pods sit Pending.
- **`maxSurge` is not a cluster-wide Pod cap.** It bounds rollout surge relative to current desired replicas; HPA and other workloads can still raise total resource demand.
- **PDB does not replace `maxUnavailable`.** PodDisruptionBudget primarily protects against voluntary evictions via the Eviction API, such as node drains. It does not control Deployment rollout progression; use `maxSurge`/`maxUnavailable` to govern Rolling Update.
- **Readiness is not an end-to-end business check.** Ready Pods can still return wrong results or overload dependencies.
- **Scaling out does not automatically cut risk.** More Pods increase concurrency and pressure on databases or queues.

## 8. Rolling Back While HPA Adjusts Replicas

If the new version introduces errors, first stop the rollout from increasing exposure. Per runbook, roll back the Deployment:

```bash
kubectl -n prod rollout undo deployment/catalog-api
kubectl -n prod rollout status deployment/catalog-api --timeout=10m
```

HPA may continue adjusting replicas during rollback. That is usually desirable to maintain load-matched capacity, yet needs supervision if metrics are skewed by the faulty version. Operations must:

1. Confirm the prior revision runs safely against current data and config.
2. Revert the workload to the stable version; watch old/new ReplicaSets and Ready Pods.
3. Keep `minReplicas` high enough to serve load during rollback and warm-up.
4. Watch HPA metrics so faulty or missing metrics do not trigger bad scaling decisions.
5. Reconcile requests, transactions, and messages processed by the new version.
6. Restore standard autoscaling policies only after the service and dependencies stabilize.

If HPA metrics are unreliable or scale-down risks capacity loss during rollback, authorized staff may temporarily adjust policies or replicas per approved runbook. Document changes and restore configuration post-incident. Never delete HPA casually, as doing so can freeze the workload at an unintended scale.

Application rollback does not automatically undo schema migrations, emitted messages, or side effects. If new data is incompatible with the old version, execute data repair, compensation, or forward-fix per prepared plans.

## 9. Practice Exercise: Coordinating HPA and Rolling Update

Run this in staging with simulated load, never in production. Use two distinguishable image versions and a test endpoint exposing per-version metrics.

1. **Establish baseline.** Create Deployment `v1` with resource requests, readiness/startup probes, and Service. Measure CPU, memory, latency, request rate, and DB connections.
2. **Enable HPA.** Configure min/max replicas and CPU target; generate load to confirm HPA scales up and drop load to observe scale-down.
3. **Calculate surge.** Pick `maxSurge`/`maxUnavailable`; compute peak Pods at min, normal load, and `maxReplicas`. Compare against allocatable capacity and quotas.
4. **Test node autoscaling.** Create a capacity-constrained staging scenario; observe Pending Pods, events, and time for Cluster Autoscaler to add nodes.
5. **Start `v2` rollout.** Hold steady load; monitor ReplicaSets, Ready Pods, HPA desired replicas, and actual Pod counts.
6. **Spike load mid-rollout.** Inject a controlled spike; verify HPA increases replicas while rollout preserves policy availability.
7. **Drop load mid-rollout.** Lower traffic and observe scale-down stabilization; verify rollout reaches enough Ready new Pods before shrinking.
8. **Inject controlled fault.** Have `v2` increase latency or return errors on a lab endpoint; monitor per-version metrics, pause rollout, and roll back.
9. **Check dependencies.** Monitor connection pools, DB saturation, queue lag, and concurrency limits as Pods grow.
10. **Report.** Compare downtime, peak Pods, CPU/memory requests, scale time, rollout duration, errors, and rollback time.

Recording table:

| Metric | Value |
|---|---|
| HPA min / max replicas | … |
| CPU target and per-Pod CPU request | … |
| `maxSurge` / `maxUnavailable` | … |
| Highest desired replicas during rollout | … |
| Actual peak Pods and Pending Pods | … |
| Peak CPU/memory requests | … |
| Time from HPA scale-up to Pod Ready | … |
| Total rollout duration | … |
| p95 latency and error rate per version | … |
| Peak DB connections / queue lag | … |
| Detection and rollback duration | … |
| Number of scale-up/down events during release | … |

**Completion criteria:** learners calculate capacity using HPA `maxReplicas` plus surge; explain each controller's role; demonstrate HPA and Deployment preserve configured availability in lab scenarios; distinguish per-version and dependency metrics; and execute rollback while HPA continues managing scale.

## 10. Pre-Production Checklist

- [ ] HPA metrics work and resource requests are properly configured.
- [ ] `minReplicas` satisfies minimum service capacity.
- [ ] `maxReplicas` is bounded by application and dependency limits.
- [ ] `maxSurge` and `maxUnavailable` align with SLOs and capacity.
- [ ] Peak Pods calculated at HPA `maxReplicas` plus surge.
- [ ] Node Autoscaler, quotas, IPs, and node provisioning times cover expected demand.
- [ ] Startup/readiness/liveness probes and graceful shutdown configured properly.
- [ ] Scale-down stabilization prevents premature capacity shrinkage during releases.
- [ ] Dashboards separate versions and include business metrics.
- [ ] Databases, caches, queues, and upstreams withstand added concurrency.
- [ ] Configuration management tools do not overwrite HPA-managed replicas.
- [ ] Stop thresholds, on-call owners, rollback runbooks, and data handling defined.
- [ ] HPA scaling during rollout and rollback has been rehearsed.

**Coordination principle:** HPA decides how many replicas load requires; the Deployment controller decides how to shift those replicas between old and new versions; Cluster Autoscaler supplies nodes when needed. For stable Rolling Updates, budget capacity for both HPA-requested scale and rollout surge, control scale-down, and monitor each version independently throughout the release.
