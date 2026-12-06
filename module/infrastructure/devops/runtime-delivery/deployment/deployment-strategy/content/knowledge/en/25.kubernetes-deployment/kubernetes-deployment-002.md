# Understanding maxSurge, maxUnavailable, and Real Pod Allocation Capacity

> **Chapter:** Kubernetes Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level; practicing traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

When a Kubernetes Deployment uses the `RollingUpdate` strategy, the two parameters `maxSurge` and `maxUnavailable` determine how many additional new Pods the controller is allowed to create and how many ready Pods may temporarily be missing while replacing versions. These two values establish a rollout budget: `maxSurge` prioritizes maintaining capacity by allowing extra Pods to run; `maxUnavailable` allows temporary capacity reduction to save resources or replace Pods roughly one-for-one.

Configured values do not guarantee the cluster can actually allocate that exact number of Pods. The scheduler still has to find nodes with sufficient CPU/memory requests, satisfy affinity/taint/topology rules, and have available quota, volumes, IPs, and admission clearances. New Pods may remain Pending; old Pods may still be Terminating; readiness and `minReadySeconds` may keep Pods from counting as Available. Therefore, you must calculate both the rollout budget and real allocation capacity.

After this lesson, learners can:

- Explain `maxSurge` and `maxUnavailable` in Deployment RollingUpdate.
- Calculate effective values when using integers or percentages.
- Predict the number of new Pods, old Pods, Available Pods, and required resources during a rollout.
- Understand why visible Pod counts can exceed `replicas + maxSurge` while old Pods are Terminating.
- Evaluate the impact of readiness, startup probes, `minReadySeconds`, and termination grace periods.
- Detect rollouts stuck due to insufficient capacity, quota, scheduling constraints, or volumes.
- Choose parameters based on availability, resource, and release duration requirements.
- Monitor rollouts and adjust safely on Kubernetes.

## 1. RollingUpdate in Kubernetes Deployment

Deployment manages ReplicaSets to maintain the desired number of Pods. When the Pod template changes, the Deployment controller creates a new ReplicaSet and scales replicas up/down between the new and old ReplicaSets until the new version reaches the desired count.

Under `spec.strategy.type: RollingUpdate`, the controller uses two parameters:

- `maxSurge`: the number of Pods allowed to exceed the desired replica count during a rollout.
- `maxUnavailable`: the maximum number of Pods that can be in a non-Available state relative to the desired replica count during a rollout.

These two parameters control rollout pace and temporary capacity levels. They do not guarantee new Pods will schedule, do not automatically fix application bugs, and do not automatically roll back when a rollout fails.

### 1.1. `maxSurge` Is the Extra Pod Budget

Suppose a Deployment desires 10 replicas. If `maxSurge: 3`, the controller may create up to 3 Pods beyond the 10 replicas during version replacement, targeting a maximum of 13 non-Terminating Pods under the normal surge limit.

Surge allows new Pods to be created and health-checked before scaling down old Pods. In return, the cluster must have resources to run those additional Pods.

### 1.2. `maxUnavailable` Is the Allowed Capacity Deficit Budget

With 10 replicas and `maxUnavailable: 2`, a rollout may temporarily maintain a minimum of 8 Available Pods due to the rollout process itself, assuming the remaining Pods are healthy with no unexpected failures.

This setting lets the controller scale down old Pods before new Pods have completely replaced them, reducing the need for spare compute capacity. In return, serving capacity may dip during the rollout.

### 1.3. How the Two Parameters Work Together

| Configuration | Expected behavior | Trade-off |
|---|---|---|
| `maxSurge > 0`, `maxUnavailable: 0` | Creates new Pods first, only scales down old Pods once new Pods are Available | Preserves capacity better, but requires surge resources |
| `maxSurge: 0`, `maxUnavailable > 0` | Scales down old Pods first, then creates new Pods within the unavailable budget | Needs less spare capacity, but capacity temporarily drops |
| Both greater than 0 | Can both create new Pods and remove old Pods incrementally | Balances rollout time, capacity, and resources |

At least one of the two parameters must allow progress. You cannot set both `maxSurge: 0` and `maxUnavailable: 0` for a valid RollingUpdate because the controller would neither be able to create extra Pods nor scale down old Pods.

## 2. Calculating Effective Values

Both parameters accept integers or string percentages. When percentages are used, Kubernetes computes them against the Deployment's desired replica count:

