# Distinguishing Surge Capacity from Allowed Unavailability

## 1. Objective: Understanding the Two Limits of Rolling Update

In the **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY** module, you learn how to select a deployment strategy based on downtime, resources, and risk level; practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or in the cloud. This lesson focuses on the two parameters of the `RollingUpdate` strategy in a Kubernetes Deployment: **`maxSurge`** and **`maxUnavailable`**.

Although placed side by side, these two parameters control different limits:

- **`maxSurge`** limits how many extra Pods can be created above the desired replica count during an update. It directly affects the temporary capacity required.
- **`maxUnavailable`** limits the maximum number of Pods allowed to be unavailable during an update. It determines how much reduction in ready Pods the rollout can tolerate.

`maxSurge` answers: *how many extra Pods can run to replace the version?* `maxUnavailable` answers: *how many available Pods can we afford to lack while replacing the version?*

After this lesson, you should be able to calculate both limits from replica counts and percentages, estimate required Pods and resources, explain why a rollout can stall or lose capacity, pick settings aligned with SLOs, and verify behavior using Deployment, ReplicaSet, Pod, and Kubernetes event states.

## 2. Core Model: Desired Replicas, Surge Pods, and Available Pods

Suppose a Deployment has `replicas: 4`. The steady state before rollout typically has four available Pods of the old version. When the image is updated, Kubernetes creates a new ReplicaSet and adjusts Pod counts of the old and new ReplicaSets according to the configured strategy.

Distinguish three concepts:

1. **Desired replicas:** the number of replicas the Deployment aims to maintain, such as 4.
2. **Surge Pods:** new Pods created during the overlap period above the desired replica count. These Pods consume CPU, memory, IPs, and related resources even before receiving traffic.
3. **Available Pods:** Pods that are Ready and satisfy the Deployment's `minReadySeconds` condition. A Pod that has just turned Ready may not immediately count as Available if `minReadySeconds` is greater than 0.

Within a `RollingUpdate` Deployment, two planning bounds can be used:

\[
\text{Max Pods under surge} = R + S
\]

\[
\text{Minimum Available Pods under rollout} = R - U
\]

Where:

- (R): desired replica count (`spec.replicas`).
- (S): Pod count of `maxSurge` after percentage conversion, if applicable.
- (U): Pod count of `maxUnavailable` after percentage conversion, if applicable.

This provides planning bounds for the rollout. Actual Pod counts can vary with scheduling state, readiness, scaling progression, and Pod termination duration. In particular, Terminating Pods may linger while waiting for graceful shutdown, so the total observed Pod count in the cluster can briefly exceed `replicas + maxSurge` until old Pods finish terminating.

**Key point:** these two parameters are measured in **Pod count or replica ratio**, not directly in CPU, memory, or requests/second. To know whether the cluster has enough resources, convert the extra Pods into actual per-Pod resource requests and verify node capacity, quotas, IPs, storage, and other dependencies.

## 3. `maxSurge`: Limit on Extra Pods Allowed

`maxSurge` is the maximum number of Pods allowed to exceed the desired replica count while the Deployment updates. Its value can be an integer or a percentage.

Example with `replicas: 4`:

- `maxSurge: 0`: the controller cannot create Pods exceeding the desired replica count; it usually must scale down old Pods before creating new ones.
- `maxSurge: 1`: up to one extra Pod is allowed under the surge limit, meaning at most 5 non-terminating Pods in the simplified model.
- `maxSurge: 2`: up to two extra Pods are allowed, meaning at most 6 Pods in the simplified model.
- `maxSurge: 50%`: with 4 replicas, 50% equals 2 extra Pods.

A higher surge lets the controller create more new Pods in parallel. When new Pods start quickly and become Ready, the rollout can advance faster. In return, the cluster must allocate extra resources while both versions run concurrently. If nodes lack CPU/memory or the namespace hits a ResourceQuota, new Pods may remain Pending and the rollout will wait.

`maxSurge` does not mean Kubernetes always creates that exact number of extra Pods. It is an **upper bound**, not a mandatory count. The controller only creates additional Pods when rollout progression and current state permit.

## 4. `maxUnavailable`: Limit on Pods Allowed to Be Unavailable

