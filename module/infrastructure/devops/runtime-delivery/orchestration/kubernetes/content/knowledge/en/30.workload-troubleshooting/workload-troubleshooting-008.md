# Deployment Not Progressing or Old Pods Failing to Terminate

In Kubernetes, a **Deployment** declares the desired state of an application; the Deployment controller orchestrates **ReplicaSets**, and each ReplicaSet maintains the corresponding number of **Pods**. When updating an image, changing the Pod template, or running `kubectl rollout restart`, Kubernetes works to transition the workload to the new version per its update strategy. A slow rollout may be an intentional safeguard for availability, or it may indicate errors in Pod creation, scheduling, startup, probes, or Pod termination.

This lesson belongs to the **Workload Troubleshooting** section of the Kubernetes operations path: spanning Pods, Deployments, and Services through networking, storage, scheduling, RBAC, and autoscaling. The goal is to compare **desired state vs. observed state** to locate where the rollout is blocked, fix the real cause, and verify safely.

## 1. Identifying the Symptom Accurately

Two symptoms are often lumped together yet require different handling:

| Symptom | What Is Happening | Evidence to Inspect |
| --- | --- | --- |
| Deployment rollout has not completed | New ReplicaSet has not reached enough updated and **Available** Pods as required | `kubectl rollout status`, `kubectl describe deployment`, new Pods, events |
| Old Pods stay `Running` and old ReplicaSet keeps `DESIRED > 0` | Controller may be **keeping old Pods to preserve availability** because new Pods are not ready | Old/new ReplicaSet replica counts, `maxSurge`, `maxUnavailable`, readiness |
| Old ReplicaSet scaled `DESIRED` to `0`, yet old Pods stay `Terminating` | Deletion was requested, but termination has not completed | `deletionTimestamp`, `finalizers`, events, node/kubelet, process lifecycle |
| Pods carrying the app label still run without belonging to the Deployment's ReplicaSet | Pods may belong to another workload, be manually created, or be orphaned | `metadata.ownerReferences`, ReplicaSet names, actual selector |

**Note:** Retaining old ReplicaSets with `DESIRED=0` is normal because Deployments keep revision history for rollbacks. Do not delete an old ReplicaSet merely because it shows up in `kubectl get rs`. A Pod's displayed `Terminating` status reflects ongoing deletion (usually with `deletionTimestamp`), not a distinct Kubernetes `status.phase`.

### How RollingUpdate Strategy Affects Old Pods

By default, a Deployment uses the `RollingUpdate` strategy:

- `maxSurge`: how many Pods may be created **above** desired replicas during an update; percentages round up.
- `maxUnavailable`: maximum Pods allowed to be **unavailable** during an update; percentages round down.
- `minReadySeconds`: how long a Pod must stay continuously Ready before counting as Available.
- `progressDeadlineSeconds`: deadline for the controller to observe progress; exceeding it records `Progressing=False` with reason `ProgressDeadlineExceeded`. It **does not auto-rollback** or stop the controller from reconciling.

For example, with `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`: during rollout, total Pods can rise to 4, while at least 3 Pods must remain available. If the new Pod stays `Pending` or `Ready=False`, the controller may retain all 3 old Pods. This is a primary reason a Deployment looks like it is "refusing to delete old Pods".

Do not conflate the client timeout `--timeout=60s` on `kubectl rollout status` with `progressDeadlineSeconds` inside the Deployment: one is a **client** wait timeout, while the other is a progress condition tracked by the **controller**. When a Deployment is `paused`, the controller suspends progress deadline checks while paused.

## 2. Top-Down Diagnostic Workflow

Assume namespace `demo` and Deployment `web`; substitute real names from your cluster:

```bash
NS=demo
DEP=web

# 1) Check targets, rollout status, and update settings.
kubectl -n "$NS" get deployment "$DEP" -o wide
kubectl -n "$NS" rollout status deployment/"$DEP" --timeout=60s
kubectl -n "$NS" describe deployment "$DEP"
kubectl -n "$NS" get deployment "$DEP" -o yaml

# 2) Read selector from Deployment; never guess selector from workload name.
kubectl -n "$NS" get deployment "$DEP" -o jsonpath='{.spec.selector.matchLabels}{"\n"}'

# 3) Compare new/old ReplicaSets and Pods, check owners and labels.
kubectl -n "$NS" get replicasets -o wide
kubectl -n "$NS" get pods -o wide --show-labels
kubectl -n "$NS" get events --sort-by=.lastTimestamp

# 4) Pick one failing new Pod and one remaining old Pod to inspect.
kubectl -n "$NS" describe pod <new-pod>
kubectl -n "$NS" get pod <old-pod> -o yaml
```

