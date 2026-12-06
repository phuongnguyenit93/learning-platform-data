# Monitoring Progress, Pausing Updates, and Identifying Deployment Failures

## Why Monitor Rollouts?

When updating an application in Kubernetes, sending a new manifest to the API server is only the first step. The Deployment controller must create or update a ReplicaSet, new Pods must be placed onto nodes by the scheduler, containers must pull images and start, readiness probes must pass, and only then are old replicas scaled down according to the update strategy.

An update can fail at any stage: an image cannot be pulled, Pods lack a suitable node, volumes fail to mount, containers crash, readiness fails, configuration is invalid, or the application cannot reach dependencies. Looking only at a successful `kubectl apply` can mislead operators into thinking the new version is already serving users.

**Monitoring a rollout** is the process of observing replica replacement progress and verifying the new version has reached an available state. When problems arise, operators must know when to keep waiting, when to pause the rollout to investigate, and when to roll back to a stable revision.

In Kubernetes, `kubectl rollout status`, `history`, `pause`, `resume`, and `undo` help manage a Deployment's update lifecycle. These commands inspect or control rollout state; they do not replace verifying real requests, data, and application dependencies.

## How Does a Deployment Create Revisions?

A Deployment manages desired replica counts and updates Pods through ReplicaSets. When the Pod template changes, the Deployment controller creates a new ReplicaSet matching the new template. The new ReplicaSet scales up Pods per the rollout strategy while the old ReplicaSet scales down.

Changes inside `spec.template`—such as image, environment variables, command, volume mounts, or Pod labels—typically create a new revision. Changing other Deployment fields such as replica count does not necessarily create a new revision because the Pod template remains unchanged.

General flow:

1. Operator or pipeline updates the Deployment.
2. API server stores the new desired state.
3. Deployment controller detects the Pod template changed and creates a new ReplicaSet.
4. The new ReplicaSet creates Pods; the scheduler selects nodes meeting requirements.
5. Kubelet and the container runtime pull images, create containers, and start the application.
6. Readiness probes determine whether Pods can receive traffic.
7. Once new Pods become available per Deployment rules, the controller continues adjusting old and new replicas.
8. The rollout completes when updated, available, and desired replicas meet Deployment conditions.

```mermaid
flowchart TD
    A[Apply new Pod template] --> B[Deployment controller]
    B --> C[Create new ReplicaSet revision]
    C --> D[ReplicaSet creates Pods]
    D --> E[Scheduler selects nodes]
    E --> F[Pull image and start container]
    F --> G[Startup / readiness checks]
    G --> H{New Pods Available?}
    H -->|No| I[Investigate error / rollout may be stalled]
    H -->|Yes| J[Continue replacing old replicas]
    J --> K{Enough new available replicas?}
    K -->|No| D
    K -->|Yes| L[Rollout complete]
```

Old ReplicaSets are normally kept to support history inspection and rollback. How many revisions are retained depends on `revisionHistoryLimit` and controller garbage collection.

## Reading Deployment Status and Update Progress

Fields in Deployment status distinguish updated replicas from replicas that are actually ready:

| Field | Meaning |
|---|---|
| `replicas` | Number of Pod replicas currently managed by the Deployment |
| `updatedReplicas` | Number of replicas using the latest revision's Pod template |
| `readyReplicas` | Number of replicas with the `Ready` condition |
| `availableReplicas` | Number of replicas continuously Ready for at least `minReadySeconds` |
| `unavailableReplicas` | Number of replicas not yet available relative to desired replicas |
| `observedGeneration` | Deployment generation observed and processed by the controller |

For example, suppose a Deployment wants three replicas, and status shows `updatedReplicas: 2`, `readyReplicas: 2`, `availableReplicas: 2`. That indicates only two replicas are updated and available; the rollout is not yet complete. If `updatedReplicas` is 3 while `availableReplicas` remains 2, the third new Pod may still be starting, failing readiness, or waiting out `minReadySeconds`.

Basic commands:

