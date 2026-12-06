# Stalled Updates, Unterminating Workloads, or Insufficient Available Replicas

In Kubernetes, a Deployment can continue existing while the application fails to serve traffic as expected. An update may remain stuck progressing, old Pods may stay in the `Terminating` state, or the number of Ready Pods may fall below the required replica count. These symptoms usually involve the rollout process, scheduling eligibility, health checks, resources, or Pod termination lifecycles.

When troubleshooting, trace desired state vs. actual state across each layer: Deployment, ReplicaSet, Pod, node, and container. The goal is to determine which condition the controller is waiting on, where the root cause sits, and which recovery action preserves both availability and data integrity.

## Learning Objectives

After this lesson, learners will be able to:

- Recognize the signs of stalled rollouts, stuck terminating Pods, and insufficient available replicas.
- Read Deployment, ReplicaSet, and Pod states, Events, and `Progressing`/`Available` conditions to isolate causes.
- Distinguish rollout configuration errors, readiness failures, scheduling failures, node issues, and Pod lifecycle faults.
- Execute controlled recovery workflows, evaluating the impact of scaling, rollbacks, force deletion, and finalizer handling.
- Verify application recovery via Available replica counts, live traffic checks, and observability signals.

## 1. Understanding Rollout Status and Availability

Kubernetes operates on a declarative model. Operators declare replica counts, images, configuration, and update policies in a Deployment. The Deployment controller reconciles desired vs. current state by creating or adjusting ReplicaSets; the ReplicaSet controller creates and deletes Pods to converge toward the requested replica count. The scheduler assigns unscheduled Pods to nodes, and kubelet on each node creates containers and runs probes.

Because multiple controllers and components collaborate, a Pod's `Running` state is not enough to conclude an application is ready. A Pod may have running containers yet fail readiness probes, stay excluded from EndpointSlices, or fail to process live requests.

### 1.1. Concepts to Distinguish

| Status or concept | Meaning | How to interpret during troubleshooting |
|---|---|---|
| Desired replicas | Replica count declared on Deployment or scale target | Count the controller is trying to reach |
| Ready | Pod passed container and Pod readiness conditions | Pod can receive traffic via Services if routing rules also align |
| Available | Pod has been continuously Ready for at least the Deployment's `minReadySeconds` | Condition used by Deployment to count available replicas |
| Updated replicas | Pods belonging to the new version's ReplicaSet | Indicates how many new-version Pods the rollout has created |
| Unavailable replicas | Replicas not yet meeting Deployment `Available` criteria | Shows the availability deficit during rollout |
| Terminating | Pod has been marked for deletion and is shutting down | Pod may still be running during its grace period or awaiting cleanup |
| Progressing | Deployment is making progress or recently underwent a rollout change | Inspect Reason and Message to see what the controller is waiting for |
| `ProgressDeadlineExceeded` | Deployment did not progress within its configured deadline | Signals a stalled rollout; the controller does not auto-rollback for this condition alone |

`Ready`, `Available`, and `Running` are not synonymous. For example, a Pod can be `Running` while its readiness probe returns HTTP 503; in that case, the Pod is not Ready and does not count as an available replica.

### 1.2. RollingUpdate vs. Recreate

Deployments support two standard update strategies:

- `RollingUpdate`: gradually brings up new-version Pods while scaling down old-version Pods within `maxSurge` and `maxUnavailable` bounds.
- `Recreate`: terminates old-version Pods before creating new-version Pods. This strategy introduces a service downtime window during version replacement.

Example `RollingUpdate` configuration:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: example/api:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

With four replicas, this config allows the Deployment to create at most one extra Pod above desired replicas and tolerate at most one unavailable replica during the update. When percentages are used, `maxSurge` rounds up and `maxUnavailable` rounds down. The default for both is typically 25%.

`maxSurge` requires extra capacity to run new Pods alongside old Pods. `maxUnavailable` permits temporarily fewer available replicas. If the cluster lacks CPU, RAM, quota, or scheduling slots for new Pods, the rollout stalls waiting on scheduling. If readiness fails, new Pods do not become Available and the controller may stop scaling down the old ReplicaSet.

