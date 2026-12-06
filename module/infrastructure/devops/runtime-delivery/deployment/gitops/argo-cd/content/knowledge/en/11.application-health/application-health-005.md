# Determining the Impact of Readiness, Rollout, and Kubernetes Conditions

When Argo CD reports an application as `Progressing` or `Degraded`, the cause often lies in the convergence process Kubernetes is performing: new Pods are not yet Ready, replicas are not yet Available, the controller has not observed the new configuration, or the rollout has exceeded its progress deadline. To troubleshoot accurately, you need to connect Pod state to workload status and the health criteria Argo CD uses.

This lesson belongs to the **Application Health** chapter of module **DEVOPS_ARGO_CD**, focusing on how to read readiness, rollouts, and conditions. Deployment is the primary example; other workload kinds or Custom Resources must be evaluated according to their respective controller contracts.

## 1. Chain of impact from Pod to application health

```mermaid
flowchart LR
    A[Git changes Pod template] --> B[Deployment controller processes rollout]
    B --> C[New Pod created and starts]
    C --> D[Readiness and readiness gates]
    D --> E[Ready replicas]
    E --> F[minReadySeconds and Available replicas]
    F --> G[Deployment status and conditions]
    G --> H[Argo CD health assessment]
```

This is a data and control relationship, not an instantaneous action. Each layer takes time to observe and update. Configuration matching Git can coexist with unmet health because the controller is still creating and evaluating the workload.

Separate three conclusions:

- **Manifests match:** desired and live configurations have converged within comparison scope.
- **Rollout meets criteria:** the workload has deployed Pods according to its target state and strategy.
- **Application serves properly:** real usage flows have been verified.

This lesson focuses on the second layer and the Kubernetes signals supplied to Argo CD.

## 2. Running, ContainersReady, and Ready are not synonymous

Pod phases such as `Pending` or `Running` are a lifecycle summary. Conditions express finer-grained state. A Pod in the Running phase can still be unready.

Conditions commonly inspected:

| Condition | Investigation question |
|---|---|
| `PodScheduled` | Has the Pod been placed on a node? |
| `Initialized` | Have required init container steps completed? |
| `ContainersReady` | Have the required containers met readiness criteria? |
| `Ready` | Has the Pod met its overall readiness criteria? |

If `readinessGates` are configured, the Pod also requires those custom conditions to be `True`. When a required condition is absent, it is not treated as satisfied. Thus, containers may be Ready while the Pod is not Ready because an external gate has not completed. [Pod Lifecycle and readiness gates](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-readiness).

Illustrative abbreviated status:

```yaml
status:
  phase: Running
  conditions:
    - type: ContainersReady
      status: "True"
    - type: platform.example.com/traffic-attached
      status: "False"
    - type: Ready
      status: "False"
```

You must locate the component responsible for updating the `traffic-attached` gate, rather than only tweaking the container's HTTP readiness probe.

## 3. Readiness, liveness, and startup have different impacts

| Probe | Objective | How to interpret failure |
|---|---|---|
| Readiness | Determines container/Pod readiness to serve | Pod may be removed from ready backends under the standard Service model |
| Liveness | Detects states requiring container restart | After the failure threshold, kubelet may restart the container |
| Startup | Gives the app startup time under its own criteria | Liveness/readiness probes wait for startup to pass when configured |