```bash
# View overall status
kubectl get deployment orders-api -n staging

# View detailed conditions, events, and rollout strategy
kubectl describe deployment orders-api -n staging

# View ReplicaSets and related revisions
kubectl get replicasets -n staging -l app=orders-api

# View Pods and nodes they run on
kubectl get pods -n staging -l app=orders-api -o wide
```

When reading output, compare desired replicas against updated, ready, and available replicas. Also verify `observedGeneration` has caught up to `metadata.generation`. If not, the controller may not have finished processing the latest change or may be encountering an issue.

## Monitoring with kubectl rollout status

`kubectl rollout status` waits until a rollout finishes or hits a timeout/error condition. Example:

```bash
kubectl rollout status deployment/orders-api -n staging --timeout=5m
```

The command succeeds when the Deployment completes the rollout per controller state. If the timeout expires, the command exits with a timeout error; that does not automatically cancel the update. Operators must inspect the Deployment, ReplicaSets, Pods, and events to diagnose the cause.

By default, `rollout status` watches the latest rollout. If another rollout begins while the command is waiting, it may switch to tracking the new revision. To verify a specific revision, use `--revision`:

```bash
kubectl rollout status deployment/orders-api -n staging --revision=7 --timeout=5m
```

If the specified revision is no longer the latest revision, the command can report that the revision was superseded. This is useful in pipelines: the pipeline can fail explicitly if another update replaced the one under test, rather than mistakenly reporting success for a different rollout.

`rollout status` does not verify all application SLIs. A Deployment can complete its rollout while certain business requests still fail, database latency climbs, or external routes are misconfigured. After the command succeeds, continue verifying traffic and metrics from the user perspective.

## Checking Revision History

`kubectl rollout history` displays retained workload revisions:

```bash
# View rollout history
kubectl rollout history deployment/orders-api -n staging

# View Pod template details for a specific revision
kubectl rollout history deployment/orders-api -n staging --revision=6
```

Deployment history mainly reflects changes in the Pod template. It is not a full audit log of every cluster change and does not capture contents of ConfigMaps, Secrets, database migrations, or external resources unless those details are captured appropriately in the revision.

The `revisionHistoryLimit` field on a Deployment controls how many old ReplicaSet revisions are kept after successful rollouts. The default is typically 10. Setting it to 0 allows old ReplicaSets to be garbage-collected and removes the ability to roll back via Deployment revisions. Lower values reduce stored objects but reduce quick recovery options.

To inspect an old revision's template, use `rollout history --revision`. For deeper investigation, inspect the corresponding ReplicaSet and compare image, environment, commands, probes, resource requests/limits, and volume mounts. Do not rely solely on revision numbers without recording image digests or configuration versions in your release workflow.

## Detecting Progressing, Slow, or Stalled Rollouts

The Deployment controller updates conditions in `.status.conditions`. Common conditions include:

| Condition / Reason | Meaning to Understand |
|---|---|
| `Progressing=True`, `NewReplicaSetCreated` | A new ReplicaSet was created |
| `Progressing=True`, `ReplicaSetUpdated` | The controller is updating replicas |
| `Progressing=True`, `NewReplicaSetAvailable` | The new ReplicaSet has available Pods; rollout can finish |
| `Available=True`, `MinimumReplicasAvailable` | Available replica count meets the Deployment's minimum requirement |
| `Progressing=False`, `ProgressDeadlineExceeded` | No progress recorded within the configured deadline |
| `ReplicaFailure=True`, `FailedCreate` | Controller/ReplicaSet failed to create Pods, often due to quota, admission, or resource limits |

`progressDeadlineSeconds` sets how long a Deployment waits for progress before marking the rollout stalled. The default is typically 600 seconds. When exceeded, the controller sets `Progressing=False` with reason `ProgressDeadlineExceeded`.

`ProgressDeadlineExceeded` does not automatically roll back the Deployment. The controller keeps trying to reconcile desired state; operators or release automation must decide whether to fix configuration, keep waiting, or roll back. This deadline is a stall-detection signal, not an auto-abort timer.