`minReadySeconds` requires a Pod to stay Ready for that duration before counting as Available. `progressDeadlineSeconds` sets the maximum time the Deployment waits to see progress. Once exceeded, the Deployment reports `ProgressDeadlineExceeded`; operators must inspect the cause and choose a recovery action.

## 2. Identifying the Three Incident Categories

### 2.1. Stalled Updates

Common signs:

- `kubectl rollout status` waits indefinitely without finishing.
- Deployment reports condition `Progressing=False` with reason `ProgressDeadlineExceeded`.
- A new ReplicaSet was created, yet its `READY` count stays low or zero.
- New Pods are in `Pending`, `ImagePullBackOff`, `CrashLoopBackOff`, or `Running` without becoming Ready.
- `updatedReplicas` increases while `availableReplicas` fails to keep pace.

Root causes usually involve images or container specs, probes, resources, quotas, node selectors, affinity, taints/tolerations, PVCs, Secrets/ConfigMaps, or external dependencies. Even a small config mistake—such as changing the readiness probe port—can stop every new Pod from becoming traffic-eligible.

### 2.2. Unterminating Workloads

A Pod stuck in `Terminating` may be executing one of the following:

- Running a `preStop` hook before sending the process termination signal.
- Processing `SIGTERM` inside the container to finish in-flight requests or flush data.
- Waiting out `terminationGracePeriodSeconds`, after which kubelet sends `SIGKILL` to remaining processes.
- Waiting on a finalizer belonging to a controller or integration to complete cleanup.
- Unresponsive node or kubelet, container runtime failure, or incomplete volume detachment.

Pod deletion is a graceful process. The API server records the delete request by setting `deletionTimestamp`; kubelet on the node performs container teardown. Thus, Pods normally remain visible as `Terminating` briefly during shutdown.

Finalizers delay API object deletion until corresponding cleanup tasks finish. A stuck finalizer keeps an object alive even after containers stop. Removing finalizers arbitrarily can skip cleanup, stranding external resources or leaving data states inconsistent.

### 2.3. Insufficient Available Replicas

For instance, a Deployment requests four replicas yet only two Pods are Available. The Service may still serve if the remaining two Pods handle the load, but redundancy is degraded and another fault could cause an outage.

Causes to check:

- New Pods have not been created or scheduled onto nodes.
- Nodes lack CPU/RAM, ran out of ephemeral storage, are cordoned, or carry untolerated taints.
- `ResourceQuota` or `LimitRange` prevents the namespace from creating more resources.
- Image pull failures, container crashes, or configuration errors.
- Failing readiness probes, unmet `minReadySeconds`, or applications unable to reach dependencies.
- Unbound PVCs, volume attach/mount failures, or storage backend outages.
- Pods constrained by topology spread, anti-affinity, or zone rules when no matching slots remain.
- Autoscaler has not provisioned nodes, cannot expand the node pool, or hits infrastructure quotas.

Do not look solely at Pod counts. Determine which nodes hold them, each Pod's status, the Service's EndpointSlices, and real request-handling capacity.

## 3. Initial Diagnostic Workflow

Start by recording the namespace, Deployment, incident start time, latest changes, and user impact. Avoid changing multiple settings at once, which obscures root causes.

### 3.1. Checking Deployment and Rollout

```bash
kubectl get deployment -n production api
kubectl describe deployment -n production api
kubectl rollout status deployment/api -n production --timeout=30s
kubectl rollout history deployment/api -n production
```

Read `DESIRED`, `CURRENT`, `UP-TO-DATE`, `AVAILABLE`, strategy, and conditions. In `describe`, inspect `NewReplicaSet`, `OldReplicaSets`, Events, `Progressing`, and `Available`. If `rollout status` times out, that is only the observation command's timeout; it does not cancel the rollout.

### 3.2. Checking ReplicaSets and Pods

```bash
kubectl get rs -n production -l app=api
kubectl get pods -n production -l app=api -o wide
kubectl describe pod -n production <pod-name>
```

Compare old and new ReplicaSets to see which version owns each Pod. In `describe pod`, inspect Events, `Conditions`, `Container States`, `Last State`, restart counts, node, image, probes, and volumes. For a `Pending` Pod, inspect Events to separate resource shortages from selector/taint mismatches, quotas, or PVCs.