Readiness failure by itself is not a request to restart the container. An overly aggressive liveness probe can create a restart loop where the application never finishes starting up. [Kubernetes Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Illustrative snippet for an app providing matching endpoints:

```yaml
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
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

This is an illustrative contract of the sample app, not a universal set of standard paths for every image. Before adopting it, verify actual endpoints, ports, overhead, and response semantics.

### Do not optimize merely to make probes green

If `/readyz` always returns success the instant a socket opens, the signal may precede real serving capability. If it demands every optional dependency be healthy at all times, a minor blip can drop every Pod from traffic.

Have the application team define readiness around the Pod's assigned request-handling capability, with appropriate timeouts and resource bounds. Probe changes should be reviewed as deployment behavior changes, not just minor YAML tweaks.

## 4. Ready replicas differ from Available replicas

Deployment exposes counts serving distinct questions:

| Field | How to read |
|---|---|
| `spec.replicas` | Desired number of Pods |
| `status.replicas` | Number of replicas reported within Deployment's management scope |
| `status.updatedReplicas` | Number of replicas matching the target Pod template |
| `status.readyReplicas` | Number of Ready replicas |
| `status.availableReplicas` | Number of replicas meeting Available criteria |
| `status.observedGeneration` | Generation processed/observed by the controller |

These fields do not necessarily match during a rollout. Read them according to the API definition and active strategy instead of looking only at total Pod count. [Deployment API](https://kubernetes.io/docs/reference/kubernetes-api/apps/deployment-v1/).

`minReadySeconds` sets how long a new Pod must remain Ready without any container crashing to be considered Available. Consequently, a newly Ready Pod may not count toward Available immediately.

Hypothetical example for a Deployment wanting three replicas with `minReadySeconds: 20`:

```text
t0: Third Pod not Ready yet → ready 2, available 2

t1: Third Pod just became Ready → ready 3, available may still be 2

t2: Required ready duration reached → available 3
```

When seeing Argo CD still waiting on availability during this window, check the timing configuration before concluding the controller is stuck.

## 5. Rollout is a process of transitioning replica sets

A Deployment typically triggers a rollout when the Pod template changes, such as image, env vars, or annotations/labels inside `spec.template`. Scaling replicas alone does not create the same Pod template revision change.

The RollingUpdate strategy has two key parameters:

```yaml
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxUnavailable: 0
    maxSurge: 1
```

In a three-replica example, this configuration expresses the goal of preserving availability while allowing one extra replica for gradual replacement. If the new Pod fails to become Ready, the rollout can keep old Pods running while failing to complete the new revision.

Hypothetical snapshot:

| Replica set | Count | State |
|---|---|---|
| Old ReplicaSet | `3` | Available |
| New ReplicaSet | `1` | Container running but not Ready |
| Deployment desired | `3` | New version target not met |

The service may keep serving via the old version, yet the new rollout has not completed. "Three Pods are still healthy" does not prove three Pods of the new version are deployed.

This is reasoned from an illustrative snapshot and strategy; cross-check actual replica counts, revisions, and events in real situations. [Deployment RollingUpdate](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-update-deployment).

### Cluster capacity is a constraint on strategy

If using `maxUnavailable: 0` when a new Pod is needed while quota or node capacity is exhausted, the rollout can stall. Lowering health criteria does not create cluster capacity. Inspect requests, quota, scheduling, and availability goals before altering strategy.

Similarly, slow-terminating old Pods can delay rollout completion or continue holding resources. Read termination behavior, app lifecycle, and replica states instead of only counting newly created Pods.

## 6. Generation tells whether status is fresh

When spec changes, `metadata.generation` represents the resource's configuration generation. The controller reports `status.observedGeneration` to show which generation it has observed under that resource's contract.

Illustrative snapshot:

```yaml
metadata:
  generation: 12
status:
  observedGeneration: 11
  availableReplicas: 3
```

The Available count may still reflect the previous configuration. It should not yet be used to assert generation `12` is complete. For Deployments, Argo CD treats a controller lagging behind generation as a reason to wait on the rollout.

For CRDs, not every controller publishes or handles `observedGeneration` identically. Health checks must read the exact status contract, avoiding treating a leftover `Ready=True` from an old configuration as confirmation of a new one. [Health and observedGeneration guide](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#using-k8s-observedgeneration-field).

Do not manually edit status to force generations to match. That is controller-observed state; investigate why the controller has not processed or reported the new state.

## 7. Reading conditions by type, status, reason, and message

A condition typically includes:

```yaml
- type: Progressing
  status: "False"
  reason: ProgressDeadlineExceeded
  message: ReplicaSet did not make sufficient progress
```

Read it in four parts:

1. `type`: which state is being reported?
2. `status`: is that condition true, false, or unknown?
3. `reason`: classification reason code.
4. `message`: concrete context aiding investigation.

Do not collapse all conditions into a single "healthy" boolean. For Deployment:

| Signal | Interpretation to check |
|---|---|
| `Available=True` | Has availability per Deployment criteria; does not prove the new rollout finished |
| `Progressing=True` | May be making progress or already complete; inspect reason |
| `Progressing=False`, deadline reason | Rollout failed to progress within the configured threshold |
| `ReplicaFailure=True` | Issue such as failing to create replicas; check reason/message/events |

For example, `Progressing=True` with `NewReplicaSetAvailable` differs from `Progressing=True` with `ReplicaSetUpdated`. Same status value, different rollout phase. [Deployment conditions](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#deployment-status).

## 8. progressDeadlineSeconds is a progress failure signal

`progressDeadlineSeconds` sets the threshold for Deployment to report that the rollout is not progressing sufficiently per controller mechanics. Once exceeded, the condition can report `ProgressDeadlineExceeded`.

What not to infer:

- Reaching the deadline does not make Kubernetes automatically revert to the old image.
- You should not wait for the deadline to expire before investigating obvious errors like a missing image.
- Increasing the deadline will not fix a wrong readiness path or missing quota.
- Command timeouts do not carry the same meaning as a Deployment progress deadline.

Kubernetes surfaces the condition when a rollout stalls; the controller can still resume and recover once the root cause is fixed. [Deployment progress deadline](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment).

Set deadlines based on measured startup duration, rollout pace, and real conditions. For `minReadySeconds`, check valid API values and allow enough time for required steps. Do not pick arbitrary numbers and treat every deadline breach as an infrastructure bug.

### Distinguishing three time limits

| Time limit | Who uses it? | What expiration means |
|---|---|---|
| Probe timeout/failure threshold | Kubelet and probe | Single check or series failed per probe settings |
| Deployment progress deadline | Deployment controller | Reports rollout progress failed to meet expectations |
| Wait command timeout | CLI/pipeline | Client stopped waiting; does not mean cluster work stopped |

Do not raise all three simultaneously just to "wait long enough" without knowing which step is stuck.

## 9. How does Argo CD interpret Deployment status?

In the built-in Deployment health check of the current stable codebase, key branches include:

- A paused Deployment is evaluated as paused/suspended.
- Generation not yet observed by the controller causes health to wait.
- A progress deadline condition is a Degraded signal.
- Insufficient new-template replicas, remaining old replicas, or missing availability can keep health Progressing.
- Once corresponding checked criteria pass, health becomes Healthy.

This describes logic per inspected source; cross-check your installed Argo CD version and any custom health overrides. [Argo CD Deployment health source](https://github.com/argoproj/argo-cd/blob/stable/gitops-engine/pkg/health/health_deployment.go).

Argo CD does not directly call each Pod's HTTP readiness endpoint to derive Deployment health; it uses resource data and health logic. To explain a waiting message, trace it to the specific Deployment field and down to the ReplicaSet/Pod causing that field state.

A historical failing old Pod or unrelated child resource does not govern parent health solely by appearing in the UI tree. Conversely, if parent status fails to surface a critical child failure, revisit the health contract rather than relying solely on node colors.

## 10. Top-down investigation method

### Step 1: pin down the exact version under observation

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
kubectl get deployment payments -n payments-staging -o yaml
```

Cross-check revision, image, and Pod template. If Git had rapid successive commits, replica counts in a snapshot may belong to a different convergence wave than the one you are investigating.

### Step 2: read rollout and conditions

```bash
kubectl rollout status deployment/payments -n payments-staging --timeout=60s
kubectl describe deployment payments -n payments-staging
kubectl get replicasets -n payments-staging
```

`kubectl rollout status` tracks rollout progress, though note a newer rollout can supersede it mid-watch. When concluding on a specific revision, coordinate deployment timing and command options per your verification workflow. [kubectl rollout status](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_status/).

### Step 3: identify which Pods belong to the new set

```bash
kubectl get pods -n payments-staging -l app=payments -o wide
kubectl get pods -n payments-staging -l app=payments --show-labels
```

Label `app=payments` is an example; substitute the real selector. Use owner references, ReplicaSet, and actual images to separate old and new Pods. Total Pod count in a namespace does not prove a Deployment's progress.

### Step 4: read failures of the specific Pod

```bash
kubectl describe pod POD_NAME -n payments-staging
kubectl logs POD_NAME -n payments-staging -c api
kubectl logs POD_NAME -n payments-staging -c api --previous
kubectl get events -n payments-staging --sort-by=.metadata.creationTimestamp
```

Replace Pod/container with real targets. `--previous` helps when a prior container instance exited; not every Pod has previous logs. Events have retention limits and are not a complete audit log of every change.

## 11. Reasoning from illustrative snapshots

Assume desired replicas is `3`:

| Snapshot | Key data | Next question |
|---|---|---|
| A | generation `10`, observed `9`, available `3` | Has the controller processed the new spec yet? |
| B | observed is current, updated `1`, total `4`, available `3` | Why is the new Pod preventing rollout from advancing? |
| C | updated `3`, ready `3`, available `2` | Is it waiting on minReadySeconds or is one Pod unstable? |
| D | available `3`, updated `1`, old Pods still serving | Does current availability come from the old version? |
| E | reason `ProgressDeadlineExceeded` | Is the stall caused by image, probe, quota, or dependency? |

These rows are hypothetical data for reading practice, not mandatory output from every rollout. For each snapshot, state what is proven and what lacks evidence; avoid guessing causes from a single number.

## 12. Do not apply Deployment rules unchanged to every workload

StatefulSets have ordering, stable identities, and distinct update strategies. `partition` can intentionally hold part of the Pods on a prior version; `OnDelete` behaves differently from RollingUpdate. Any expectation that "updated must equal all replicas" must be evaluated within the declared strategy. [StatefulSets update strategies](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/#update-strategies).

DaemonSets require checking updates across eligible nodes, while Jobs focus on completion/failure rather than continuous serving. For Custom Resources, a Ready condition only carries meaning per the operator's contract.

This lesson does not require forcing every resource into one status model. What must stay consistent is knowing which state the controller reports, which generation it belongs to, and how Argo CD interprets it.

## 13. Lab: observing Ready, Available, and a blocked new rollout

Practice in a lab namespace you manage. The illustrative image can be swapped for an equivalent internal HTTP server. Pin immutable artifacts if your lab policy demands exact reproducibility.

Baseline Deployment in Git:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rollout-health-lab
  namespace: gitops-rollout-lab
spec:
  replicas: 2
  minReadySeconds: 15
  progressDeadlineSeconds: 120
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: rollout-health-lab
  template:
    metadata:
      labels:
        app: rollout-health-lab
      annotations:
        lab.example.com/revision: v1
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          command:
            - /bin/sh
            - -c
            - sleep 20; exec nginx -g 'daemon off;'
          ports:
            - name: http
              containerPort: 80
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
```

The startup sleep intentionally creates an observation window, not a recommendation to inject sleep into production apps. `nginx:stable-alpine` is an illustrative lab tag; use an image permitted in your lab environment.

Create an Application pointing to the Git directory containing the Deployment with destination `gitops-rollout-lab`, manual sync, and proper namespace creation. Ensure the cluster has capacity for two base replicas and one surge replica.

### Run A: observe startup and availability

Start sync and take consecutive snapshots:

```bash
argocd app get rollout-health-lab --refresh
kubectl get deployment rollout-health-lab -n gitops-rollout-lab -o yaml
kubectl get pods -n gitops-rollout-lab -l app=rollout-health-lab
```

Record timestamps for: container start, startup passing, Pod Ready, and Deployment `availableReplicas` reaching `2`. The wait before Available must be explained by `minReadySeconds` and observation progress, not by the sleep duration alone.

### Run B: create a rollout with broken readiness

Change in Git:

```diff
-        lab.example.com/revision: v1
+        lab.example.com/revision: v2
```

At the same time, change only the **readinessProbe** path:

```diff
           readinessProbe:
             httpGet:
-              path: /
+              path: /definitely-missing-readiness-path
```

Keep `startupProbe` at `/`. That way the new Pod can start up successfully yet fail readiness per the intentionally broken config. With default nginx, confirm your test path does not exist in your lab image/config.

Review and sync, then check:

- Have the new ReplicaSet and new Pod appeared?
- Are the old Pods still Available?
- How do Updated, Ready, and Available differ?
- How do conditions change when progress stalls?
- Which field is the Argo CD message waiting on?

Do not require the entire operation to finish successfully before observing; the operation may still be waiting on health. Relying only on resources being applied is insufficient to conclude the rollout succeeded.

### Run C: fix with traceability

Restore the readiness path to `/` in Git, make a clean commit, and sync per lab workflow. Verify the new generation is observed, replicas from the fixed template reach availability, and old replicas are cleaned up per strategy.

If multiple rollouts occurred sequentially, identify explicitly which ReplicaSet belongs to the broken revision and which belongs to the fixed revision; do not just call one "the latest" without its revision.

## 14. Choosing action by root cause

| Evidence | Action to evaluate |
|---|---|
| Pod Pending due to quota or requests | Address capacity/quota or adjust resource requests with evidence |
| Startup takes longer than measured threshold | Tune startup probe based on real behavior |
| Wrong readiness path/port | Fix probe contract in Git source |
| Readiness valid but dependency failing | Fix dependency or design degraded serving mode |
| Container restarts due to liveness | Inspect root cause and probe suitability |
| Available low during minReadySeconds | Continue observing the valid stabilization window |
| Old replicas not terminating | Inspect termination, lifecycle, and controller progress |
| Status lags behind generation | Investigate controller and observation data |
| DeadlineExceeded | Fix cause of stalled progress; do not treat as auto-rollback |

Relaxing readiness criteria just to make Argo CD green can route unready Pods into live traffic. Increasing wait durations is only justified when rollout is actively progressing and the measured startup behavior demands it.

## 15. How to report a health issue clearly

A report should connect four layers of evidence:

```text
Target revision and Pod template to deploy
    → generation/controller observed state
    → replicas, conditions, and blocking Pod
    → Argo CD health/message at that timestamp
```

Clearly state user impact: whether the old version is still serving or backends are missing, scope, and duration. After fixing, verify both rollout convergence and the proper serving path. Kubernetes readiness and status allow Argo CD to evaluate deployment progress; they deliver value when read accurately against actual controllers, generations, and strategies.