In the commands above, `<new-pod>` and `<old-pod>` are placeholders for actual names; do not type `< >` literally into the shell. To filter strictly to the target workload, read the **exact selector** from `.spec.selector` (including `matchExpressions` if present), then run `kubectl get pod -l 'app=web'` when the actual selector matches `app=web`. A namespace-wide list helps reveal auxiliary Pods and avoid confusing similarly labeled Pods.

If you lack permission to view objects, check your own RBAC permissions first:

```bash
kubectl auth can-i get deployments -n demo
kubectl auth can-i list pods -n demo
kubectl auth can-i get events -n demo
```

Never conclude "there are no Pods/events" when commands actually return `Forbidden`.

### Key Deployment Fields to Check

| Attribute | Diagnostic Meaning |
| --- | --- |
| `metadata.generation` and `status.observedGeneration` | If `observedGeneration` lags behind `generation`, the controller has not processed the new spec yet; displayed status may be stale |
| `spec.replicas` | Current desired Pod count; may be adjusted by HPA or config management tools |
| `status.updatedReplicas` | Number of Pods running the new template |
| `status.readyReplicas` / `status.availableReplicas` | Ready / Available Pods; `minReadySeconds` can cause these two numbers to differ |
| `status.unavailableReplicas` | Desired replicas not yet Available |
| `status.conditions` | `Progressing`, `Available`, `ReplicaFailure` with `reason` and `message` pinpoint the bottleneck |
| `spec.paused` | If `true`, the rollout is paused; decide when to `resume` |

Inspect conditions without dumping all YAML:

```bash
kubectl -n "$NS" get deployment "$DEP" \
  -o jsonpath='{range .status.conditions[*]}{.type}{"="}{.status}{" reason="}{.reason}{" message="}{.message}{"\n"}{end}'
kubectl -n "$NS" rollout history deployment/"$DEP"
```

`Available=True` **does not mean** the new update finished: the Deployment could still be serving entirely with old Pods. Always cross-check `updatedReplicas`, `availableReplicas`, old ReplicaSets, and `rollout status`.

### Decision Diagram

```mermaid
flowchart TD
    A[Deployment rollout incomplete] --> B{Did new ReplicaSet create Pods?}
    B -->|No| C[Check FailedCreate, quota, admission, replicas, pause]
    B -->|Yes| D{Are new Pods Available?}
    D -->|No| E[Read Pod conditions, events, logs, probes, and scheduling]
    D -->|Yes| F{Do old Pods still exist?}
    F -->|Old ReplicaSet still needs replicas| G[Compare strategy and availability budget]
    F -->|Pods stuck Terminating| H[Check finalizers, shutdown, and node]
    F -->|No| I[Verify rollout completion criteria]
    C --> J[Fix cause and observe reconcile]
    E --> J
    G --> J
    H --> J
    J --> A
```

## 3. When New Pods Are Not Created or Not Scheduled

The Deployment may report `ReplicaFailure=True` with a reason like `FailedCreate`, or the new ReplicaSet is created while its Pods stall in `Pending`.

| Common Symptom / Event | Cause to Verify | Remediation Direction |
| --- | --- | --- |
| `FailedCreate`, `exceeded quota` | Namespace exceeds `ResourceQuota` for Pods/CPU/memory | `kubectl describe resourcequota -n <ns>`; reduce requests reasonably or increase quota via ops workflow |
| `FailedCreate`, admission error | Validating/mutating webhook, policy, or invalid Pod spec | Read ReplicaSet/event message and fix manifest per policy; check webhooks if authorized |
| `FailedScheduling: Insufficient cpu/memory` | Nodes lack resources matching **requests** | Check requests/limits, capacity/allocatable, and nodes; add capacity or adjust verified requests |
| `untolerated taint`, `node affinity`, `pod affinity/anti-affinity` | Constraints match no eligible nodes | Compare `nodeSelector`, affinity, tolerations, topology spread, and node labels/taints |
| `unbound immediate PersistentVolumeClaims` | PVC is unbound or storage tier cannot provision | Inspect `kubectl describe pvc`, StorageClass, PV, and CSI events |
| No Pods despite `replicas > 0` | Deployment `paused`, mismatched selector/config, controller lagging spec | Check `spec.paused`, generations, conditions, and `kubectl describe rs` |