### 3.3. Checking Events and Logs

```bash
kubectl get events -n production --sort-by=.metadata.creationTimestamp
kubectl logs -n production <pod-name> -c api --tail=100
kubectl logs -n production <pod-name> -c api --previous --tail=100
```

`--previous` helps when a container has restarted and you need logs from the prior attempt. If the container never started, logs may not exist yet; rely on Events and Pod status instead.

Messages like `FailedScheduling`, `FailedMount`, `FailedAttachVolume`, `ErrImagePull`, `ImagePullBackOff`, `BackOff`, `Unhealthy`, or `FailedCreate` narrow the search rapidly. Note timestamps, as Events can be aggregated by count or expire according to cluster retention settings.

### 3.4. Checking Service and EndpointSlices

```bash
kubectl get service api -n production
kubectl get endpointslice -n production -l kubernetes.io/service-name=api
```

If Pods appear Ready yet lack matching endpoints, check the Service label selector, readiness gates, ports, and EndpointSlice conditions. Verify traffic actually reaches Pods and the application returns valid responses.

## 4. Handling Stalled Rollouts

Proceed from confirming the cause to making the smallest change that restores service.

### 4.1. New Pods Fail to Schedule

If Pods stay `Pending`, read Events and check node resources:

```bash
kubectl describe pod -n production <pod-name>
kubectl get nodes
kubectl describe node <node-name>
kubectl get resourcequota -n production
kubectl get pvc -n production
```

Compare CPU/RAM requests against available capacity, and check taints, node selectors, affinity, topology spread, quotas, and PVC status. If node pools lack capacity, add nodes or adjust requests only after confirming actual usage. Never slash requests arbitrarily just to schedule Pods if doing so starves them at runtime.

### 4.2. Image or Container Startup Failures

For `ErrImagePull` or `ImagePullBackOff`, verify the image name, tag, registry, `imagePullSecrets`, permissions, and node network connectivity. For `CrashLoopBackOff`, inspect current and `--previous` logs, exit codes, commands, args, environment variables, ConfigMaps, Secrets, and dependencies.

If the new image is broken, restore the last known working version or fix the image reference. Never bulk-delete Pods to fix image errors, as the ReplicaSet simply recreates Pods using the same broken spec.

### 4.3. Failing Readiness Probes

The readiness probe determines whether a container can accept traffic. The liveness probe determines whether a container must be restarted; the startup probe gives an application time to initialize before liveness/readiness are evaluated. Misconfigured paths, ports, schemes, timeouts, or thresholds can keep Pods unready.

For example, if an app takes 45 seconds to load data while probes start too early with a short failure threshold, containers may restart repeatedly or never become Ready. Verify actual startup duration, app logs, and health endpoints before tuning probes. Do not turn readiness into a sprawling dependency check where one flaky downstream dependency pulls all Pods out of rotation unnecessarily.

### 4.4. Updating Rollout Configuration

Once the application is fixed and the new configuration is validated, update the Deployment per your team's configuration workflow. For example, updating an image:

```bash
kubectl set image deployment/api api=example/api:v3 -n production
kubectl rollout status deployment/api -n production --timeout=5m
```

If you need to halt further rollout changes during investigation, you can pause the rollout:

```bash
kubectl rollout pause deployment/api -n production
```

Once configuration is verified and ready to proceed:

```bash
kubectl rollout resume deployment/api -n production
```

Pausing halts only new rollout progression on that Deployment; it does not stop running applications or freeze the cluster. When managing manifests via GitOps or automated deployment systems, coordinate updates in the authoritative source so external controllers do not overwrite manual edits.

### 4.5. Rolling Back When a New Version Causes Errors

When you confirm the prior version was stable and rollout history retains the right revision:

```bash
kubectl rollout history deployment/api -n production
kubectl rollout undo deployment/api -n production
kubectl rollout status deployment/api -n production --timeout=5m
```

You can target a specific revision after inspecting history and confirming the right version:

```bash
kubectl rollout undo deployment/api --to-revision=3 -n production
```