- `maxSurge` rounds **up**.
- `maxUnavailable` rounds **down**.

Given desired replicas \(D\), surge percentage \(p_s\), and unavailable percentage \(p_u\):

\[
S = \lceil D \times p_s \rceil
\]

\[
U = \lfloor D \times p_u \rfloor
\]

Where \(S\) is the effective surge Pod count and \(U\) is the effective unavailable Pod count. If a field is specified as an integer, that value is used directly.

### 2.1. Example with the 25% Default

Kubernetes Deployment defaults to `maxSurge: 25%` and `maxUnavailable: 25%` when neither field is specified in RollingUpdate. The rounding rules yield different outcomes on small workloads:

| Desired replicas \(D\) | 25% Surge (rounded up) | 25% Unavailable (rounded down) | Max non-Terminating Pods under surge budget | Minimum Available per rollout budget* |
|---:|---:|---:|---:|---:|
| 1 | 1 | 0 | 2 | 1 |
| 2 | 1 | 0 | 3 | 2 |
| 3 | 1 | 0 | 4 | 3 |
| 4 | 1 | 1 | 5 | 3 |
| 5 | 2 | 1 | 7 | 4 |
| 7 | 2 | 1 | 9 | 6 |
| 10 | 3 | 2 | 13 | 8 |
| 20 | 5 | 5 | 25 | 15 |

*Minimum Available is the budget target permitted by the rollout when remaining Pods operate normally; node, dependency, probe, or application failures can push the actual count lower.

### 2.2. Why Small Replica Counts Produce Counterintuitive Results

With 3 replicas, 25% of 3 is 0.75. Surge rounds up to 1, while unavailable rounds down to 0. Hence, the default allows creating one extra Pod and prevents the rollout from proactively reducing the number of Available Pods.

With 4 replicas, 25% is exactly 1. The controller can use one surge Pod and one unavailable Pod. Do not assume "25%" always yields the same Pod behavior across all workloads; compute it against actual desired replicas.

### 2.3. Integer vs. Percentage Values

Example:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 2
    maxUnavailable: 1
```

Those two integers correspond to at most 2 surge Pods and 1 unavailable Pod regardless of whether desired replicas is 5 or 20. If you want parameters to scale with workload size, use percentages:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 30%
    maxUnavailable: 10%
```

With 7 replicas, the percentage config above gives \(S=\lceil2.1\rceil=3\), \(U=\lfloor0.7\rfloor=0\). With 10 replicas, \(S=3\), \(U=1\). Check effective values before releasing, especially for workloads with few replicas.

## 3. Pod Budget Model During Rollout

For initial estimation, let:

- \(D\): desired replicas.
- \(S\): effective `maxSurge`.
- \(U\): effective `maxUnavailable`.
- \(A_{min}\): minimum Available Pods permitted by the rollout budget.
- \(P_{peak}\): maximum non-Terminating Pods permitted by surge.

Baseline estimates:

\[
P_{peak} \approx D + S
\]

\[
A_{min} \approx D - U
\]

These are rollout planning bounds, not guarantees that the scheduler will place all Pods. Actual Pod counts still depend on ReplicaSet progress, readiness, scheduling failures, scale events, and Terminating Pods.

### 3.1. Example: 7 Replicas, Default 25%

With \(D=7\):

- \(S=\lceil7\times0.25\rceil=2\).
- \(U=\lfloor7\times0.25\rfloor=1\).
- Surge ceiling per calculation: \(7+2=9\) non-Terminating Pods.
- Minimum Available permitted by rollout: \(7-1=6\).

A rollout progression might create two new Pods, wait for them to become Ready/Available, and then scale down old Pods within limits. The controller does not necessarily execute a single fixed sequence like "create 2 then delete 1"; exact steps depend on ReplicaSet states and Available counts.

### 3.2. Example: Prioritizing Zero Capacity Loss

With 10 replicas, choosing `maxSurge: 3`, `maxUnavailable: 0`:

- The controller may have up to 13 non-Terminating Pods under the surge budget.
- The rollout does not proactively reduce Available Pods below 10 due to the unavailable budget.
- If the 3 new Pods are Pending or not Ready, old Pods must still be kept to maintain capacity.
- If the cluster only has resources for exactly 10 Pods, the rollout can wait indefinitely because there is no room to run new Pods.

This configuration fits when preserving capacity is critical and the cluster has reserved surge resources.