Branch-specific checks:

```bash
kubectl -n "$NS" describe replicaset <new-replicaset>
kubectl -n "$NS" describe pod <pending-pod>
kubectl -n "$NS" get resourcequota,limitrange
kubectl -n "$NS" get pvc
kubectl get nodes -o wide
kubectl describe node <eligible-node>
kubectl -n "$NS" get hpa
```

`kubectl top nodes` and `kubectl top pods -n "$NS"` (when Metrics Server is running) show live utilization, yet the scheduler decides primarily using **requests and allocatable**, not current CPU/RAM usage. If an HPA manages the Deployment, verify live replicas and HPA targets before scaling manually: the autoscaler may overwrite manual changes.

Concrete example: a Deployment has 3 replicas, `maxSurge: 1`, `maxUnavailable: 0`. The new Pod requests an extra `500m` CPU, but all nodes lack allocatable CPU headroom. The new Pod stays `Pending`; the 3 old Pods keep running because the controller must preserve at least 3 Available Pods. The priority fix is enabling the new Pod to schedule. Only consider raising `maxUnavailable` after confirming the system tolerates fewer serving instances during rollout.

## 4. When New Pods Run Yet Are Not Available

A `Running` Pod is not automatically `Ready`. Failing readiness probes can freeze a rollout even while the application process stays alive.

```bash
kubectl -n "$NS" describe pod <new-pod>
kubectl -n "$NS" logs <new-pod> -c <container-name> --tail=200
kubectl -n "$NS" logs <new-pod> -c <container-name> --previous --tail=200
kubectl -n "$NS" get pod <new-pod> -o jsonpath='{.status.containerStatuses}{"\n"}'
```

`--previous` is especially helpful right after a container restarts; no prior log exists if the container never restarted. For multi-container Pods, specify the exact `-c` because init containers, sidecars, and main containers can fail differently.

| State | Checks and Actions |
| --- | --- |
| `ImagePullBackOff` / `ErrImagePull` | Image/tag, registry endpoint, `imagePullSecrets` credentials, registry permissions, node DNS/proxy/egress |
| `CrashLoopBackOff` | Exit code, previous logs, command/args, environment, ConfigMap/Secret, OOMKilled, startup/liveness probes |
| `Running` but `Ready=False` | Does `readinessProbe` hit the right path/port, is the app listening, are DB/DNS/Service/NetworkPolicy dependencies working? |
| Pod flaps Ready then NotReady | CPU/memory pressure, dependency errors, overly strict probe, GC pauses, or unstable app bugs |
| Prolonged `ContainerCreating` | Volume mount, CSI, image pull, CNI, or node state; message/events pinpoint the stage |

**Distinguishing probes:** readiness governs whether the Pod receives Service traffic and counts as Ready; liveness can trigger container restarts; startup probe protects slow-starting apps from premature liveness kills. Do not delete probes to "force a green rollout"; fix the health endpoint or `initialDelaySeconds`, `timeoutSeconds`, `periodSeconds`, and `failureThreshold` based on observed boot timing.

If a health endpoint depends on a database or external API, network/DNS/NetworkPolicy errors may be the true cause. Use app logs, events, and permitted connectivity checks to separate app bugs from infrastructure issues.

## 5. When Old Pods Do Not Terminate

First determine whether **the ReplicaSet still wants to keep the old Pod or a deletion request has already been issued**.

```bash
kubectl -n "$NS" get replicasets -o wide
kubectl -n "$NS" get pod <old-pod> \
  -o jsonpath='{.metadata.name}{" owner="}{.metadata.ownerReferences[*].name}{" deleting="}{.metadata.deletionTimestamp}{" finalizers="}{.metadata.finalizers}{"\n"}'
kubectl -n "$NS" describe pod <old-pod>
kubectl -n "$NS" get pod <old-pod> -o yaml
```

### Case A: Old Pod Still Running, Not Yet Marked for Deletion

If the old ReplicaSet still has `DESIRED > 0`, retaining old Pods may strictly obey `maxUnavailable` while new Pods are not yet available. Prioritize fixing the new Pods, resolving capacity, or tuning the update strategy, then let the controller scale down the old ReplicaSet automatically. Do not manually delete old Pods without understanding the availability budget and why new Pods are unready.

If the old Pod's `ownerReferences` do not point to a ReplicaSet managed by this Deployment, inspect `ownerReferences` and Pod creation history. An object that "looks like an old Pod" may not belong to the active rollout; handle it via its actual owning controller.