`minReadySeconds` specifies how long a Pod must remain continuously Ready before counting as Available. This helps catch applications that briefly pass readiness and then crash, but it also lengthens rollouts. Set `progressDeadlineSeconds` large enough to encompass scheduling, image pull, startup, readiness, and `minReadySeconds` under normal conditions.

Deployment configuration example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
spec:
  replicas: 3
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

This example sets `maxUnavailable: 0` so the rolling update does not actively reduce available Pods below desired count and allows creating up to one extra Pod above desired replicas. This requires enough node resources and quota for the surge Pod. If the cluster lacks capacity, new Pods may stay Pending and the rollout stalls.

## Identifying Failures by Deployment Stage

Rollout errors commonly cluster in one of these stages: Pod creation, scheduling, image pull, container startup, readiness, or serving traffic.

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Cannot create ReplicaSet/Pods | Admission policy rejection, quota, RBAC, or invalid config | `kubectl describe deployment`, events, audit/admission logs |
| Pod `Pending` | Insufficient CPU/memory, untolerated taint, unmatched affinity, unbound PVC | `kubectl describe pod`, node capacity, PVC/PV, and scheduling events |
| `ErrImagePull` / `ImagePullBackOff` | Wrong image/tag/digest, unreachable registry, missing `imagePullSecret` | Pod events, image reference, registry credentials, and network |
| `CreateContainerConfigError` | Referenced ConfigMap/Secret missing or wrong key | Pod events, `envFrom`, `secretKeyRef`, `configMapKeyRef`, volume refs |
| `CrashLoopBackOff` | Process exits, bad config, missing permissions, dependency, or command error | `kubectl logs --previous`, exit codes, container args/env, `securityContext` |
| Readiness probe fails | App not ready yet, wrong port/path, timeout, required dependency down | `describe pod`, probe config, app logs, and internal endpoint |
| Updated replicas sufficient yet available insufficient | Pods not Ready or haven't passed `minReadySeconds` | Deployment status, Pod conditions, and probe events |
| `ProgressDeadlineExceeded` | Rollout made no progress within deadline | Conditions, ReplicaSet, Pods, quota, scheduling, and logs |
| Rollout succeeds yet users see errors | Service/Ingress route, DNS, app behavior, dependency, or data | EndpointSlices, gateway logs, SLIs, traces, and test requests |

### Pod Creation and Admission Errors

If the Deployment fails to create Pods, check `ReplicaFailure` and events. The namespace may have hit `ResourceQuota` or `LimitRange`; an admission policy may reject non-compliant images, privileged containers, or invalid security configurations. These failures occur before containers start, so raising readiness timeouts will not help.

### Scheduling Errors

Pods stay `Pending` when cluster totals have free capacity yet no single node satisfies CPU/memory requests, `nodeSelector`, affinity, taints/tolerations, or volume topology. Inspect the `Events` section of `kubectl describe pod`. If a surge Pod needs an extra node and the node pool cannot scale due to quota or capacity limits, the rollout will be blocked.

### Image and Container Startup Errors

`ImagePullBackOff` typically stems from a wrong image reference, unpushed tag, unreachable registry, or invalid credentials. Use immutable tags or image digests to identify artifacts accurately. `CrashLoopBackOff` is a backoff state after a container exits repeatedly; read logs from the previous run to diagnose startup errors rather than simply scaling replicas.

### Readiness and Dependency Errors

A container can run yet stay unready due to a misconfigured health endpoint, slow startup, wrong port/path, or a temporarily unavailable required dependency. Readiness failures prevent Pods from counting as Available and normally keep them out of Service traffic. Liveness failures trigger container restarts; ensure probes test process health rather than inadvertently tying restarts to an external database or API.

## Pausing a Rollout with kubectl rollout pause

`kubectl rollout pause` pauses a Deployment's rollout progression:

```bash
kubectl rollout pause deployment/orders-api -n staging
```