`maxUnavailable` is the maximum number of Pods allowed to be unavailable during an update. It determines how low the Deployment can allow the available Pod count to drop during version replacement.

With `replicas: 4`:

- `maxUnavailable: 0`: the target is to keep all 4 Pods available during the rollout. Under normal progression, the controller must wait for a new Pod to become Available before scaling down an old Pod.
- `maxUnavailable: 1`: having only 3 Pods available during a rollout phase is acceptable.
- `maxUnavailable: 2`: having only 2 Pods available is acceptable.
- `maxUnavailable: 50%`: with 4 replicas, up to 2 Pods may be unavailable under rollout limits.

This value affects traffic-serving capacity. If current load requires all 4 Pods to meet the SLO, setting `maxUnavailable: 1` can overload the remaining 3 Pods even though the rollout adheres to its configuration. If the application has spare capacity, allowing some Pods to be unavailable lets the update proceed without creating many extra Pods.

`maxUnavailable: 0` does not mean requests can never fail or the system cannot experience downtime. Nodes can fail, dependencies can go down, probes can be misconfigured, or the application may mishandle connections. It is strictly a limit on the Deployment controller's Pod availability budget during a rollout.

## 5. How Kubernetes Interprets Integers and Percentages

Both parameters accept integers or percentage strings. For example:

```yaml
rollingUpdate:
  maxSurge: 2
  maxUnavailable: 1
```

Or:

```yaml
rollingUpdate:
  maxSurge: 25%
  maxUnavailable: 25%
```

When percentages are used, Kubernetes converts them based on desired replicas:

- `maxSurge` is rounded **up** to determine the extra Pod count.
- `maxUnavailable` is rounded **down** to determine the unavailable Pod count.

Example with `replicas: 5` and 25%:

- 25% of 5 is 1.25. `maxSurge` rounds up to 2 Pods.
- 25% of 5 is 1.25. `maxUnavailable` rounds down to 1 Pod.

For a single-replica Deployment, the default 25% follows the same rule: surge becomes 1 Pod, unavailable becomes 0 Pods. This allows creating a new Pod before removing the old one, but requires capacity to run two Pods concurrently.

Under Rolling Update rules, at least one of the two limits must allow the controller to make progress. Never set both `maxSurge: 0` and `maxUnavailable: 0`, because the controller would have no way to add new Pods or remove old Pods to advance the update.

During planning, always convert percentages into concrete Pod counts based on the replica count at release time. Do not simply record "25%" in a change record and assume every Deployment has the same increment/decrement behavior.

## 6. Comparison Using a 4-Replica Example

Suppose the `checkout` Deployment currently has 4 v1 Pods, all Available. The table below compares common configurations:

| Configuration | Max extra Pods | Min Available Pods under rollout | Operational meaning |
| --- | ---: | ---: | --- |
| `maxSurge: 1`, `maxUnavailable: 0` | 1 | 4 | Prioritizes keeping full Available Pods; needs capacity for one extra Pod |
| `maxSurge: 0`, `maxUnavailable: 1` | 0 | 3 | No Pods above replica count needed; accepts losing one Available Pod |
| `maxSurge: 1`, `maxUnavailable: 1` | 1 | 3 | Can both create an extra Pod and tolerate missing one Pod; more flexible but reduces headroom |
| `maxSurge: 2`, `maxUnavailable: 0` | 2 | 4 | Keeps full Available Pods and replaces more Pods in parallel; needs more capacity |
| `maxSurge: 2`, `maxUnavailable: 2` | 2 | 2 | Enables aggressive rollout; must be certain two remaining Pods can handle load |

The two limits do not sum into a single combined number. For example, `maxSurge: 1` and `maxUnavailable: 1` does not mean "at most two Pods change." One parameter bounds extra Pods; the other bounds availability loss. The controller coordinates both alongside ReplicaSet state to decide scale-ups and scale-downs.

### 6.1. Prioritizing Availability: Non-Zero Surge, Zero Unavailable

With 4 replicas, `maxSurge: 1`, and `maxUnavailable: 0`, an illustrative progression is:

```text
Initial:       v1 v1 v1 v1             4 Available
Create Pod:    v1 v1 v1 v1 v2          4 Available + 1 new Pod
v2 Available:  v1 v1 v1    v2          4 Available
Create Pod:    v1 v1 v1    v2 v2       4 Available + 1 new Pod
Continue:      ...                     until only v2 remains
```

The controller waits for the new Pod to become Available before scaling down old Pods within the limit. If v2 fails to become Ready, progression can pause with 4 v1 Pods and one unready v2 Pod. This protects the rollout's available Pod count, but stalls the release while still consuming resources for the new Pod.

### 6.2. Resource-Constrained Mode: Zero Surge, Non-Zero Unavailable

With `maxSurge: 0` and `maxUnavailable: 1`, an illustrative progression is:

```text
Initial:        v1 v1 v1 v1       4 Available
Scale down one: v1 v1 v1          3 Available
Create Pod:     v1 v1 v1 v2       3 Available + 1 new Pod
v2 Available:   v1 v1 v2          3 Available
Continue:       ...               until only v2 remains
```

In this model, the controller must scale down an old Pod first to create room within the replica limit for a new Pod. In return, the cluster needs no capacity above the desired replica count. The risk is that the three remaining Pods must carry the load while the new Pod is not yet Available. If load is high or three Pods lack capacity, latency and errors can rise.

The diagrams above are simplified models to explain the limits. Actual state also depends on Ready/Available Pod counts, Terminating Pods, startup duration, `minReadySeconds`, scheduling timing, and controller state.

## 7. Converting Surge into Required CPU and Memory Headroom

Because `maxSurge` counts Pods, use Pod resource requests to estimate extra capacity needed. Suppose `checkout` has 4 replicas; each Pod declares:

```yaml
resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "1"
    memory: 1Gi
```

Allocated resource requests for 4 Pods total roughly 2 CPU and 2 GiB memory. Additional capacity by surge setting:

| `maxSurge` | Extra Pods | Extra CPU requests | Extra memory requests |
| ---: | ---: | ---: | ---: |
| 0 | 0 | 0 | 0 |
| 1 | 1 | 500m | 512Mi |
| 2 | 2 | 1 CPU | 1 GiB |
| 50% of 4 replicas | 2 | 1 CPU | 1 GiB |

This calculation only covers application requests and excludes node overhead, DaemonSets, sidecars, system components, Terminating Pods, or load from other workloads. The scheduler primarily uses requests to decide whether a Pod fits on a node; actual CPU/memory consumption still needs monitoring to prevent overload after scheduling.

Do not stop at CPU and memory. Also check:

- Available Pod network IPs in the subnet or Pod CIDR.
- Namespace ResourceQuota and LimitRange.
- Max Pods per node, taints/tolerations, affinity, and topology spread.
- Ephemeral storage, volume attachments, and PVC capacity if required by the workload.
- Database connections, connection pools, caches, queues, and external API quotas.
- Cloud costs or autoscaler limits during the surge window.

If the cluster only has capacity for one extra Pod, setting `maxSurge: 2` can leave the second Pod Pending. If the rollout also requires `maxUnavailable: 0`, the controller cannot scale down old Pods to free room before new Pods become Available, potentially stalling the release. You must resolve capacity or adjust the strategy after re-evaluating availability.

## 8. Deployment Configuration and Parameter Selection

The example below maintains 4 available replicas under normal conditions, allows at most one extra Pod, and aims not to reduce Available Pods during the rollout:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: demo
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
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
        version: v2
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: app
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 500m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

In this example:

- `maxSurge: 1` allows one Pod above the desired replica count during the rollout.
- `maxUnavailable: 0` instructs the controller to keep the full desired Available Pod count under rollout limits.
- `minReadySeconds: 10` requires a Pod to remain Ready for at least 10 seconds before being counted as Available.
- `progressDeadlineSeconds: 600` defines how long the Deployment waits for progress before reporting `ProgressDeadlineExceeded`.
- `terminationGracePeriodSeconds: 45` gives containers time to shut down gracefully; the application must handle SIGTERM and draining properly.

`progressDeadlineSeconds` only causes the Deployment to report stalled rollout progress after the deadline; it **does not automatically roll back** to the previous version. Operators or the pipeline must act according to the runbook.