Rollback creates a new revision reverting the Deployment template to the earlier revision. It does not automatically roll back database data, schemas, or state outside the Deployment. Before rolling back, verify backward compatibility between the older app version and current data state. If the cause lies in a Secret, PVC, quota, or node, rolling back the image will not solve it.

## 5. Handling Unterminating Pods

### 5.1. Determining What the Pod Is Waiting On

```bash
kubectl get pod <pod-name> -n production -o yaml
kubectl describe pod <pod-name> -n production
kubectl get pod <pod-name> -n production -o jsonpath='{.metadata.deletionTimestamp} {.metadata.finalizers} {.spec.nodeName}'
```

Inspect `deletionTimestamp`, `finalizers`, `terminationGracePeriodSeconds`, `preStop`, the assigned node, Events, and volume state. If the Pod sits on an active node, check whether the process received `SIGTERM` and completed cleanup. If the node lost connectivity, verify node and container runtime health before assuming the Pod stopped.

### 5.2. Handling Graceful Termination

Applications should handle `SIGTERM`, stop accepting new requests, safely complete or reject in-flight requests, close connections, and flush required data. A `preStop` hook can run preparatory steps, though hook duration counts toward the grace period budget. If the application needs more time, adjust `terminationGracePeriodSeconds` based on measured and tested shutdown times.

Excerpt from a Deployment Pod template `spec`:

```yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: api
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
```

This is an illustrative example only. `sleep` does not drain requests by itself; the application needs proper shutdown and readiness handling. If `preStop` or shutdown hangs, diagnose the hang rather than raising the grace period indefinitely.

### 5.3. Checking Finalizers and Owning Components

If a Pod carries a finalizer, identify which controller or integration added it and what cleanup it performs. Check whether that controller is running, its API permissions, controller logs, and any external resources awaiting cleanup. Restoring the controller or letting cleanup finish is usually the safest path.

Consider manually removing a finalizer only after confirming cleanup is complete or having a plan for leftover resources. Stripping finalizers prematurely can leave volumes, network addresses, cloud resources, or application state leaked or inconsistent.

### 5.4. Force Deletion as a Last Resort

The following command instructs the API server to remove the Pod object immediately without waiting for the grace period:

```bash
kubectl delete pod <pod-name> -n production --grace-period=0 --force
```

Force deletion does not prove the container process actually stopped on the node. If the node is partitioned or kubelet missed the request, the old process may continue running while a controller spawns a replacement Pod on another node. For workloads writing data or consuming messages, this can lead to two active instances, duplicate writes, or state corruption.

Use force deletion only after confirming the node is no longer running the workload—or after isolating/fencing the node—and assessing data risk. For stateful workloads, be especially cautious regarding volume detachment, fencing, and single-writer guarantees. Never use force deletion to bulk-clear `Terminating` Pods.

## 6. Restoring Available Replica Counts

### 6.1. Assessing the Deficit and Impact

```bash
kubectl get deployment api -n production
kubectl get pods -n production -l app=api -o wide
kubectl get endpointslice -n production -l kubernetes.io/service-name=api
```

Record `Desired`, `Ready`, `Available`, and active endpoint counts. Check whether the fault affects all zones or just one node/zone. If only one Pod remains Ready, evaluate current load and fault tolerance before making further changes.

### 6.2. Selecting the Recovery Action

| Confirmed cause | Typical appropriate action | What to verify |
|---|---|---|
| Node capacity shortage | Add nodes or capacity; check autoscaler and quotas | New Pods schedule without overloading existing nodes |
| Readiness failing due to config | Fix verified probe or app configuration | Pods stay Ready stably and endpoints update |
| Broken image or release | Fix image or roll back | Working version is compatible with current data and dependencies |
| Unbound PVC or mount error | Inspect StorageClass, PV, CSI, and storage backend | Volume attaches to right node; data remains intact |
| Node `NotReady` | Recover node or drain/migrate workload per procedure | Confirm process and volume states on the failing node |
| Quota or policy blocking Pod creation | Adjust quota/policy after verifying limits and permissions | Pods are created within resource budgets |
| Unsatisfiable anti-affinity or topology | Review distribution rules and per-zone capacity | Changes still meet fault-tolerance and zone requirements |

You can temporarily scale up capacity when cluster resources allow:

```bash
kubectl scale deployment/api --replicas=5 -n production
```