While paused, the Deployment controller stops advancing the rollout. This is useful when freezing a rollout to investigate or batching multiple Pod template edits into a single rollout. Pod template changes applied while the Deployment is paused will not trigger a new rollout until the Deployment is resumed.

Pausing is not a rollback and does not delete newly created Pods. It also does not automatically stop CI/CD pipelines, GitOps controllers, or other systems writing desired state. If an external source continues reconciling, state can be overwritten per that source. To truly halt a release, pause or hold the corresponding pipeline/reconciler alongside the Kubernetes pause action.

After investigating or finishing batched edits, resume the rollout:

```bash
kubectl rollout resume deployment/orders-api -n staging
kubectl rollout status deployment/orders-api -n staging --timeout=5m
```

When resumed, the Deployment controller continues processing the current template and update progression. Pausing does not create a new revision; template changes made while paused take effect upon resume. Do not leave a Deployment paused without an assigned owner and a clear plan for when to proceed.

### When Should You Pause?

- New Pods show errors, yet more time is needed to gather logs and metrics before deciding to roll back.
- Need to prevent rollout progression while verifying traffic impact.
- Want to edit multiple fields in the Pod template and produce a single rollout on resume.
- Need to coordinate with database or platform teams before continuing the release.

If only one new Pod fails and the rollout has not impacted old replicas, pausing can freeze state for investigation. If the system already suffers severe user-facing errors, pausing does not substitute for recovery; immediate rollback per runbook may be required.

## Rolling Back to a Stable Revision

When a new version causes errors and fast recovery is needed, use `kubectl rollout undo`. First inspect history and pick the right revision:

```bash
# View revisions
kubectl rollout history deployment/orders-api -n staging

# View details of target revision
kubectl rollout history deployment/orders-api -n staging --revision=6

# Revert to the previous revision
kubectl rollout undo deployment/orders-api -n staging

# Or specify a particular revision
kubectl rollout undo deployment/orders-api -n staging --to-revision=6

# Monitor recovery progress
kubectl rollout status deployment/orders-api -n staging --timeout=5m
```

Rollback replaces the current Pod template with the template from the chosen revision. The Deployment controller creates or scales up the matching ReplicaSet and adjusts replicas per the rollout strategy. A rollback is itself a new desired-state change; monitor it like any other rollout.

Points to remember:

- If the Deployment is paused, resume it before rolling back.
- Old revisions may have been garbage-collected if `revisionHistoryLimit` was low or 0.
- `rollout undo` does not undo database migrations, emitted messages, written data, or external side effects.
- If a ConfigMap/Secret shares the same name and was edited in place, rolling back the Pod template does not restore old contents.
- If images use mutable tags, the same tag may point to a different artifact; rollback is much more reliable when images are pinned by digest or immutable tags.
- With GitOps, manual `kubectl rollout undo` changes may be reconciled back by the controller per Git. Update or revert the upstream config source to keep the desired state.

Rollback only addresses workload configuration saved in the revision. Before releasing, design schema and data compatibility so the old version can run against data created by the new version.

## Stopping Pipelines and Rolling Back in GitOps Environments

In traditional CI/CD workflows, a pipeline can fail at the `rollout status` step if the Deployment misses its timeout. Stopping the pipeline does not automatically remove applied manifests; Kubernetes continues reconciling the desired state it already received.

With GitOps, Git is usually the source of desired state. If an operator pauses a Deployment or runs `undo` directly, Argo CD, Flux, or a similar controller may continue applying Git configuration and push the Deployment back to the declared state. Therefore:

1. Identify which source owns desired state.
2. Halt downstream release steps in the pipeline if needed.
3. For a durable rollback, revert the commit or update the manifest in Git.
4. Monitor sync/reconciliation status of the GitOps controller.
5. Verify the Deployment and traffic once the controller converges.

Do not simultaneously edit the cluster directly while letting a pipeline or GitOps keep applying another version without a clear decision. Two controllers modifying the same resource create oscillating state and obscure the true active revision.