## 9. Choosing Parameters Based on Release Goals

There is no single optimal pair of values for all workloads. Choose based on load, SLOs, compatibility, capacity, and startup duration.

| Situation | Initial configuration approach | Rationale and conditions |
| --- | --- | --- |
| Critical API, must preserve serving capacity, cluster has spare resources | `maxSurge: 1` or higher; `maxUnavailable: 0` | Prioritizes creating new Pods before scaling down old ones; verify surge capacity |
| Resource-constrained cluster, application has spare serving capacity | `maxSurge: 0`; `maxUnavailable: 1` or small percentage | Avoids creating Pods above replica count; must prove remaining Pods handle load |
| Fast-starting Pods, stateless workload, spare capacity | Moderate surge; low unavailable | Can replace multiple Pods in batches while maintaining service levels |
| Load-sensitive workload, each Pod near limits | `maxUnavailable: 0`; small tested surge | Avoids reducing capacity; rollout may proceed more slowly |
| Internal workload that can run at reduced capacity during release window | Higher unavailable after assessment | Speeds up rollout and reduces surge needs; clearly communicate capacity reduction |
| Single replica | Surge of at least 1 if rollout gap must be avoided | Requires resources for two Pods and overlap support; otherwise consider controlled downtime |

Before increasing `maxUnavailable`, calculate remaining capacity against peak load rather than average load. For example, if a service has 4 Pods but 3 Pods can only handle 70% of peak load, setting `maxUnavailable: 1` can overload the service. Conversely, if each Pod has ample headroom and traffic is low during a maintenance window, accepting one unavailable Pod can be reasonable.

Before increasing `maxSurge`, check both application resources and dependencies. Multiple new Pods may concurrently open database connections, warm caches, call external APIs, or run startup migrations. Having enough cluster capacity does not mean the database and dependent systems can absorb the burst.

## 10. Rollout Sequence and Conditions That Slow Progression

In a Rolling Update, the Deployment controller manages the old and new ReplicaSets. A general sequence is:

1. Receive the new Pod template and create a new ReplicaSet.
2. Scale up the new ReplicaSet's Pods within `maxSurge`.
3. Wait for new Pods to be scheduled, start, and become Available per readiness and `minReadySeconds`.
4. When limits allow, scale down the old ReplicaSet's Pods without exceeding `maxUnavailable`.
5. Repeat until the new ReplicaSet reaches desired replicas and the old ReplicaSet scales down to 0.

A rollout can slow down or stall when:

- New Pods stay Pending due to insufficient CPU/memory, quotas, IPs, or no matching nodes.
- Image pull fails, the registry errors, or the image digest does not exist.
- Containers crash, startup/readiness probes fail, or the application takes too long to start.
- `minReadySeconds` extends the wait for Available status beyond expectations.
- Old Pods fail to terminate due to long requests, `preStop` hooks, or `terminationGracePeriodSeconds`.
- Nodes, networking, storage, admission policies, or dependencies encounter issues.
- `maxUnavailable: 0` forces the controller to wait for new Pods to become Available while new Pods cannot become ready.

When a rollout slows down, do not mechanically increase `maxUnavailable`. First identify the root cause from Pod events, container logs, probes, scheduling, and dependencies. If new Pods fail due to code or configuration bugs, increasing the unavailable allowance can reduce healthy serving Pods further without fixing the underlying issue.

## 11. Observing and Verifying Limits in Kubernetes

Suppose a Deployment named `checkout` is in the `demo` namespace. The following commands help track status. Verify the active context before running commands in a real environment.

```bash
# Confirm cluster/context and Deployment status.
kubectl config current-context
kubectl -n demo get deployment checkout -o wide
kubectl -n demo describe deployment checkout

# Observe ReplicaSets and version labels.
kubectl -n demo get replicasets -l app=checkout
kubectl -n demo get pods -l app=checkout -L version -o wide

# Watch Pods during rollout.
kubectl -n demo get pods -l app=checkout -L version -w

# Monitor rollout progress and history.
kubectl -n demo rollout status deployment/checkout --timeout=180s
kubectl -n demo rollout history deployment/checkout

# View latest events to diagnose Pending/NotReady.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
```