### 3.3. Example: Limited Spare Resources

With 10 replicas, choosing `maxSurge: 0`, `maxUnavailable: 2`:

- No Pods are created above the desired count under the surge budget.
- Up to two Available Pods may be reduced during replacement.
- Once old Pods are scaled down, the scheduler gains room to allocate new Pods.
- Serving capacity may temporarily drop to around 8 replicas if remaining Pods stay healthy.

This is the choice when cluster resources are tight and the application tolerates controlled capacity reduction. You must verify that remaining capacity can handle the live load.

### 3.4. Do Not Treat Formulas as Guaranteed Running Pod Counts

`maxSurge` is a limit the rollout controller is permitted to use, not a command forcing the scheduler to allocate Pods. If resources are insufficient or scheduling constraints are violated, new Pods can sit Pending. Conversely, the number of Pod objects shown by the API can exceed \(D+S\) when old Pods are Terminating and their processes have not exited yet.

## 4. Terminating Pods and Visible Pod Counts in the Cluster

A common source of confusion is seeing `kubectl get pods` display more than `replicas + maxSurge` Pods during a rollout.

When the Deployment controller scales down an old ReplicaSet, Pods are marked `Terminating`, though processes may not exit immediately. This duration can stretch due to:

- `terminationGracePeriodSeconds`.
- `preStop` hooks.
- Graceful shutdown/draining of requests and connections.
- Slow node/kubelet responses or Pods stuck terminating.

Terminating Pods are not counted like normal active Pods against the surge limit. Consequently, the controller can create replacement Pods while old Pods still exist in `Terminating` state; total observed Pod objects can exceed `desired + maxSurge`.

### 4.1. Example of Actual Total Pods

Suppose a Deployment has 10 replicas and `maxSurge: 2`. The controller creates two new Pods, then marks two old Pods as Terminating. While those two old Pods are still draining, they no longer count as active Pods in the surge budget, so the controller can create more new Pods to continue the rollout. At a given moment, the cluster might show:

- 10 active non-terminating Pods (8 old Pods and 2 initial new Pods).
- 2 additional new Pods created while earlier old Pods remain Terminating.
- 2 old Pods in `Terminating` state.

Total Pod objects can reach 14 briefly despite a surge budget of 2. When calculating node capacity, account for requests of containers still running inside Terminating Pods until those resources are actually released.

### 4.2. Resource Impact

Terminating Pods can still hold:

- CPU/memory requests and limits until containers exit.
- Pod IP/CNI addresses.
- Volume attachments or mounts.
- Connections to databases, brokers, and other services.
- Quota slots or Pod-per-node limits depending on resource type and release timing.

If graceful shutdown takes a long time, a rollout may require more resources than \(D+S\). Set grace periods to match real request/session durations, without stretching them indefinitely.

### 4.3. Observe Distinct States Separately

Do not merely count Pods. Distinguish:

- Pod object exists.
- Pod is Pending/ContainerCreating/Running/Terminating.
- Container Ready.
- Pod Ready.
- Pod Available per Deployment (continuously Ready for at least `minReadySeconds`).
- New ReplicaSet has sufficient `updatedReplicas`.

A `Running` Pod is not necessarily `Ready`; a `Ready` Pod is not necessarily `Available` if `minReadySeconds` has not elapsed.

## 5. Readiness, `minReadySeconds`, and Rollout Progress

### 5.1. Readiness Determines Whether a Pod Counts as Serving

Readiness probes determine whether a container/Pod is ready to receive traffic. If a new Pod is not Ready, the Deployment controller cannot count it as an Available Pod to offset reduced capacity.

Probes should test actual request-serving capability while avoiding dependencies on optional services that could cause all replicas to fail readiness simultaneously. Readiness does not replace liveness and does not guarantee business-logic correctness.

### 5.2. `minReadySeconds`

`minReadySeconds` is the duration a Pod must remain continuously Ready without container crashes before the Deployment considers it Available. This parameter helps prevent premature promotion when an application has just opened its port but is not yet stable.

For example, if a new Pod becomes Ready at 20 seconds and `minReadySeconds: 30`, the Deployment waits about 30 seconds of continuous stability before counting the Pod as Available. If readiness flips false during this window, the stability timer resets.

### 5.3. Startup Probe and Boot Time