### Case B: Old Pod Stuck in Terminating Too Long

When a Pod is deleted, the API sets `deletionTimestamp`, and kubelet on the node runs the termination sequence: executing any `preStop` hook, sending the stop signal to containers, waiting up to `terminationGracePeriodSeconds`, and forcefully killing anything still running. Some environments need extra time to detach volumes, tear down networking, or finish cleanup. Inspect:

1. **Deletion timestamp and grace period:** `deletionTimestamp`, `terminationGracePeriodSeconds`, Pod events, and actual elapsed `Terminating` time.
2. **Application and `preStop` hook:** is it hanging while draining connections, flushing work, or calling an unresponsive dependency? The hook consumes time from the termination budget.
3. **`metadata.finalizers`:** if non-empty, the resource may be waiting on a controller to complete cleanup. Identify the finalizer's owner and inspect that controller's logs/health.
4. **Node/kubelet:** check `kubectl get node` and `kubectl describe node` for `NotReady`, unreachable, resource pressure, or lost connection. A Pod on an unreachable node can linger in the API long after deletion was requested.
5. **Volumes and CSI:** check events for unmount/detach failures or an unresponsive storage driver, especially critical for stateful/writing workloads.

Example rollout and shutdown budget configuration for a web app:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      terminationGracePeriodSeconds: 40
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
            timeoutSeconds: 2
```

This manifest illustrates how `maxSurge`, `maxUnavailable`, `minReadySeconds`, deadlines, and Pod termination interact; adapt image, probe, and shutdown timings to your actual app. Raising `terminationGracePeriodSeconds` **does not** fix a `preStop` hook hung forever or an unresponsive node; diagnose the root cause first.

### When Should Force Deletion Even Be Considered?

`kubectl delete pod <pod> --force --grace-period=0` is a **last resort**. The API server can remove the Pod object **without guaranteeing** the process on a disconnected node has stopped. For workloads writing data, holding locks, or forbidding split-brain execution, two instances can end up running concurrently and corrupting state. Similarly, removing `finalizers` manually skips required cleanup. Only consider this after verifying node/process status, data impact, cleanup ownership, and recovery plans.

**PDB is not the default culprit:** a `PodDisruptionBudget` constrains voluntary evictions through the Eviction API, whereas Deployment/ReplicaSet rollouts are not blocked directly by PDBs the way `kubectl drain` can be blocked. When old Pods linger, check rollout strategy and readiness first; examine PDBs only when eviction/drain is involved.

## 6. Fixing Root Cause and Choosing Recovery Actions

| Verified Situation | Appropriate Action | Considerations |
| --- | --- | --- |
| New manifest has wrong image, port, probe, or env | Fix configuration at deployment source (GitOps/CI/CD/Helm), reapply, and watch new ReplicaSet | Avoid manual live-object edits if a reconciliation tool will overwrite them |
| New version is broken and must revert | Check `rollout history`, then use `kubectl rollout undo deployment/<name>` if old revision remains valid | Verify DB/schema compatibility and app state before rolling back |
| Scheduling headroom insufficient for `maxSurge` | Add capacity, trim justified requests, or consider `maxUnavailable` aligned with SLO | Raising `maxUnavailable` reduces serving replicas during updates |
| Deployment intentionally `paused` | After inspecting changes, run `kubectl rollout resume deployment/<name>` | Confirm right Deployment and pause reason before resuming |
| Old Pod stuck during graceful shutdown | Fix SIGTERM handling, hooks, grace period, or node/storage issue | Monitor live traffic and in-flight transactions; avoid immediate force delete |
| HPA continuously changes replicas | Inspect HPA targets, metrics, and scale events during rollout | Manual scaling may be overwritten by HPA or GitOps |

Common evidence-backed commands:

```bash
# Inspect revisions and details before deciding on rollback.
kubectl -n "$NS" rollout history deployment/"$DEP"
kubectl -n "$NS" rollout history deployment/"$DEP" --revision=2

# Use only after confirming the previous revision is a safe recovery target.
kubectl -n "$NS" rollout undo deployment/"$DEP"