In `kubectl describe deployment`, inspect these fields and conditions:

- `Replicas`: total replicas reported by the controller.
- `UpdatedReplicas`: replicas using the new Pod template.
- `ReadyReplicas`: Pods in Ready state.
- `AvailableReplicas`: Pods counted as Available.
- `UnavailableReplicas`: replicas not yet available per Deployment status.
- `Conditions`: especially `Progressing`, `Available`, and reasons like `ProgressDeadlineExceeded`.

Cross-check old/new ReplicaSets and Pod states. Looking only at total Pod count can mislead because unready new Pods, Terminating old Pods, or Pods from other ReplicaSets can appear simultaneously.

### 11.1. Checking Capacity When New Pods Are Pending

When a Pod cannot be scheduled, inspect `describe pod` and events:

```bash
kubectl -n demo get pods -l app=checkout -o wide
kubectl -n demo describe pod <pod-name>
kubectl get nodes
kubectl top nodes
kubectl -n demo top pods
kubectl -n demo get resourcequota,limitrange
```

Look for messages such as `Insufficient cpu`, `Insufficient memory`, exceeded quotas, no matching nodes, or volume mount failures. `kubectl top` reflects current usage, whereas the scheduler evaluates requests and allocatable node capacity; read both sets of data.

### 11.2. Pause, Resume, and Rollback

If progression must be halted for investigation, the Deployment can be paused:

```bash
kubectl -n demo rollout pause deployment/checkout
kubectl -n demo rollout status deployment/checkout
```

After resolving the issue and deciding to proceed:

```bash
kubectl -n demo rollout resume deployment/checkout
```

If the release is unsafe, revert to the previous Pod template when rollout history exists and data remains compatible:

```bash
kubectl -n demo rollout history deployment/checkout
kubectl -n demo rollout undo deployment/checkout
kubectl -n demo rollout status deployment/checkout
```

These commands are lab examples. `rollout undo` only restores the Deployment's Pod template; it does not revert database migrations, caches, emitted events, payment transactions, or external system side effects. Before rolling back, confirm the old version can run against the current schema and data.

## 12. Distinguishing `maxUnavailable` from PodDisruptionBudget

These two mechanisms are easily confused because both mention unavailable Pods, yet they operate on different control paths:

| Mechanism | What does it control? | Example effect |
| --- | --- | --- |
| Deployment `maxUnavailable` | Maximum unavailable Pods allowed by the Deployment controller during Rolling Update | Governs the pace of replacing old Pods with new Pods |
| PodDisruptionBudget (PDB) | Voluntary disruptions allowed via the eviction mechanism | Caps how many Pods can be evicted during a node drain |

A PDB does not replace `maxUnavailable` and is not a knob for controlling Deployment Rolling Update speed. During node maintenance, a PDB can cause evictions to wait if the disruption budget is exhausted. When a Deployment updates its own Pods according to its strategy, the Deployment's `maxSurge` and `maxUnavailable` govern rollout progression.

Check both if a release window may overlap with node drains or cluster maintenance. Do not rely on a PDB to compensate for an overly high `maxUnavailable` setting.

## 13. Common Misconceptions

**"`maxSurge: 1` means only one new Pod exists across the entire rollout."** Incorrect. It is the concurrent limit on extra Pods above desired replicas. Once a new Pod becomes Available and an old Pod scales down, the controller can create the next new Pod.

**"`maxUnavailable: 0` guarantees zero downtime."** Incorrect. It only sets a limit on the Deployment controller during a rollout. Node failures, probes, network issues, databases, application bugs, or long-lived connections can still cause disruption.

**"`maxSurge: 2` means exactly two extra CPUs are needed."** Incorrect. It means up to two extra Pods may run. CPU and memory must be calculated from per-Pod requests; Pods may actually use more or less than their requests depending on the workload.

**"Setting both to 0 makes the update slow but safe."** Incorrect. The controller has no budget to create new Pods or scale down old Pods, so the rollout cannot progress. At least one of surge or unavailable must be greater than 0.

**"Setting `minAvailable` in a PDB is enough to control Rolling Update."** Incorrect. A PDB controls voluntary evictions; Deployment Rolling Update uses `maxSurge` and `maxUnavailable`.