Scaling helps only when the deficit's cause is understood and cluster capacity exists. If Pods fail readiness due to an application bug, adding replicas spawns more broken Pods and puts extra load on dependencies. When HPA is active, manual replica edits may be overridden by the autoscaler; check HPA config and source metrics.

### 6.3. Distinguishing Deployment Strategy from PodDisruptionBudget

A `PodDisruptionBudget` (PDB) limits how many Pods can be disrupted during voluntary disruptions via the Eviction API, such as standard node drains. A PDB does not guarantee a Deployment always maintains full replicas under every condition, nor does it replace `maxUnavailable` in `RollingUpdate`.

During rollouts, the Deployment controller manages old/new Pod counts according to the Deployment's update strategy. Therefore, to bound availability drops during rollouts, configure `maxUnavailable` and `maxSurge` appropriately. PDBs remain essential for drains/evictions, but operators must understand their exact scope.

Example PDB:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: api-pdb
  namespace: production
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: api
```

This PDB requires at least three matching Pods to remain available during PDB-protected evictions. Ensure the selector accurately matches the workload and `minAvailable` is achievable given actual replica counts and topology. A PDB can cause `kubectl drain` to wait or fail if no further Pods can be evicted.

## 7. Sample Troubleshooting Scenarios

### Scenario A: Rollout Stops on One New Pod

Deployment `checkout` has four replicas. After an image update, `kubectl rollout status` keeps waiting. `kubectl get pods` shows three old Pods Ready and one new Pod in `CrashLoopBackOff`. Events show the container exited with an error; `--previous` logs show the application is missing environment variable `PAYMENT_ENDPOINT`.

Resolution:

1. Record the running revision and image; verify the three old Pods are still serving and load remains within capacity.
2. Inspect configuration sources, Secrets/ConfigMaps, and manifests for the new release.
3. Fix the configuration reference or roll back if immediate recovery is needed.
4. Monitor rollout status, `Available` replicas, and EndpointSlices.
5. Once stable, audit the pipeline to prevent missing configuration from shipping again.

### Scenario B: Old Pod Remains Terminating for a Long Time

A Deployment has an old Pod stuck in `Terminating` after a rollout. The Pod has a `deletionTimestamp`, the node is Ready, and no finalizers are present. `describe` shows termination is waiting. Application logs show the process waiting on a long-running request to finish; `preStop` also consumes time.

Resolution:

1. Inspect request processing times, draining behavior, and `SIGTERM` handling in the app.
2. Confirm Services stop routing new requests to the Pod once readiness turns false.
3. Wait for graceful shutdown within configured limits; adjust grace period after testing if necessary.
4. Monitor new Pods and `Available` replicas to ensure termination does not starve serving capacity.
5. Improve shutdown handling and bound request timeouts so future rollouts finish on time.

### Scenario C: Insufficient Replicas After Rollout

A Deployment requests six replicas yet only four Pods are Available. Two new Pods stay `Pending`. Events report `Insufficient cpu` and remaining nodes fail node affinity. Cluster Autoscaler adds no nodes because the node pool hit its max limit.

Resolution:

1. Confirm current load, headroom, and active resource limits.
2. Inspect node pools, infrastructure quotas, and Pod requests.
3. Expand the node pool or adjust limits after reviewing cost and regional availability.
4. Adjust requests or affinity only if metrics show current values are inaccurate and fault-tolerance requirements remain satisfied.
5. Monitor Pods scheduling, transitioning to Ready/Available, and confirming the Service has full endpoints.

## 8. Post-Recovery Verification

Do not wrap up simply because a rollout command returned success. Verify both Kubernetes state and application behavior:

- Deployment has the expected `availableReplicas` and condition `Available=True`.
- New ReplicaSet holds the expected Pod count; no broken or stuck `Terminating` Pods remain.
- Pods stay Ready smoothly past `minReadySeconds`, with no abnormal restart increases.
- EndpointSlices contain valid endpoints and traffic reaches Pods.
- Metrics for error rates, latency, saturation, and queue depth return to normal baselines.
- Logs show no lingering startup, mount, probe, or dependency errors.
- Backups, volumes, and data are verified if the incident involved stateful workloads.
- Autoscalers, quotas, node pools, and rollout configs have returned to expected operating states.

Document the timeline, root cause, impact, actions taken, any rollback or force-delete decisions, and follow-up items. This record separates the initial cause from any side effects introduced during recovery.

## 9. Preventing Recurrence

- Configure readiness, liveness, and startup probes around real application behavior; test probes under load and during dependency failures.
- Set `maxSurge`, `maxUnavailable`, `minReadySeconds`, and `progressDeadlineSeconds` relative to replica counts, capacity, and SLOs.
- Reserve capacity headroom for rollouts, autoscaling, and node failures; monitor quotas and node pool limits.
- Design applications to handle `SIGTERM`, drain traffic, close connections, and flush data within bounded shutdown windows.
- Keep `preStop` hooks short and purposeful; measure shutdown duration instead of guessing grace periods.
- Test PVCs, CSI, backup/restore, fencing, and node-loss procedures for stateful workloads.
- Use appropriate PDBs for evictions/drains and remember PDBs do not replace `RollingUpdate` policies.
- Use canary or small-batch rollouts with clear stop/rollback criteria for high-risk releases.
- Alert when Available replicas drop below threshold, rollouts exceed deadlines, Pods stay `Terminating`, or endpoints drop unexpectedly.
- Retain sufficient rollout history for rollbacks and govern changes via an authoritative configuration source.

## 10. Common Mistakes

- **Treating Running Pods as ready Pods.** Always verify `Ready`, `Available`, and live endpoints.
- **Checking only the Deployment and ignoring ReplicaSets and Pods.** Those lower layers show whether the rollout is stuck at creation, scheduling, startup, or readiness.
- **Scaling up replicas before knowing the cause.** This can increase load on failing dependencies or create more broken Pods.
- **Repeatedly deleting Pods to cure `CrashLoopBackOff`.** Controllers recreate Pods with the same unfixed configuration.
- **Force-deleting Pods before isolating the node.** Old processes may still be running and conflict with new replicas.
- **Stripping finalizers just to clean up the list.** External cleanup may still be incomplete.
- **Using PDBs to control rollouts.** `RollingUpdate` requires `maxUnavailable` and `maxSurge`.
- **Rolling back without checking data schemas.** Older app versions may be incompatible with data mutated by the newer version.
- **Checking only `rollout status`.** Applications can reach full replicas yet still fail at the Service, dependency, or request-quality layer.

## 11. Self-Check Questions

1. Why can a Pod in the `Running` state still fail to count as `Available`?
2. How do `maxSurge` and `maxUnavailable` affect Pod counts during a `RollingUpdate`?
3. When a Deployment reports `ProgressDeadlineExceeded`, does that mean the controller automatically rolled back?
4. List common reasons a Pod remains in `Terminating` for an extended period.
5. Why does force-deleting a Pod on a disconnected node pose risks for stateful workloads?
6. Which operations does a PDB protect, and why does it not replace a Deployment's `maxUnavailable`?
7. When new Pods sit `Pending` with `Insufficient cpu`, what should be checked before lowering resource requests?

## 12. Hands-On Exercise

Deploy a four-replica Deployment and matching Service in a test namespace. Introduce a controlled faulty image or broken readiness probe in a new version to observe a stalled rollout.

1. Record Deployment, ReplicaSet, Pod, Events, and EndpointSlice state before updating.
2. Change the image or probe configuration, then observe `kubectl rollout status`, conditions, and `Available` replicas.
3. Identify at which stage the new Pods fail: scheduling, image pull, container startup, or readiness.
4. Recover by fixing the configuration or rolling back; document the commands and rationale.
5. In the test namespace, deploy an application handling `SIGTERM` with a fixed shutdown delay and observe the `Terminating` Pod. Compare behavior against the grace period.
6. Create a PDB and drain a test node to observe eviction limits; document the difference between PDBs and `RollingUpdate` policies.
7. Produce a post-recovery verification checklist covering `Available` replicas, endpoints, request errors, latency, and logs.

Perform force deletions or simulated node losses only in recoverable test environments. Your report should clearly state the criteria for choosing to wait, fix configuration, roll back, scale, or intervene on a node.