Startup probes protect slow-starting applications from premature liveness checks. During a rollout, image pull time, init containers, volume mounts, cache warming, and startup can keep a new Pod NotReady longer than expected.

Factor these intervals into rollout duration. If a Pod takes longer to start than `progressDeadlineSeconds`, the Deployment may report stalled progress even though the Pod is still actively starting up.

### 5.4. `progressDeadlineSeconds` Does Not Auto-Rollback

A Deployment can configure `progressDeadlineSeconds` to specify the maximum duration with no recorded progress. Once exceeded, the controller sets the `ProgressDeadlineExceeded` condition. Kubernetes does not automatically roll back a Deployment to the previous revision simply because this condition appears.

Release automation or operators must read the condition, alert, and execute pause/rollback per policy. Do not mistake a failed `kubectl rollout status` command for the cluster having reverted to the old version.

## 6. Calculating Real Pod Allocation Capacity

For a rollout to succeed, the scheduler must find a suitable node for each new Pod. `maxSurge` permits Pod creation, but does not reserve resources for those Pods.

### 6.1. CPU and Memory Requests

The scheduler primarily uses resource requests to decide whether a Pod fits on a node. For a Pod requesting:

- CPU: 500m.
- Memory: 1 GiB.

10 replicas require at least roughly 5 CPU and 10 GiB of memory requests for that workload alone, excluding other overhead. With a surge of 3, the planning budget increases to about 6.5 CPU and 13 GiB of memory requests for 13 active Pods.

This is a simple per-Pod request multiplication. When computing a Pod's effective request, apply Kubernetes rules summing concurrent container requests and taking the maximum init container request, plus any Pod overhead if configured. Then add sidecars, DaemonSets, system workloads, and Terminating Pods still holding resources. CPU limits and memory limits affect runtime/throttling/OOM behavior, but do not replace requests in scheduling capacity planning.

### 6.2. ResourceQuota and LimitRange

Namespaces can cap total CPU/memory requests, limits, or Pod counts. `ResourceQuota` can block surge Pods even when nodes have spare capacity. `LimitRange` can inject default requests/limits or reject invalid Pod configurations.

Check quotas before rolling out, especially when increasing `maxSurge`. Do not rely only on `kubectl top nodes`; inspect allocated requests and remaining quota.

### 6.3. Node Selectors, Affinity, and Taints

New Pods may sit Pending despite free cluster CPU/memory because:

- `nodeSelector` or required node affinity matches no nodes.
- Taints lack matching tolerations.
- Required Pod anti-affinity prevents co-location on the same node.
- Topology spread constraints cannot satisfy skew/zone rules.
- The needed node pool hasn't scaled in time, or the autoscaler cannot provision matching nodes.

Inspect Pod events to see which constraint caused the scheduler to reject placement.

### 6.4. Volumes and Zones

PVCs/PVs can be bound to a specific zone or node topology. Surge Pods may fail to mount volumes due to:

- Access modes disallowing multi-Pod concurrent mounts required by the workload.
- Node/cloud provider volume attachment limits.
- PV topology incompatible with the selected node.
- Storage provisioner hasn't provisioned the new volume yet.

Stateful applications must evaluate volume semantics and use appropriate controllers. Deployment's `maxSurge` does not solve multi-Pod sharing of a single volume.

### 6.5. Pod IPs, CNI, and Node Limits

Surge requires additional Pod IPs. CNI/IPAM can run out of addresses, or nodes can hit their max-Pods limit. A cluster with ample CPU/memory can still fail to create Pods due to IP exhaustion or per-node Pod limits.

Verify network and node capacity before choosing a large surge.

### 6.6. Image Pull and Admission

Image registry throttling, wrong image pull secrets, admission policies, quotas, webhook timeouts, or security policies can prevent Pods from initializing. Increasing `maxSurge` will not solve any of these issues.

## 7. Rollout Capacity Calculation Example

Suppose a Deployment has:

- Desired replicas: 12.
- Per-Pod request: 400m CPU and 768 MiB memory.
- `maxSurge: 25%`.
- `maxUnavailable: 0`.

Calculations:

- Surge \(S=\lceil12\times0.25\rceil=3\).
- Unavailable \(U=0\).
- Max active Pods per surge budget: \(12+3=15\).
- CPU requests for 15 Pods: \(15\times0.4=6\) CPU.
- Memory requests for 15 Pods: \(15\times768=11{,}520\) MiB, about 11.25 GiB.