## Example Monitored Update Workflow

Suppose a team releases `orders-api:2.4.0` to the `staging` namespace. A sequence can look like:

```bash
# 1. Confirm correct cluster and baseline state
kubectl config current-context
kubectl get deploy orders-api -n staging
kubectl get pods -n staging -l app=orders-api

# 2. Update the image
kubectl set image deployment/orders-api \
  api=registry.example.com/orders-api:2.4.0 \
  -n staging

# 3. Monitor rollout with timeout
kubectl rollout status deployment/orders-api -n staging --timeout=5m

# 4. If progress looks abnormal, inspect conditions and events
kubectl describe deployment orders-api -n staging
kubectl get rs -n staging -l app=orders-api
kubectl get pods -n staging -l app=orders-api -o wide

# 5. If freezing is needed to investigate
kubectl rollout pause deployment/orders-api -n staging

# 6. After investigating, resume or roll back as decided
kubectl rollout resume deployment/orders-api -n staging
# Or:
kubectl rollout undo deployment/orders-api -n staging
```

Do not rely on the `--record` flag for release history because that mechanism has been deprecated and is no longer a reliable way to track changes in newer `kubectl` versions. Instead, record release ID, image digest, commit SHA, and operator in annotations or a dedicated release log so you can correlate them with Kubernetes revisions.

## Diagnosing a Rollout with a Command Sequence

When a rollout stalls, use an observation sequence to pinpoint the failing layer:

```bash
# Deployment status and conditions
kubectl get deployment orders-api -n staging -o yaml
kubectl describe deployment orders-api -n staging

# ReplicaSets by revision
kubectl get rs -n staging -l app=orders-api -o wide

# Pods, nodes, phase, and readiness
kubectl get pods -n staging -l app=orders-api -o wide
kubectl describe pod <pod-name> -n staging

# Current and previous container logs
kubectl logs <pod-name> -n staging -c api
kubectl logs <pod-name> -n staging -c api --previous

# Recent events in the namespace
kubectl get events -n staging --sort-by=.metadata.creationTimestamp

# Service endpoints
kubectl get endpointslice -n staging \
  -l kubernetes.io/service-name=orders-api

# History and current rollout status
kubectl rollout history deployment/orders-api -n staging
kubectl rollout status deployment/orders-api -n staging --timeout=30s
```

`kubectl logs --previous` helps when a container restarted and logs from the prior run are still kept by the runtime. If a container never started, logs may be empty; in that case, Pod events and status carry more diagnostic detail.

When Service endpoints omit new Pods, inspect readiness and EndpointSlices. If Pods are Ready yet requests still fail, inspect Service selectors, `targetPort`, Ingress/Gateway routes, network policies, and the application. Rollout status only reflects Deployment progress, not whether the end-to-end path from client to backend works.

## Verifying Post-Rollout via Traffic and Application Metrics

After the Deployment reports completion, verify at least:

- New Pods run the expected image version or digest.
- Ready and Available replicas match desired counts.
- EndpointSlices contain new endpoints and no unexpected old endpoints.
- Request success rates, error rates, and p95/p99 latency stay within thresholds.
- Critical business operations succeed, not just health endpoints.
- Database connections, queue lag, cache hit rates, and dependency latency show no abnormal degradation.
- Logs and traces show no new errors after rollout.

Actual images can be checked via Pod specs and `status.containerStatuses[].imageID`. `imageID` typically reflects the image pulled by the runtime, which helps when tags might change. For reproducible releases, pin images by digest and store that digest in the release record.

## Choosing Between Waiting, Pausing, Fixing, and Rolling Back