**"A successful `rollout status` means the release is functionally correct."** Incorrect. It indicates the Deployment met Kubernetes rollout conditions. Smoke tests, metrics, logs, traces, and release-level business verification are still required.

**"Rolling back to the old image returns the system to its pre-release state."** Incorrect if v2 wrote data, altered schemas, emitted events, or caused side effects. Backward compatibility, forward-fixes, or dedicated data recovery procedures are required.

## 14. Lab Exercise: Choosing a Rollout Budget for Checkout

A `checkout` Deployment has 4 replicas. Each Pod requests `500m` CPU and `512Mi` memory. The cluster has spare capacity equivalent to 2 application Pods during the release window. The service must keep at least 4 Available Pods per operational targets; v1 and v2 have been verified compatible during overlap.

Perform the following steps in a lab environment:

1. Calculate the maximum Pods and minimum Available Pods for these configurations:
   - `maxSurge: 1`, `maxUnavailable: 0`.
   - `maxSurge: 2`, `maxUnavailable: 0`.
   - `maxSurge: 0`, `maxUnavailable: 1`.
   - `maxSurge: 25%`, `maxUnavailable: 25%`.
2. Calculate extra CPU/memory requests for each configuration.
3. Choose configurations that maintain 4 Available Pods without exceeding extra capacity.
4. Update the manifest in the lab namespace, observe ReplicaSet/Pods, and record when new Pods become Available.
5. Simulate a failing v2 readiness probe; explain why the rollout stops and which Pods continue serving.
6. Restore the probe, let the rollout finish, and verify only the new version remains.
7. Record evidence: manifest, Deployment status, Pod events, replica counts per version, capacity, and smoke test results.

### Solution Hint

With 4 replicas:

| Configuration | Max Pods under surge | Min Available Pods | Extra CPU requests | Extra memory requests |
| --- | ---: | ---: | ---: | ---: |
| Surge 1, unavailable 0 | 5 | 4 | 500m | 512Mi |
| Surge 2, unavailable 0 | 6 | 4 | 1 CPU | 1 GiB |
| Surge 0, unavailable 1 | 4 | 3 | 0 | 0 |
| 25% / 25% | 5 | 3 | 500m | 512Mi |

Given the requirement to maintain 4 Available Pods and spare capacity for up to 2 Pods, both `maxSurge: 1, maxUnavailable: 0` and `maxSurge: 2, maxUnavailable: 0` satisfy the calculated bounds. Pick surge 1 to minimize extra resource consumption; pick surge 2 if rollout speed matters and the cluster/dependencies can handle two new Pods starting concurrently. The 25%/25% configuration only guarantees at least 3 Available Pods under limits, so it fails the 4-Available-Pod requirement. Surge 0 / unavailable 1 also allows dropping to 3 Available Pods and fails that requirement.

This solution is a rollout budget calculation, not an SLO guarantee. Before finalizing, verify real load, Pod startup, DB connections, cache warm-up, scheduling, and other cluster components.

## 15. Checklist Before Finalizing `maxSurge` and `maxUnavailable`

- [ ] Determined desired replica count at rollout time.
- [ ] Converted percentages to Pod counts using round-up/round-down rules.
- [ ] Calculated maximum extra Pods and minimum Available Pods.
- [ ] Converted surge to CPU/memory requests and verified node capacity, quotas, IPs, and storage.
- [ ] Confirmed remaining Pods can handle load when `maxUnavailable` is greater than 0.
- [ ] Verified readiness, startup, `minReadySeconds`, graceful shutdown, and connection draining.
- [ ] Evaluated the impact of new Pods on databases, caches, queues, and external APIs.
- [ ] Distinguished Deployment rollout budget from PodDisruptionBudget.
- [ ] Prepared per-version dashboards and procedures to diagnose Pending/NotReady.
- [ ] Defined pause, resume, and rollback criteria; verified data compatibility.

`maxSurge` and `maxUnavailable` are the two budget dials of Rolling Update. One controls how much extra capacity can be used; the other controls how much available capacity can be temporarily missed. Selecting them through Pod math, resource requests, real load, and SLOs gives the rollout appropriate speed while preserving the service level the system requires.