# Resume only when the Deployment is paused and continuing is intentional.
kubectl -n "$NS" rollout resume deployment/"$DEP"
```

Do not randomly delete new Pods to "force" the controller to retry if the underlying template is still broken: the ReplicaSet will recreate Pods from the same template in an endless loop. Likewise, avoid altering `maxUnavailable` or scaling to 0 to clear old Pods without evaluating availability impact.

## 7. Verifying Desired State Has Been Restored

After fixing, observe until the controller reconciles the current generation and finishes the rollout:

```bash
kubectl -n "$NS" rollout status deployment/"$DEP" --timeout=5m
kubectl -n "$NS" get deployment "$DEP" -o wide
kubectl -n "$NS" get replicasets -o wide
kubectl -n "$NS" get pods -o wide
kubectl -n "$NS" describe deployment "$DEP"
```

Typical completion criteria:

1. `status.observedGeneration` has caught up to `metadata.generation`, and the Deployment is not unexpectedly paused.
2. `updatedReplicas` equals desired replicas; Ready/Available Pods meet targets, factoring in `minReadySeconds`.
3. Old ReplicaSets are down to `DESIRED=0` (unless a newer rollout/scale is underway), with no old Pods stuck `Terminating`.
4. Services still have ready endpoints, users can reach the app, and error/latency metrics have not degraded.
5. New error events have stopped appearing; rollout, capacity, probe, and node alerts are resolved or assigned to an owner.

For end-to-end validation, test live traffic through the Service/Ingress and inspect app metrics, since a successful `rollout status` only confirms Kubernetes-level conditions, not business logic correctness.

## 8. Practice Scenario

**Context:** Deployment `checkout` has `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`. After an image update, `kubectl rollout status` hangs; 3 old-version Pods remain `Running`, and 1 new Pod is `Pending`.

**Clues:** `kubectl describe pod <new-pod>` logs `FailedScheduling: 0/3 nodes are available: 3 Insufficient cpu`. The new ReplicaSet shows `DESIRED=1, READY=0`; the old ReplicaSet shows `DESIRED=3, READY=3`.

**Analysis:** There is no evidence old Pods are hung terminating. The new Pod cannot be scheduled; with `maxUnavailable: 0`, the controller preserves the old Pods to avoid reducing serving instances.

**Remediation:** Check CPU requests, node allocatable, and autoscaler capacity. Add nodes or adjust requests if backed by trustworthy measurements; then watch the new Pod transition `Pending → Running → Ready → Available`. Once availability is met, the controller progressively scales down the old ReplicaSet. If deploying under tight capacity is unavoidable, adjust `maxUnavailable` only after operations accepts the temporary availability reduction per SLO.

**Expected outcome:** rollout status succeeds, `updatedReplicas=3`, new Pods pass probes, old ReplicaSet reaches `DESIRED=0`, no Pods linger in `Terminating`, and Service requests succeed.

## 9. Preventing Recurrence

- Set **resource requests** from measured utilization; test rollouts with spare capacity covering `maxSurge`, accounting for affinity/topology and PVCs.
- Design readiness/startup/liveness probes to reflect real app behavior; calibrate timeouts against measured boot times.
- Handle `SIGTERM` in the app to drain connections/work within bounded time; measure shutdown duration to size grace periods properly.
- Set `progressDeadlineSeconds` higher than `minReadySeconds` and long enough for valid startup; alert on `ProgressDeadlineExceeded` and prolonged `Terminating` Pods.
- Keep deployments rollback-ready, manage configs via a single source of truth, and use staged rollouts for high-risk changes.
- Watch Deployment conditions, ReplicaSets, Pod events, nodes, PVCs, Service endpoints, and metrics together: a Deployment-level symptom often originates at a lower layer.

### Self-Check Questions

1. Why can three old Pods stay `Running` while one new Pod is created yet stays `Pending` under `maxUnavailable: 0`?
2. Which two pieces of metadata/state distinguish an old Pod retained by a ReplicaSet from a Pod requested for deletion yet stuck `Terminating`?
3. Does `ProgressDeadlineExceeded` trigger an automatic rollback? Does `--timeout` on `kubectl rollout status` serve the same function?
4. Why can force-deleting a Pod on a `NotReady` node be dangerous for stateful/writing workloads?
5. Beyond a successful `kubectl rollout status`, what must be verified on the Service and user experience?

### Official References

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): RollingUpdate strategy, progress conditions, rollback.
- [Kubernetes — Pod lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): Pod states, termination, stop signals, and grace periods.
- [Kubernetes — Debug running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/): events, logs, and container troubleshooting.
- [Kubernetes — Assigning Pods to Nodes](https://kubernetes.io/docs/concepts/scheduling-eviction/assign-pod-node/): node selectors, affinity, and scheduling constraints.
- [Kubernetes — Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/): distinguishing voluntary disruptions, PDBs, and controller-managed rollouts.