| Situation | Usually Appropriate Action | Reason |
|---|---|---|
| New Pods pulling images within normal baseline timing | Keep monitoring | Not enough evidence of rollout failure yet |
| Pods Pending from temporary capacity shortage; autoscaler provisioning nodes | Monitor capacity and timeout | May recover once nodes become ready |
| New Pods failing probes or crashing with limited impact | Pause to investigate if freezing is needed | Holds rollout state to gather evidence |
| `ProgressDeadlineExceeded` with confirmed config error | Fix template or roll back | Controller does not auto-rollback on deadline expiry |
| Business error rate or latency severely breaches thresholds | Roll back per runbook and update desired-state source | Prioritize restoring service |
| Rollout complete yet SLIs degraded | Evaluate rollback or hotfix | Deployment Ready does not mean the application works properly |
| Database migration incompatible with old version | Halt rollout and execute data plan | Rolling back the Pod template may be insufficient to recover |

Do not adopt a blanket rule such as "roll back every rollout timeout." A rollout might merely be slow because a new node is provisioning; conversely, a fast rollout can still introduce business defects. Base decisions on impact, evidence, and recoverability.

## Recommended Operational Workflow

1. **Pre-update:** confirm cluster/namespace, current revision, image digest, replica counts, endpoints, SLI baselines, and rollback-eligible revision.
2. **Apply change:** update the Pod template from a managed configuration source; log commit/release ID and start timestamp.
3. **Monitor progress:** run `kubectl rollout status` with a timeout; watch updated/ready/available replicas and Deployment conditions.
4. **Inspect new Pods:** verify scheduling, image, container state, probes, logs, events, and volumes.
5. **Verify traffic:** check EndpointSlices, request success, latency, and business functions.
6. **On signs of failure:** identify the failing layer; pause if freezing is needed, and stop pipelines or reconcilers per the desired-state owner.
7. **Decide recovery:** fix configuration if the root cause is clear and safe; roll back when the new version causes unacceptable impact.
8. **Monitor post-recovery:** the restored revision's rollout must also reach Available and SLIs must return to baseline.
9. **Document:** record revision, image digest, root cause, detection time, recovery time, and follow-up actions.

## Common Misconceptions

- **`kubectl apply` succeeded means the rollout succeeded:** apply only confirms the API server accepted the change; new Pods may not be running or Ready yet.
- **`rollout status` timing out cancels the rollout:** timeout only exits the wait command; the Deployment controller keeps reconciling desired state.
- **`ProgressDeadlineExceeded` auto-rolls back:** the condition flags a stalled rollout; operators or automation must decide what action to take.
- **Pause equals rollback:** pause only halts rollout progression; it neither restores the old Pod template nor deletes new Pods.
- **Undo reverses the entire release:** undo restores the revision's Pod template; it does not revert database migrations, data, or external side effects.
- **Revision history is full configuration history:** Deployment revisions mainly store Pod templates and ReplicaSets, not snapshots of the entire cluster state.
- **Rollout complete means users face no errors:** you must verify SLIs, EndpointSlices, and live business behavior.
- **Direct cluster edits always persist after rollback:** GitOps or pipelines can reconcile back to the upstream config source.

## Self-Check Questions

- How do `updatedReplicas`, `readyReplicas`, and `availableReplicas` differ?
- Which revision does `kubectl rollout status` track when `--revision` is omitted?
- Does `ProgressDeadlineExceeded` automatically roll back a Deployment?
- How does `minReadySeconds` affect `availableReplicas` and rollout duration?
- How does `kubectl rollout pause` differ from `kubectl rollout undo`?
- Why must a paused Deployment be resumed before rolling back?
- What errors can cause Pods to enter `Pending`, `ImagePullBackOff`, or `CrashLoopBackOff`?
- Why does rolling back a Pod template not undo database migrations or in-place ConfigMap edits?
- In GitOps setups, which config source must be updated so rollback is not reconciled back?
- After a rollout completes, what user-facing indicators should be verified?

Monitoring a rollout is meaningful when combining controller state with Pod health and real service quality. `status` shows progress, `pause` freezes state for investigation, `undo` restores an older revision's Pod template, and events/logs/metrics identify root causes. Understanding the limits of each operation and recording revisions alongside actual images and configs enables teams to halt faulty updates in time and recover services in a controlled manner.