If the node pool only has 4 CPU and 8 GiB of allocatable memory left, the rollout cannot create all 3 surge Pods. With `maxUnavailable: 0`, the controller must retain old Pods to protect capacity, so the rollout may slow down or stall until resources free up.

Reducing `maxSurge` to 1 lowers the peak Pod-request requirement to 13 Pods, roughly 5.2 CPU and 9,984 MiB. You still need to verify actual per-node resources and scheduling constraints; never draw hard conclusions from cluster-wide totals alone because resources may be fragmented across nodes/zones.

### 7.1. Capacity Must Be Calculated Per Node, Not Just Cluster Total

If a cluster has 10 free CPUs in total, spread as 1 CPU per node, while a Pod requests 2 CPUs, the Pod will stay Pending. The scheduler must find a single node satisfying each Pod's requests; total cluster resources cannot substitute for per-node fit.

### 7.2. Include Terminating Pods

If each old Pod takes 45 seconds to drain, a fast rollout can create many concurrent Terminating Pods. Peak planning should include requests from containers that haven't stopped yet and verify retained Pod IPs/volume attachments. For workloads with long-lived connections, drain duration can dominate rollout speed.

## 8. Choosing `maxSurge` and `maxUnavailable` by Objective

### 8.1. Preserving Capacity and Minimizing Downtime

Choose `maxUnavailable: 0` and `maxSurge > 0` when:

- The service needs to maintain full serving replicas.
- Spare capacity exists to run new Pods.
- New Pods start quickly and readiness is reliable.
- Dependencies handle concurrent connections from old and new versions.

Risk: if the cluster lacks headroom, new Pods sit Pending and rollout stalls. If surge is too large, many new Pods starting together can spike database/cache or registry load.

### 8.2. Saving Resources

Choose `maxSurge: 0` and `maxUnavailable > 0` when:

- The cluster lacks spare capacity.
- The application tolerates temporary capacity reduction.
- Live traffic has enough headroom to run on the remaining replicas.
- Appropriate load shedding or autoscaling mechanisms are in place.

Risk: latency and queue lag may rise when serving Pod counts dip. If dependencies or workloads are already near limits, the rollout can cause SLO breaches.

### 8.3. Balanced Approach

Choose moderate surge and small unavailable values when:

- Some headroom exists, though not enough to run two full fleets.
- Brief partial capacity reduction is acceptable.
- You want rollout progress without causing excessive spikes.

Test on staging with production-like traffic to determine a safe rollout rate.

### 8.4. Suggested Starting Configurations by Scenario

| Scenario | Suggested starting config | Conditions to verify |
|---|---|---|
| Core API prioritizing capacity | `maxSurge: 25%`, `maxUnavailable: 0` | Headroom, quota, startup/readiness, and dependency load |
| Low-replica workload needing full instances | `maxSurge: 1`, `maxUnavailable: 0` | Ability to run at least one extra Pod and satisfy topology |
| Stateless worker tolerating lower concurrency | `maxSurge: 0`, `maxUnavailable: 1` | Queue lag, throughput, and backlog handling capacity |
| Resource-constrained cluster | `maxSurge: 1`, `maxUnavailable: 1` | Remaining capacity must cover minimum load |
| Service with very slow startup | Small/moderate surge, low unavailable | Graceful termination, `minReadySeconds`, and rollout deadline |

These are starting points, not universal defaults. Determine exact values from SLOs, replica count, Pod requests, topology, and dependency behavior.

## 9. Sample Deployment Configuration

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 7
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 2
      maxUnavailable: 1
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
        version: v2
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.test/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 400m
              memory: 768Mi
            limits:
              cpu: "1"
              memory: 1Gi
          startupProbe:
            httpGet:
              path: /startup
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
```

With 7 replicas, `maxSurge: 2` and `maxUnavailable: 1` allow up to two surge Pods and up to one unavailable Pod under the rollout budget. `minReadySeconds: 10` requires new Pods to stay Ready for 10 seconds before counting as Available. Replace the image digest placeholder with a real verified digest and tune resources/probes based on measurements.

### 9.1. Example Maintaining Full Capacity

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 2
    maxUnavailable: 0
```

The controller must be able to create new Pods before scaling down old Pods. If new Pods fail to schedule or fail to become Ready, the rollout stops progressing and preserves old Pods.

### 9.2. Example Without Surge

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 0
    maxUnavailable: 1
```

The controller can scale down one old Pod and then create a replacement Pod. Use when the workload tolerates losing one replica and the cluster lacks room for extra Pods.

### 9.3. Recreate Does Not Use These Two Parameters

```yaml
strategy:
  type: Recreate
```

When `type: Recreate`, Kubernetes stops the old Deployment Pods before creating new Pods per Recreate semantics. `maxSurge` and `maxUnavailable` belong to RollingUpdate and do not control Recreate.

## 10. PDB, HPA, and Commonly Confused Limits

### 10.1. PodDisruptionBudget Does Not Replace `maxUnavailable`

PodDisruptionBudget (PDB) limits how many Pods can be disrupted by voluntary disruptions via the Eviction API, such as node drain operations. PDB is not the controller limiting how many Pods a Deployment may delete during its own RollingUpdate.

Deployment rollouts use `maxSurge`/`maxUnavailable` to coordinate Pod replacement. Configure both PDB and Deployment strategy as needed, but do not use PDB to replace the rollout budget.

### 10.2. HPA Changing Desired Replicas Mid-Rollout

HPA can scale `spec.replicas` up or down while a Deployment is rolling out. When \(D\) changes, effective percentage-based surge/unavailable counts can also change. Original capacity estimates may therefore become invalid.

Monitor HPA desired/current replicas, metrics, and Deployment status throughout the rollout. If HPA scales up, the number of Pods needing scheduling can rise; if it scales down, the controller may alter rollout speed. Ensure GitOps/pipelines do not fight HPA for write ownership of `spec.replicas`.

### 10.3. Resource Requests and Limits

Requests affect scheduling; limits govern runtime caps. Pods with low requests and high limits still schedule based on requests, yet may contend for resources at runtime. Under-requested Pods yield overly optimistic capacity math; over-requested Pods can leave surge Pods Pending even when nodes have idle physical CPU.

Set requests based on measured usage and real headroom, accounting for sidecars and init containers.

### 10.4. Deployment Differs from StatefulSet

Parameters in this lesson apply to Deployment RollingUpdate. StatefulSet has ordinal/partition-based update semantics and different fields; do not blindly copy `maxSurge`/`maxUnavailable` onto StatefulSets. For databases, brokers, or workloads with stable identity/storage, follow the semantics of the corresponding controller.

## 11. Why Do Rollouts Get Stuck?

### 11.1. New Pods Pending

Common causes:

- Insufficient CPU/memory.
- ResourceQuota exceeded.
- No nodes matching node affinity/selector.
- Taint/toleration mismatch.
- Unsatisfied Pod anti-affinity or topology spread.
- Pod IP exhaustion or node Pod limit reached.
- Incompatible PVC/PV topology or attachment limit.

Troubleshooting: inspect `kubectl describe pod`, scheduler events, quotas, node allocatable vs. allocated requests, and topology. Increasing `maxSurge` does not fix missing capacity and can worsen resource demand.

### 11.2. New Pods Running but Not Ready

Causes:

- Broken readiness endpoint or dependence on an optional service.
- Slow startup, failing migration/config.
- Unavailable dependency or failing connection pool initialization.
- App crashing upon receiving initial requests.
- Misconfigured probe timeouts/thresholds.

Troubleshooting: check container logs, probe events, application metrics, and dependency health. Do not remove old Pods before new Pods reach Available if preserving capacity.

### 11.3. Old Pods Terminating for Too Long

Causes:

- `preStop` hook waiting too long.
- Graceful shutdown failing to finish active requests/sessions.
- Process not handling SIGTERM properly.
- Unresponsive node/kubelet.
- Related finalizers or storage detach delays.

Troubleshooting: check termination timestamps, hooks, active connections, grace period, and shutdown logs. Avoid force deletion unless you understand its impact on requests, data, or volumes.

### 11.4. Deployment `ProgressDeadlineExceeded`

This condition indicates the Deployment recorded no progress within the deadline. It does not automatically tell you the cause and does not trigger an automatic rollback. Inspect ReplicaSet events, Pod scheduling/readiness, image pulls, quotas, and controller events; then decide whether to fix configuration, add capacity, pause, or roll back.

## 12. Observing Pod Counts and Progress

During a rollout, monitor at least four layers:

1. **Deployment:** desired replicas, updated replicas, ready/available/unavailable counts, and rollout conditions.
2. **ReplicaSet:** old/new replica counts and revisions.
3. **Pod:** phase, Ready condition, node placement, start/termination timestamps, restarts, and events.
4. **Application:** request rate, errors, latency, business success, dependency saturation, and active connections.

Reference commands:

```bash
kubectl get deployment checkout-api -n production -w
kubectl rollout status deployment/checkout-api -n production
kubectl get rs -n production -l app=checkout-api
kubectl get pods -n production -l app=checkout-api -o wide
kubectl describe deployment checkout-api -n production
kubectl describe pod <pod-name> -n production
kubectl get events -n production --sort-by=.lastTimestamp
```

Replace `<pod-name>` with the actual Pod name. `kubectl rollout status` shows Deployment progress, but must be paired with events and metrics to understand why a rollout is slow.

### 12.1. Key Fields to Read

- `spec.replicas`: desired replicas.
- `status.replicas`: total replicas observed by the Deployment.
- `status.updatedReplicas`: replicas running the newest Pod template.
- `status.readyReplicas`: Ready replicas.
- `status.availableReplicas`: Available replicas.
- `status.unavailableReplicas`: replicas not yet Available per Deployment status.

Status fields may update with slight reconciliation lag. During analysis, cross-check ReplicaSets and Pods to see actual counts.

### 12.2. Do Not Rely Only on `kubectl top`

`kubectl top` shows current resource usage, not full scheduling requests/allocatable/quotas. To forecast surge, inspect:

- Node allocatable capacity and already-allocated requests.
- Namespace `ResourceQuota`.
- Pod requests including sidecars/init containers.
- Pending Pods and scheduler events.
- Terminating Pods that haven't released resources yet.
- Node pool autoscalers and node provisioning times.

## 13. Estimating Rollout Duration

Rollout duration is not simply total Pods divided by surge. It depends on:

- Scheduling and image pull times.
- Init containers and startup.
- Time until readiness succeeds.
- `minReadySeconds`.
- Rate of old Pod scale-down and graceful termination.
- Node autoscaling and volume attachment.
- Dependency load while multiple versions run concurrently.

For example, if each wave creates 2 Pods, each taking 40 seconds to become Ready plus 10 seconds of `minReadySeconds`, the minimum wave time is roughly 50 seconds if both Pods start in parallel and nothing else bottlenecks. Multiple waves, Terminating Pods, or slow scheduling extend total rollout time.

Do not set `progressDeadlineSeconds` shorter than measured normal rollout progress intervals. Conversely, an overly long deadline delays detection of stuck rollouts.

## 14. Rollouts and Node Autoscaling

Cluster Autoscaler or a node autoscaler can provision nodes when Pods are Pending due to insufficient capacity, but this process is not instant. Account for:

- Whether the node pool allows scaling up to its limit.
- Whether cloud quota suffices to create VMs/nodes.
- Whether the instance type has enough CPU/memory and fits Pod requests.
- Whether the zone/region has capacity.
- Provisioning, bootstrap, and node Ready time.
- Whether Pod topology/volumes allow placement on new nodes.

If a rollout needs surge urgently while the node autoscaler takes minutes to provision nodes, old Pods must continue serving traffic in the meantime. This is one reason to check headroom before deploying high-SLO services.

## 15. Interaction with Traffic and Graceful Shutdown

`maxUnavailable` and `maxSurge` govern replica rollout, not load balancer connection draining directly.

Before old Pods terminate:

- Readiness must flip to NotReady to stop receiving new traffic.
- EndpointSlices/Ingress/Load Balancers need propagation time.
- HTTP/1.1, HTTP/2/gRPC, and WebSocket/SSE must drain per protocol.
- In-flight requests must have deadlines.
- Outbound dependencies should close only after handlers relying on them finish.

If old Pods remain Terminating too long, surge can inflate total resource usage. If force-terminated too early, requests and sessions may be severed. Tune termination grace period and `maxSurge` together based on measured drain times.

## 16. Parameter Selection Workflow

1. Determine desired replicas at normal and peak load.
2. Determine minimum serving capacity required by SLOs.
3. Choose the maximum unavailable level the application can tolerate.
4. Calculate required surge to replace Pods without reducing capacity.
5. Calculate peak CPU/memory requests, quotas, Pod IPs, and volume constraints.
6. Add overhead from Terminating Pods/graceful shutdown.
7. Verify startup/readiness/`minReadySeconds` and rollout deadlines.
8. Check HPA, PDB, autoscaler, and topology rules.
9. Test on staging under production-like load.
10. Monitor Pod allocation, SLOs, and rollout duration; tune one parameter at a time.

## 17. Lab: Forecasting and Observing Pod Allocation

Practice in a staging namespace using a stateless Deployment. Do not modify production in this exercise.

1. **Establish baseline.** Deploy 7 replicas; record CPU/memory requests, Ready/Available counts, node distribution, and request rate.
2. **Compute defaults.** Calculate 25% `maxSurge` and `maxUnavailable` for 7 replicas; forecast surge Pods and minimum Available level.
3. **Measure RollingUpdate with surge.** Configure `maxSurge: 2`, `maxUnavailable: 0`; change the image digest and observe ReplicaSets/Pods.
4. **Record Pod lifecycle.** Count new, old, Ready, Available, and Terminating Pods over time.
5. **Simulate constrained capacity.** Reduce quota or use a small node pool in staging; verify Pending Pods and read scheduler events.
6. **Test unavailable budget.** Configure `maxSurge: 0`, `maxUnavailable: 1`; roll out again and measure capacity reduction.
7. **Test slow readiness.** Increase startup duration or `minReadySeconds`; observe the controller waiting for Pods to become Available.
8. **Test graceful termination.** Have old Pods drain a long request; measure Terminating duration and retained resources.
9. **Test HPA interaction.** Vary load during rollout; observe desired replicas and recalculate the surge budget.
10. **Analyze stuck rollout.** Introduce an unschedulable Pod template or failing readiness; identify root cause and decide pause/rollback.
11. **Recover.** Restore quota/capacity/config to valid state and complete the rollout.
12. **Report.** Compare forecasts against actual Pod counts, peak CPU/memory requests, rollout duration, and SLOs.

Recording table:

| Metric | Forecast | Actual observation |
|---|---:|---:|
| Desired replicas | … | … |
| Effective `maxSurge` | … | … |
| Effective `maxUnavailable` | … | … |
| Peak non-terminating Pods | … | … |
| Peak total Pod objects | … | … |
| Lowest Available replicas | … | … |
| Highest Pending Pods | … | … |
| Concurrent Terminating Pods | … | … |
| Peak CPU requests | … | … |
| Peak memory requests | … | … |
| Rollout duration | … | … |
| Request error/latency impact | … | … |
| Cause of slow/stuck rollout | … | … |

**Completion criteria:** learners calculate percentage values and rounding correctly; forecast surge/unavailable budgets; explain discrepancies between controller limits and observed Pod counts; identify at least one cause of Pending/Terminating Pods; and choose settings aligned with capacity and SLOs.

## 18. Pre-RollingUpdate Checklist

- [ ] Desired replicas and traffic peak are defined.
- [ ] `maxSurge`/`maxUnavailable` are calculated using Kubernetes rounding rules.
- [ ] At least one of the two values allows rollout progress.
- [ ] Minimum Available meets capacity/SLO requirements.
- [ ] Cluster has CPU/memory request headroom for surge.
- [ ] `ResourceQuota`/`LimitRange` limits are sufficient.
- [ ] Node affinity, taints, topology spread, and anti-affinity allow scheduling new Pods.
- [ ] Pod IP/CNI, node Pod limits, and cloud node quotas are sufficient.
- [ ] PVC/PV topology and volume attach limits have been verified.
- [ ] Image registry, pull secrets, and admission policies are ready.
- [ ] Readiness/startup probes accurately reflect serving capability.
- [ ] `minReadySeconds` and `progressDeadlineSeconds` are based on measurements.
- [ ] Graceful shutdown/termination grace period will not cause excessive surge buildup.
- [ ] HPA and PDB roles are properly understood; PDB is not used in place of `maxUnavailable`.
- [ ] Deployment, ReplicaSets, Pod phases/conditions, and application SLIs are monitored.
- [ ] Pause/rollback runbooks and schema/data compatibility checks are in place.

**Operational principle:** `maxSurge` defines the extra Pod headroom a rollout may use; `maxUnavailable` defines the capacity deficit a rollout may incur. Both values only establish a budget for the controller. Real allocation depends on the scheduler, quotas, topology, storage, IPs, and old Pod exit times. Forecast both new Pods and Terminating Pods, then verify via Deployment/ReplicaSet/Pod status and application metrics.
